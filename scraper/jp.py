#!/usr/bin/env python3
"""Japan (Mizuho Bank / takarakuji-official.jp) results scraper (site CLI).

CLI: python3 jp.py [--data-dir DIR] — writes data/jp/<game>.json +
history. Lambda copy at lambda/jp_scrape.py; keep in sync.

Official source only: Mizuho Bank 当せん番号案内 pages, linked from
https://www.takarakuji-official.jp/check/ :
  retail/takarakuji/check/loto/loto7/index.html  (also loto6, miniloto)
  retail/takarakuji/check/bingo/index.html
  retail/takarakuji/check/numbers/numbers3/index.html (also numbers4)

⚠️ Egress: all 6 Mizuho result pages returned HTTP 403 from the dev VM
on 2026-12-26 (takarakuji-official.jp itself returns 200 but carries no
winning numbers — it links out to Mizuho). JP is therefore NOT in the
{} auto set; test {"country":"jp"} after deploy to check Sydney egress.
Seed data was cross-checked across multiple reports of the official
Mizuho results (scraped_at note in data/jp/*.json). Because the live
HTML could not be read locally, parse_page() is a tolerant text parser
(第N回 / 抽せん日 / 本数字 / ボーナス数字 / 等級・口数・金額 /
キャリーオーバー) with strict validation — anything unparseable or
out of range raises ScrapeError and nothing is published. Verify the
parser against the first successful live fetch before scheduling.

Draw days Asia/Tokyo, all 18:45 JST (Numbers first, then the day's
main game; official pages state the weekday, 18:45 from draw-event
reports): Loto 7 Fri, Loto 6 Mon/Thu, Mini Loto Tue, Bingo 5 Wed,
Numbers 3/4 Mon-Fri. Year-end/New Year exceptions are not encoded.
Pure stdlib; scrape_game() storage-pure like uk/es/mx/br.
"""
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

BASE = "https://www.mizuhobank.co.jp/retail/takarakuji/check"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html",
    "Accept-Language": "ja-JP,ja;q=0.9",
    "Referer": "https://www.takarakuji-official.jp/check/",
}

# count/range validation per game; bonus = ボーナス数字 count;
# bingo columns are the 8 grid cells (centre FREE) in reading order.
GAMES = {
    "loto7": {"name": "ロト7", "path": "loto/loto7/index.html",
              "count": 7, "lo": 1, "hi": 37, "bonus": 2,
              "draw_days": [4], "carryover": True},
    "loto6": {"name": "ロト6", "path": "loto/loto6/index.html",
              "count": 6, "lo": 1, "hi": 43, "bonus": 1,
              "draw_days": [0, 3], "carryover": True},
    "miniloto": {"name": "ミニロト", "path": "loto/miniloto/index.html",
                 "count": 5, "lo": 1, "hi": 31, "bonus": 1,
                 "draw_days": [1]},
    "bingo5": {"name": "ビンゴ5", "path": "bingo/index.html",
               "count": 8, "lo": 1, "hi": 40, "bonus": 0,
               "draw_days": [2], "bingo": True},
    "numbers3": {"name": "ナンバーズ3", "path": "numbers/numbers3/index.html",
                 "count": 3, "lo": 0, "hi": 9, "bonus": 0,
                 "draw_days": [0, 1, 2, 3, 4], "digits": True},
    "numbers4": {"name": "ナンバーズ4", "path": "numbers/numbers4/index.html",
                 "count": 4, "lo": 0, "hi": 9, "bonus": 0,
                 "draw_days": [0, 1, 2, 3, 4], "digits": True},
}
BINGO_COLUMNS = [(1, 5), (6, 10), (11, 15), (16, 20),
                 (21, 25), (26, 30), (31, 35), (36, 40)]
TIER_LABELS = ["1等", "2等", "3等", "4等", "5等", "6等", "7等",
               "ストレート", "ボックス", "セット（ストレート）",
               "セット（ボックス）", "ミニ"]


def fetch_html(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"Mizuho HTTP {e.code} for {url} "
                          "(403 from dev VM 2026-12-26; JP not auto)")
    except Exception as e:
        raise ScrapeError(f"Mizuho fetch failed for {url}: {e}")


