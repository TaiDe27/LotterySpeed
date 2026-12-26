#!/usr/bin/env python3
"""Vietnam (Vietlott) results scraper for lotteryspeed.com (site CLI).

CLI: python3 vn.py [--data-dir DIR] — writes data/vn/<game>.json +
history. Lambda copy at lambda/vn_scrape.py; keep in sync.

Official source only: https://vietlott.vn (Công ty Xổ số Điện toán
Việt Nam). Provincial xổ số kiến thiết games are NOT covered.
Result-page paths below follow Vietlott's public URL scheme
(/vi/trung-thuong/ket-qua-trung-thuong/<game>) but could not be
verified live on 2026-12-26: every vietlott.vn URL returned HTTP 403
(Cloudflare "Just a moment..." challenge) or a dropped connection
from the dev VM. VN is therefore NOT in the {} auto set; test
{"country":"vn"} after deploy and fix paths/parser against the real
DOM before scheduling. Seed data was cross-checked across multiple
reports of the official Vietlott results, including Vietlott's own
verified Facebook result graphics (see DEPLOY notes from coordinator).

Parser design (defensive, publish-nothing-on-doubt): the official
page must name the game, carry a kỳ (draw) number and a dd/mm/yyyy
date whose weekday matches the game's draw days, and yield exactly
the expected count of in-range distinct numbers (20 sets of 3-digit
strings for Max 3D / Max 3D Pro, preserving leading zeros). Anything
ambiguous raises ScrapeError. Prize tables are extracted only when
rows parse cleanly; otherwise prize_breakdown stays empty.

Draw schedule Asia/Ho_Chi_Minh (Vietlott calendar, Dec 2026):
Mega 6/45 Wed/Fri/Sun 18:00, Power 6/55 Tue/Thu/Sat 18:00,
Max 3D Mon/Wed/Fri 18:00, Max 3D Pro Tue/Thu/Sat 18:00,
Lotto 5/35 daily 13:00 + 21:00, Keno daily every 8 minutes
06:08-21:52 (observed cadence; some secondary sources say 10 min).
Bingo18 exists but is out of scope for this build.
Pure stdlib; scrape_game() storage-pure like uk/es/mx/br.
"""
import html as _html
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

BASE = "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vietlott.vn/",
}

# count/range validation per game; extra = số đặc biệt (power/lotto);
# sets = 3-digit prize sets (max-3d / max-3d-pro: 2/4/6/8 per tier)
GAMES = {
    "mega-6-45": {"name": "Mega 6/45", "path": "645", "count": 6,
                  "lo": 1, "hi": 45, "draw_days": [2, 4, 6],
                  "times": ["18:00"]},
    "power-6-55": {"name": "Power 6/55", "path": "655", "count": 6,
                   "lo": 1, "hi": 55, "draw_days": [1, 3, 5],
                   "times": ["18:00"], "extra_count": 1,
                   "extra_lo": 1, "extra_hi": 55},
    "lotto-5-35": {"name": "Lotto 5/35", "path": "535", "count": 5,
                   "lo": 1, "hi": 35, "draw_days": [0, 1, 2, 3, 4, 5, 6],
                   "times": ["13:00", "21:00"], "extra_count": 1,
                   "extra_lo": 1, "extra_hi": 12},
    "max-3d": {"name": "Max 3D", "path": "max-3d", "count": 0,
               "lo": 0, "hi": 999, "draw_days": [0, 2, 4],
               "times": ["18:00"], "sets": [2, 4, 6, 8]},
    "max-3d-pro": {"name": "Max 3D Pro", "path": "max-3d-pro", "count": 0,
                   "lo": 0, "hi": 999, "draw_days": [1, 3, 5],
                   "times": ["18:00"], "sets": [2, 4, 6, 8]},
    "keno": {"name": "Keno", "path": "keno", "count": 20,
             "lo": 1, "hi": 80, "draw_days": [0, 1, 2, 3, 4, 5, 6],
             "times": ["06:08-21:52"]},
}
TIER_LABELS = ["Giải Đặc biệt", "Giải Nhất", "Giải Nhì", "Giải Ba"]
HISTORY_CAP = 100  # Keno draws ~120/day; cap keeps JSON bounded


