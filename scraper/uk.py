#!/usr/bin/env python3
"""UK National Lottery results scraper for lotteryspeed.com.

Source (official only): https://www.national-lottery.co.uk
  - Latest draws list:  /games/<game>/results
  - Per-draw detail:    /results/<game>/draw-details?drawNo=<n>
    (prize breakdown, jackpot/top prize, next-draw promo)

Writes data/uk/<game>.json (latest draw, full detail) and
data/uk/<game>-history.json (append-only list of draws, newest first).

Validation: number count/range/distinctness per game, draw-number
continuity vs the previously stored draw (regression or same-draw
number conflict = hard failure, nothing written, exit nonzero;
a gap > 1 is reported as a warning so a missed poll cannot wedge
the pipeline forever).

Runs as CLI (`python3 uk.py [--data-dir DIR]`) and is importable
for AWS Lambda: `handler(event, context)` with DATA_DIR env var
pointing at writable storage (e.g. /tmp) until S3 wiring lands.
Stdlib only, except requests is used when available.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from html import unescape

try:
    import requests
except ImportError:  # Lambda stdlib-only fallback
    requests = None
    import urllib.request

BASE = "https://www.national-lottery.co.uk"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-GB",
}

# main: (count, min, max); extra: (count, min, max, label) or None
GAMES = {
    "lotto": {
        "name": "Lotto", "main": (6, 1, 59), "extra": (1, 1, 59, "Bonus"),
        "rounds": 2, "draw_days": [2, 5],  # Wed, Sat (Mon=0)
    },
    "euromillions": {
        "name": "EuroMillions", "main": (5, 1, 50), "extra": (2, 1, 12, "Lucky Stars"),
        "rounds": 1, "draw_days": [1, 4],  # Tue, Fri
    },
    "set-for-life": {
        "name": "Set For Life", "main": (5, 1, 47), "extra": (1, 1, 10, "Life Ball"),
        "rounds": 1, "draw_days": [0, 3],  # Mon, Thu
    },
    "thunderball": {
        "name": "Thunderball", "main": (5, 1, 39), "extra": (1, 1, 14, "Thunderball"),
        "rounds": 1, "draw_days": [1, 2, 4, 5],  # Tue, Wed, Fri, Sat
    },
}

MONTHS = {m: i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}


class ScrapeError(Exception):
    pass


def fetch(url):
    if requests is not None:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        return r.text
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def page_text(html_doc):
    """Flatten server-rendered HTML to visible text, whitespace-normalised."""
    t = re.sub(r"<script.*?</script>", " ", html_doc, flags=re.S | re.I)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", unescape(t)).strip()


def parse_date(s):
    # "Wed 23 Dec 2026"
    m = re.match(r"\w{3} (\d{1,2}) (\w{3}) (\d{4})", s)
    if not m:
        raise ScrapeError(f"unparseable date: {s!r}")
    return f"{int(m.group(3)):04d}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"


DATE_RE = r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}"


def parse_results_list(game, text):
    """All draws listed on /games/<game>/results (usually latest 3)."""
    cfg = GAMES[game]
    n_main = cfg["main"][0]
    n_extra = cfg["extra"][0] if cfg["extra"] else 0
    draws = []
    if cfg["rounds"] == 2:  # Lotto: two rounds per night
        pat = re.compile(
            rf"({DATE_RE}) Draw (\d+) Round 1((?: \d+){{{n_main + n_extra}}}) "
            rf"Round 2((?: \d+){{{n_main + n_extra}}})")
        for m in pat.finditer(text):
            rounds = []
            for grp in (m.group(3), m.group(4)):
                nums = [int(x) for x in grp.split()]
                rounds.append({"main": nums[:n_main], "extra": nums[n_main:]})
            draws.append({"date": parse_date(m.group(1)),
                          "draw_no": int(m.group(2)), "rounds": rounds})
    else:
        pat = re.compile(
            rf"({DATE_RE}) Draw (\d+)((?: \d+){{{n_main + n_extra}}})(?![\d])")
        for m in pat.finditer(text):
            nums = [int(x) for x in m.group(3).split()]
            draws.append({"date": parse_date(m.group(1)),
                          "draw_no": int(m.group(2)),
                          "rounds": [{"main": nums[:n_main],
                                      "extra": nums[n_main:]}]})
    # The results page repeats the latest draw in some layouts; dedupe.
    seen, out = set(), []
    for d in draws:
        if d["draw_no"] not in seen:
            seen.add(d["draw_no"])
            out.append(d)
    if not out:
        raise ScrapeError(f"{game}: no draws parsed from results page")
    return sorted(out, key=lambda d: d["draw_no"], reverse=True)


MONEY = r"£[\d,]+(?:\.\d{2})?"


def parse_prize_breakdown(game, text):
    """Rows between 'Prize breakdown' and 'Totals'. Per-game layouts."""
    m = re.search(r"Prize breakdown (.*?) Totals ", text)
    if not m:
        return [], None
    seg = m.group(1)
    jackpot = None
    jm = re.search(rf"(?:Jackpot|Top prize:?)\s*({MONEY}.*?)(?= (?:Round 1 :|Draw machine))", seg)
    if jm:
        jackpot = jm.group(1).strip()
    rows = []
    if game == "lotto":
        pat = re.compile(
            r"(Match \d+(?: \+ Bonus)?) \+? ?Round 1 : ([\d,]+) Round 2 : ([\d,]+) "
            rf"Total: ([\d,]+) ({MONEY}) ({MONEY})")
        for r in pat.finditer(seg):
            rows.append({"tier": r.group(1), "winners": int(r.group(4).replace(",", "")),
                         "prize_per_winner": r.group(5), "prize_fund": r.group(6)})
    elif game == "euromillions":
        pat = re.compile(
            r"(Match \d+(?: \+ \d+ Stars?)?) \+? ([\d,]+) ([\d,]+) "
            rf"({MONEY}) ({MONEY})")
        for r in pat.finditer(seg):
            rows.append({"tier": r.group(1), "winners": int(r.group(2).replace(",", "")),
                         "uk_winners": int(r.group(3).replace(",", "")),
                         "prize_per_winner": r.group(4), "prize_fund": r.group(5)})
        mm = re.search(rf"(UK Millionaire Maker) ([\d,]+) ([\d,]+) ({MONEY}) ({MONEY})", seg)
        if mm:
            rows.append({"tier": mm.group(1), "winners": int(mm.group(2).replace(",", "")),
                         "uk_winners": int(mm.group(3).replace(",", "")),
                         "prize_per_winner": mm.group(4), "prize_fund": mm.group(5)})
    elif game == "set-for-life":
        pat = re.compile(
            r"(Match \d+(?: \+ Life Ball)?) \+? ?([\d,]+) "
            r"(£[\d,]+(?: every month for (?:30 years|one year))?)")
        for r in pat.finditer(seg):
            rows.append({"tier": r.group(1), "winners": int(r.group(2).replace(",", "")),
                         "prize_per_winner": r.group(3)})
    elif game == "thunderball":
        pat = re.compile(
            r"(Match \d+(?: \+ Thunderball)?) \+? ?([\d,]+) "
            rf"({MONEY}) ({MONEY})")
        for r in pat.finditer(seg):
            rows.append({"tier": r.group(1), "winners": int(r.group(2).replace(",", "")),
                         "prize_per_winner": r.group(3), "prize_fund": r.group(4)})
    return rows, jackpot


def parse_next_promo(text):
    """Next-draw estimate promo at the foot of the detail page, e.g.
    'This Tuesday £14M' / 'Tonight £2M'. Raw official wording, or None."""
    m = re.search(
        r"How to claim (Tonight|This (?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)) "
        r"([^*.]{1,60}?)(?: \*| ∆| Play for| Win On Repeat| Two chances)", text)
    if not m:
        return None
    return f"{m.group(1)} {m.group(2).strip()}"


def validate_draw(game, draw):
    cfg = GAMES[game]
    errors = []
    if len(draw["rounds"]) != cfg["rounds"]:
        errors.append(f"expected {cfg['rounds']} round(s), got {len(draw['rounds'])}")
    for i, rnd in enumerate(draw["rounds"], 1):
        for label, nums, (count, lo, hi) in (
                ("main", rnd["main"], cfg["main"]),
                ("extra", rnd["extra"], cfg["extra"][:3] if cfg["extra"] else (0, 0, 0))):
            if len(nums) != count:
                errors.append(f"round {i} {label}: expected {count} numbers, got {len(nums)}")
            if len(set(nums)) != len(nums):
                errors.append(f"round {i} {label}: duplicate numbers {nums}")
            bad = [n for n in nums if not lo <= n <= hi]
            if bad:
                errors.append(f"round {i} {label}: out of range {lo}-{hi}: {bad}")
        # Bonus ball is drawn from the remaining pool in Lotto.
        if game == "lotto" and rnd["extra"] and rnd["extra"][0] in rnd["main"]:
            errors.append(f"round {i}: bonus {rnd['extra'][0]} duplicates a main number")
    if errors:
        raise ScrapeError(f"{game} draw {draw.get('draw_no')}: " + "; ".join(errors))


def check_continuity(game, new_draw, stored_latest):
    warnings = []
    if not stored_latest:
        return warnings
    if new_draw["draw_no"] < stored_latest["draw_no"]:
        raise ScrapeError(
            f"{game}: draw number regressed {stored_latest['draw_no']} -> {new_draw['draw_no']}")
    if new_draw["draw_no"] == stored_latest["draw_no"]:
        if new_draw["rounds"] != stored_latest["rounds"]:
            raise ScrapeError(
                f"{game}: draw {new_draw['draw_no']} numbers changed vs stored copy")
    elif new_draw["draw_no"] > stored_latest["draw_no"] + 1:
        warnings.append(
            f"{game}: draw gap {stored_latest['draw_no']} -> {new_draw['draw_no']} "
            f"({new_draw['draw_no'] - stored_latest['draw_no'] - 1} draw(s) not captured live)")
    if new_draw["date"] < stored_latest["date"]:
        raise ScrapeError(f"{game}: draw date went backwards")
    return warnings


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def scrape_game(game, data_dir):
    cfg = GAMES[game]
    list_text = page_text(fetch(f"{BASE}/games/{game}/results"))
    draws = parse_results_list(game, list_text)
    for d in draws:
        validate_draw(game, d)
    latest = draws[0]

    detail_text = page_text(fetch(
        f"{BASE}/results/{game}/draw-details?drawNo={latest['draw_no']}"))
    # Cross-check detail page numbers against the list page.
    detail_draws = parse_results_list(game, detail_text.replace(" Bonus ", " ")
                                      .replace(" Lucky Stars ", " ")
                                      .replace(" Life Ball ", " ")
                                      .replace(" Thunderball ", " "))
    match = [d for d in detail_draws if d["draw_no"] == latest["draw_no"]]
    if not match or match[0]["rounds"] != latest["rounds"]:
        raise ScrapeError(f"{game}: list page and detail page disagree for "
                          f"draw {latest['draw_no']}")

    rows, jackpot = parse_prize_breakdown(game, detail_text)
    latest_full = dict(latest)
    latest_full.update({
        "game": game,
        "game_name": cfg["name"],
        "extra_label": cfg["extra"][3] if cfg["extra"] else None,
        "jackpot": jackpot,
        "prize_breakdown": rows,
        "next_draw_promo": parse_next_promo(detail_text),
        "source_url": f"{BASE}/results/{game}/draw-details?drawNo={latest['draw_no']}",
        "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })

    latest_path = os.path.join(data_dir, f"{game}.json")
    history_path = os.path.join(data_dir, f"{game}-history.json")
    stored_latest = load_json(latest_path, None)
    warnings = check_continuity(game, latest_full, stored_latest)

    history = load_json(history_path, [])
    by_no = {d["draw_no"]: d for d in history}
    for d in draws:  # seed/refresh recent draws from the list page
        entry = {"date": d["date"], "draw_no": d["draw_no"], "rounds": d["rounds"]}
        if d["draw_no"] in by_no and by_no[d["draw_no"]]["rounds"] != d["rounds"]:
            raise ScrapeError(f"{game}: history conflict on draw {d['draw_no']}")
        by_no[d["draw_no"]] = entry
    history = sorted(by_no.values(), key=lambda d: d["draw_no"], reverse=True)

    os.makedirs(data_dir, exist_ok=True)
    for path, payload in ((latest_path, latest_full), (history_path, history)):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    return latest_full, warnings


def run(data_dir):
    results, all_warnings = {}, []
    for game in GAMES:
        latest, warnings = scrape_game(game, data_dir)
        results[game] = latest
        all_warnings.extend(warnings)
    return results, all_warnings


def handler(event=None, context=None):
    """AWS Lambda entry point. DATA_DIR env var = writable dir.
    TODO before production: read/write JSON in S3 instead of local disk,
    and alarm (SNS/email) on ScrapeError instead of only raising."""
    data_dir = os.environ.get("DATA_DIR", "/tmp/data/uk")
    results, warnings = run(data_dir)
    return {"ok": True, "warnings": warnings,
            "draws": {g: d["draw_no"] for g, d in results.items()}}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    here = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(here, "..", "data", "uk")
    if "--data-dir" in argv:
        data_dir = argv[argv.index("--data-dir") + 1]
    try:
        results, warnings = run(os.path.normpath(data_dir))
    except ScrapeError as e:
        print(f"VALIDATION FAILED, nothing published: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for game, d in results.items():
        rounds = " | ".join(
            " ".join(map(str, r["main"])) + " + " + " ".join(map(str, r["extra"]))
            for r in d["rounds"])
        print(f"{d['game_name']}: draw {d['draw_no']} {d['date']}  {rounds}  "
              f"jackpot={d['jackpot']}  prize_rows={len(d['prize_breakdown'])}  "
              f"next={d['next_draw_promo']!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