def _text(page_html):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ",
               page_html, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("&nbsp;", " ").replace("　", " ")
    return re.sub(r"\s+", " ", s)


def _validate(game, nums, count, lo, hi, distinct=True):
    if len(nums) != count:
        raise ScrapeError(f"{game}: expected {count} numbers, got {nums}")
    if any(n < lo or n > hi for n in nums):
        raise ScrapeError(f"{game}: number out of range {lo}-{hi}: {nums}")
    if distinct and len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def _yen(amount):
    return f"{int(amount):,}円"


def _parse_date(text, game):
    m = re.search(r"(令和|平成)?\s*(\d{1,4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日",
                  text)
    if not m:
        raise ScrapeError(f"{game}: draw date not found on official page")
    era, y, mo, d = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    if era == "令和":
        y += 2018
    elif era == "平成":
        y += 1988
    try:
        return datetime(y, mo, d).date().isoformat()
    except ValueError:
        raise ScrapeError(f"{game}: unparseable draw date {m.group(0)!r}")


def _ints_after(text, marker, count, game, what):
    i = text.find(marker)
    if i < 0:
        raise ScrapeError(f"{game}: marker {marker!r} not found")
    nums = [int(n) for n in re.findall(r"(?<![\d,])(\d{1,2})(?![\d,])",
                                       text[i + len(marker):i + len(marker) + 200])]
    if len(nums) < count:
        raise ScrapeError(f"{game}: only {len(nums)} {what} after {marker!r}")
    return nums[:count]


def _prize_rows(text, game):
    rows = []
    for label in TIER_LABELS:
        # セット（ストレート）contains ストレート; skip bare labels that
        # only appear inside a セット label.
        for m in re.finditer(re.escape(label), text):
            if label in ("ストレート", "ボックス") and \
                    text[max(0, m.start() - 4):m.start()].endswith("セット（"):
                continue
            window = text[m.end():m.end() + 120]
            if "該当なし" in window[:40]:
                rows.append({"tier": label, "winners": 0,
                             "prize_per_winner": "該当なし"})
                break
            win = re.search(r"([\d,]+)\s*口", window)
            amt = re.search(r"([\d,]+)\s*円", window)
            if win and amt:
                rows.append({"tier": label,
                             "winners": int(win.group(1).replace(",", "")),
                             "prize_per_winner": _yen(amt.group(1).replace(",", ""))})
                break
    # Keep official order: 等 tiers ascending, then bet types as listed.
    order = {label: i for i, label in enumerate(TIER_LABELS)}
    rows.sort(key=lambda r: order[r["tier"]])
    return rows