def fetch_html(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"Vietlott HTTP {e.code} for {url} "
                          "(Cloudflare blocks some egress; VN not auto)")
    except Exception as e:
        raise ScrapeError(f"Vietlott fetch failed for {url}: {e}")


def _text(page):
    """HTML -> visible text, tags to spaces, entities unescaped."""
    page = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    return _html.unescape(re.sub(r"(?s)<[^>]+>", " ", page))


def _vnd(value):
    """12345678901 -> '12.345.678.901 đồng' (vi-VN grouping)."""
    if value is None:
        return None
    return f"{int(round(float(value))):,}".replace(",", ".") + " đồng"


def _ty(value):
    """12345678901 -> '≈12,3 tỷ đồng'."""
    if value is None:
        return None
    return "≈" + f"{float(value) / 1e9:.1f}".replace(".", ",") + " tỷ đồng"


def _validate(game, nums, count, lo, hi, distinct=True):
    if len(nums) != count:
        raise ScrapeError(f"{game}: expected {count} numbers, got {nums}")
    if any(n < lo or n > hi for n in nums):
        raise ScrapeError(f"{game}: number out of range {lo}-{hi}: {nums}")
    if distinct and len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def _next_draw(spec, date_iso, draw_time):
    """Next scheduled (date, time) strictly after this draw."""
    from datetime import date as _date
    d = _date.fromisoformat(date_iso)
    if spec["times"] == ["06:08-21:52"]:  # Keno: every 8 minutes
        if draw_time:
            h, mi = (int(x) for x in draw_time.split(":"))
            nxt = h * 60 + mi + 8
            if nxt <= 21 * 60 + 52:
                return date_iso, f"{nxt // 60:02d}:{nxt % 60:02d}"
        return (d + timedelta(days=1)).isoformat(), "06:08"
    times = [t for t in spec["times"] if ":" in t and "-" not in t]
    if draw_time and times:
        later = [t for t in times if t > draw_time]
        if later:
            return date_iso, later[0]
    d += timedelta(days=1)
    while d.weekday() not in spec["draw_days"]:
        d += timedelta(days=1)
    return d.isoformat(), (times[0] if times else None)