def parse_page(game, page_html):
    """Mizuho result page HTML -> draw dict (br-compatible shape)."""
    spec = GAMES[game]
    text = _text(page_html)
    m = re.search(r"第\s*([\d,]+)\s*回", text)
    if not m:
        raise ScrapeError(f"{game}: draw number (第N回) not found")
    draw = {
        "date": _parse_date(text, game),
        "game": game,
        "game_name": spec["name"],
        "draw_no": int(m.group(1).replace(",", "")),
        "rounds": [],
        "prize_breakdown": _prize_rows(text, game),
        "next_draw_date": None,  # builder derives from draw_days
        "next_jackpot": None,
        "next_draw_promo": None,
        "carryover": None,
        "source_url": f"{BASE}/{spec['path']}",
    }
    if spec.get("digits"):
        dm = re.search(r"当[せ選]ん数字[^0-9]{0,20}(\d{%d})(?!\d)" % spec["count"],
                       text) or \
            re.search(r"当[せ選]ん番号[^0-9]{0,20}(\d{%d})(?!\d)" % spec["count"],
                      text)
        if not dm:
            raise ScrapeError(f"{game}: winning digits not found")
        digits = dm.group(1)
        draw["rounds"] = [{"label": None,
                           "main": [int(c) for c in digits],
                           "extra": [], "digits": digits}]
    elif spec.get("bingo"):
        tokens = [int(n) for n in
                  re.findall(r"(?<![\d,])(\d{1,2})(?![\d,])", text)]
        main = None
        for i in range(len(tokens) - 7):
            cand = tokens[i:i + 8]
            if all(lo <= n <= hi for n, (lo, hi) in zip(cand, BINGO_COLUMNS)):
                main = cand
                break
        if main is None:
            raise ScrapeError(f"{game}: 8 grid numbers not found")
        _validate(game, main, 8, 1, 40)
        draw["rounds"] = [{"label": None, "main": main, "extra": []}]
    else:
        main = sorted(_ints_after(text, "本数字", spec["count"], game, "本数字"))
        _validate(game, main, spec["count"], spec["lo"], spec["hi"])
        bonus = sorted(_ints_after(text, "ボーナス数字", spec["bonus"],
                                   game, "ボーナス数字"))
        _validate(game, bonus, spec["bonus"], spec["lo"], spec["hi"])
        if set(bonus) & set(main):
            raise ScrapeError(f"{game}: bonus overlaps main: {main} {bonus}")
        draw["rounds"] = [{"label": None, "main": main, "extra": bonus}]
    if spec.get("carryover"):
        cm = re.search(r"キャリーオーバー[^0-9]{0,30}([\d,]+)\s*円", text)
        if cm and int(cm.group(1).replace(",", "")) > 0:
            draw["carryover"] = _yen(cm.group(1).replace(",", ""))
            draw["next_jackpot"] = draw["carryover"]
    draw["jackpot"] = draw["carryover"]
    return draw


def _signature(draw):
    return json.dumps(draw.get("rounds"), sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None, page_html=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Japan game: {game!r}")
    if page_html is None:
        page_html = fetch_html(f"{BASE}/{GAMES[game]['path']}")
    draw = parse_page(game, page_html)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    if not draw["prize_breakdown"]:
        warnings.append(f"{game}: no prize rows parsed — verify page layout")
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official draw {draw['draw_no']} older than "
                f"stored {stored_latest['draw_no']} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for draw {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        gap = draw["draw_no"] - stored_latest["draw_no"]
        if gap > 1:
            warnings.append(
                f"{game}: draw gap {stored_latest['draw_no']} -> "
                f"{draw['draw_no']} (history may miss draws; Mizuho pages "
                "carry back numbers, backfill manually)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot") if k in draw}
        history = [entry] + [h for h in history
                             if h["draw_no"] != draw["draw_no"]]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def run(data_dir):
    """Scrape all games vs stored data; write JSON. Returns (results, warnings)."""
    import os as _os
    results, warnings = {}, []
    for game in GAMES:
        latest = history = None
        try:
            with open(_os.path.join(data_dir, f"{game}.json"), encoding="utf-8") as f:
                latest = json.load(f)
            with open(_os.path.join(data_dir, f"{game}-history.json"), encoding="utf-8") as f:
                history = json.load(f)
        except (OSError, ValueError):
            pass
        r = scrape_game(game, latest, history)
        warnings.extend(r["warnings"])
        results[game] = r["latest"]
        _os.makedirs(data_dir, exist_ok=True)
        with open(_os.path.join(data_dir, f"{game}.json"), "w", encoding="utf-8") as f:
            json.dump(r["latest"], f, ensure_ascii=False, indent=1); f.write("\n")
        with open(_os.path.join(data_dir, f"{game}-history.json"), "w", encoding="utf-8") as f:
            json.dump(r["history"], f, ensure_ascii=False, indent=1); f.write("\n")
    return results, warnings


def main(argv=None):
    import os as _os, sys
    argv = argv if argv is not None else sys.argv[1:]
    here = _os.path.dirname(_os.path.abspath(__file__))
    data_dir = _os.path.join(here, "..", "data", "jp")
    if "--data-dir" in argv:
        data_dir = argv[argv.index("--data-dir") + 1]
    try:
        results, warnings = run(_os.path.normpath(data_dir))
    except ScrapeError as e:
        print(f"VALIDATION FAILED, nothing published: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for game, d in results.items():
        print(f"{d['game_name']}: 第{d['draw_no']}回 {d['date']} {d['rounds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