def parse_payload(game, page):
    """Official Vietlott result page HTML -> draw dict (br rounds shape)."""
    spec = GAMES[game]
    if not isinstance(page, str) or spec["name"].lower() not in page.lower():
        raise ScrapeError(f"{game}: page does not name {spec['name']}")
    text = _text(page)
    m = re.search(r"[Kk]ỳ(?:\s*quay(?:\s*thưởng)?)?\s*#?\s*0*(\d{3,7})\b", text)
    if not m:
        raise ScrapeError(f"{game}: no kỳ (draw number) found on page")
    draw_no = int(m.group(1))
    dm = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    if not dm:
        raise ScrapeError(f"{game}: no dd/mm/yyyy date found on page")
    from datetime import date as _date
    try:
        d = _date(int(dm.group(3)), int(dm.group(2)), int(dm.group(1)))
    except ValueError:
        raise ScrapeError(f"{game}: unparseable date {dm.group(0)!r}")
    if d.weekday() not in spec["draw_days"]:
        raise ScrapeError(
            f"{game}: date {d} weekday {d.weekday()} not a draw day "
            f"{spec['draw_days']} — refusing to publish")
    tm = re.search(r"\b([01]\d|2[0-3]):([0-5]\d)\b", text)
    draw_time = tm.group(0) if tm else (
        spec["times"][0] if len(spec["times"]) == 1 and
        "-" not in spec["times"][0] else None)
    # Numbers: ball-like tokens after the draw header. Take the first
    # run that satisfies the game's shape; anything else is refused.
    after = text[m.end():]
    # Strip date/time/money tokens so their digits cannot be mistaken
    # for drawn numbers (e.g. 25/12/2026, 18:00, 21.251.185.000).
    after = re.sub(r"\b\d{1,2}/\d{1,2}/\d{4}\b", " ", after)
    after = re.sub(r"\b(?:[01]\d|2[0-3]):[0-5]\d\b", " ", after)
    after = re.sub(r"\b\d{1,3}(?:\.\d{3})+\b", " ", after)
    draw = {
        "date": d.isoformat(), "game": game, "game_name": spec["name"],
        "draw_no": draw_no, "draw_time": draw_time, "rounds": [],
        "prize_breakdown": [], "next_draw_date": None,
        "next_draw_time": None, "next_jackpot": None,
        "next_draw_promo": None, "jackpot": None, "jackpot_ty": None,
        "source_url": f"{BASE}/{spec['path']}",
    }
    if spec.get("sets"):
        sets = re.findall(r"(?<!\d)(\d{3})(?!\d)", after)
        need = sum(spec["sets"])
        if len(sets) < need:
            raise ScrapeError(f"{game}: expected {need} 3-digit sets, "
                              f"found {len(sets)}")
        sets = sets[:need]
        pos = 0
        for label, n in zip(TIER_LABELS, spec["sets"]):
            draw["rounds"].append({"label": label, "main": [], "extra": [],
                                   "sets": sets[pos:pos + n]})
            pos += n
    else:
        nums = [int(x) for x in re.findall(r"(?<!\d)(\d{1,2})(?!\d)", after)
                if spec["lo"] <= int(x) <= max(spec["hi"],
                                               spec.get("extra_hi", 0))]
        need = spec["count"] + spec.get("extra_count", 0)
        # First `need` distinct-in-main numbers in page order.
        main, extra, seen = [], [], set()
        for n in nums:
            if len(main) < spec["count"]:
                if n in seen or n > spec["hi"]:
                    continue
                main.append(n); seen.add(n)
            elif len(extra) < spec.get("extra_count", 0):
                if not (spec["extra_lo"] <= n <= spec["extra_hi"]):
                    continue
                extra.append(n)
            else:
                break
        _validate(game, sorted(main), spec["count"], spec["lo"], spec["hi"])
        if spec.get("extra_count"):
            _validate(game, extra, spec["extra_count"],
                      spec["extra_lo"], spec["extra_hi"], distinct=False)
        draw["rounds"] = [{"label": None, "main": sorted(main),
                           "extra": extra}]
    # Jackpot value when the page states one near the word Jackpot/Độc đắc.
    jm = re.search(r"(?:Jackpot|Độc đắc)[^0-9]{0,40}([\d.]{7,})\s*(?:đồng|đ|VNĐ)?",
                   text, re.I)
    if jm:
        try:
            value = int(jm.group(1).replace(".", ""))
        except ValueError:
            value = None
        if value and value >= 1_000_000:
            draw["jackpot"] = _vnd(value)
            draw["jackpot_ty"] = _ty(value)
    nd, nt = _next_draw(spec, draw["date"], draw_time)
    draw["next_draw_date"], draw["next_draw_time"] = nd, nt
    return draw


def _signature(draw):
    return json.dumps(draw.get("rounds"), sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Vietnam game: {game!r}")
    if payload is None:
        payload = fetch_html(f"{BASE}/{GAMES[game]['path']}")
    draw = parse_payload(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official kỳ {draw['draw_no']} older than "
                f"stored {stored_latest['draw_no']} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for kỳ {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        gap = draw["draw_no"] - stored_latest["draw_no"]
        if gap > 1:
            warnings.append(
                f"{game}: kỳ gap {stored_latest['draw_no']} -> "
                f"{draw['draw_no']} (history may miss draws"
                + ("; expected for Keno unless polled every 8 min"
                   if game == "keno" else "") + ")")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "draw_time", "rounds", "jackpot")
                 if k in draw}
        history = ([entry] + [h for h in history
                              if h["draw_no"] != draw["draw_no"]])[:HISTORY_CAP]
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
    data_dir = _os.path.join(here, "..", "data", "vn")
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
        print(f"{d['game_name']}: kỳ {d['draw_no']} {d['date']} {d['rounds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
