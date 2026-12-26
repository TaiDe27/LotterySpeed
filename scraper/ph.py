#!/usr/bin/env python3
"""Philippines (PCSO) results scraper for lotteryspeed.com (site CLI).

CLI: python3 ph.py [--data-dir DIR] — writes data/ph/<game>.json +
history. Lambda copy at lambda/ph_scrape.py; keep in sync.

Official sources only:
1. Primary: LottoMatik, the official PCSO online hub
   (lottomatik.pcso.gov.ph). Its results pages load from
   https://lottomatik-backend.api-lottomatik.workers.dev
   /api/results/v1/months/YYYY-MM — one JSON payload with every game
   of that month: {id, lottery, drawDate, drawTime (+08), result[],
   jackpot, totalWinners, updatedAt}. Verified live 2026-12-26:
   HTTP 200 from the dev VM, same-day 14:00/17:00 2D/3D results
   already present at 20:15 PHT, numbers identical to the official
   pcso.gov.ph table for 2026-12-23..25.
2. Cross-check: https://www.pcso.gov.ph/searchlottoresult.aspx —
   server-rendered table, but (a) HTTP 403 from the dev VM
   (datacenter egress) on 2026-12-26 and (b) lags: at 20:15 PHT on
   2026-12-26 its newest rows were still the 2026-12-25 draws
   (batch1-source-feasibility.md timing-lag note confirmed).
   Lambda (Sydney) egress to either host is unproven — PH is NOT in
   the auto set; test {"country":"ph"} after deploy.

Fresh-draw quirk: jackpot/totalWinners arrive as 0 for the newest
2D/3D draws and are filled in later (fixed prizes ₱4,000 / ₱4,500).
jackpot 0 is stored as null (not yet posted), never displayed as ₱0,
and a later fill-in for the same draw updates latest + history
without counting as a new draw. Numbers for an already-stored draw
must never change — that raises ScrapeError and nothing publishes.

Draw schedule Asia/Manila (verified from Dec 2026 official data):
21:00 games — Ultra 6/58 Tue/Fri/Sun, Grand 6/55 Mon/Wed/Sat,
Super 6/49 Tue/Thu/Sun, Mega 6/45 Mon/Wed/Fri, Lotto 6/42 + 6D
Tue/Thu/Sat, 4D Mon/Wed/Fri. 3D (Swertres) + 2D (EZ2) daily
14:00/17:00/21:00. Next-draw jackpot is not in the API payload, so
next_jackpot stays null; prize-tier breakdowns are not published in
either official web source, so prize_breakdown stays empty.
Pure stdlib; scrape_game() storage-pure like uk/br/mx.
"""
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _MNL = ZoneInfo("Asia/Manila")
except Exception:
    _MNL = timezone(timedelta(hours=8))

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

API = "https://lottomatik-backend.api-lottomatik.workers.dev" \
      "/api/results/v1/months"
SOURCE_URL = "https://www.pcso.gov.ph/searchlottoresult.aspx"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "fil-PH,fil;q=0.9,en;q=0.8",
    "Origin": "https://lottomatik.pcso.gov.ph",
    "Referer": "https://lottomatik.pcso.gov.ph/",
}

# code = LottoMatik lottery code; count/range validation per game.
# kind: lotto = distinct numbers, sorted for display; pair = 2D
# (1-31, order matters, repeats allowed); digits = 0-9 in order.
GAMES = {
    "ultra-lotto-6-58": {"name": "Ultra Lotto 6/58", "code": "UL58",
                         "kind": "lotto", "count": 6, "lo": 1, "hi": 58,
                         "draw_days": [1, 4, 6], "draw_times": ["21:00"]},
    "grand-lotto-6-55": {"name": "Grand Lotto 6/55", "code": "GL55",
                         "kind": "lotto", "count": 6, "lo": 1, "hi": 55,
                         "draw_days": [0, 2, 5], "draw_times": ["21:00"]},
    "super-lotto-6-49": {"name": "Super Lotto 6/49", "code": "SL49",
                         "kind": "lotto", "count": 6, "lo": 1, "hi": 49,
                         "draw_days": [1, 3, 6], "draw_times": ["21:00"]},
    "mega-lotto-6-45": {"name": "Mega Lotto 6/45", "code": "ML45",
                        "kind": "lotto", "count": 6, "lo": 1, "hi": 45,
                        "draw_days": [0, 2, 4], "draw_times": ["21:00"]},
    "lotto-6-42": {"name": "Lotto 6/42", "code": "LOTTO42",
                   "kind": "lotto", "count": 6, "lo": 1, "hi": 42,
                   "draw_days": [1, 3, 5], "draw_times": ["21:00"]},
    "6d-lotto": {"name": "6D Lotto", "code": "6DL",
                 "kind": "digits", "count": 6, "lo": 0, "hi": 9,
                 "draw_days": [1, 3, 5], "draw_times": ["21:00"]},
    "4d-lotto": {"name": "4D Lotto", "code": "4DL",
                 "kind": "digits", "count": 4, "lo": 0, "hi": 9,
                 "draw_days": [0, 2, 4], "draw_times": ["21:00"]},
    "3d-lotto": {"name": "3D Lotto (Swertres)", "code": "3DL",
                 "kind": "digits", "count": 3, "lo": 0, "hi": 9,
                 "draw_days": [0, 1, 2, 3, 4, 5, 6],
                 "draw_times": ["14:00", "17:00", "21:00"]},
    "2d-lotto": {"name": "2D Lotto (EZ2)", "code": "2DL",
                 "kind": "pair", "count": 2, "lo": 1, "hi": 31,
                 "draw_days": [0, 1, 2, 3, 4, 5, 6],
                 "draw_times": ["14:00", "17:00", "21:00"]},
}
HISTORY_CAP = 30


def fetch_month(month, timeout=30):
    """month = 'YYYY-MM'. Returns the raw draws list for that month."""
    url = f"{API}/{month}"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"LottoMatik API HTTP {e.code} for {url}")
    except Exception as e:
        raise ScrapeError(f"LottoMatik API fetch failed for {url}: {e}")
    try:
        payload = json.loads(body)
    except ValueError:
        raise ScrapeError(f"LottoMatik API returned non-JSON for {url}: "
                          f"{body[:120]!r}")
    draws = (payload.get("data") or {}).get("draws")
    if not payload.get("ok") or not isinstance(draws, list):
        raise ScrapeError(f"LottoMatik API unexpected payload for {url}")
    return draws


def fetch_draws(now=None):
    """Current + previous Manila month, so a draw just after midnight
    on the 1st still finds the previous month's latest."""
    now = now or datetime.now(_MNL)
    months = [now.strftime("%Y-%m")]
    prev = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    if prev != months[0]:
        months.append(prev)
    draws = []
    for month in months:
        draws.extend(fetch_month(month))
    return draws


def _php(value):
    """1234567.8 -> '₱1,234,567.80' (official PCSO grouping).
    0/None -> None: fresh draws post jackpot 0 before fill-in."""
    if not value:
        return None
    return f"₱{float(value):,.2f}"


def _validate(game, nums):
    spec = GAMES[game]
    if len(nums) != spec["count"]:
        raise ScrapeError(f"{game}: expected {spec['count']} numbers, "
                          f"got {nums}")
    if any(n < spec["lo"] or n > spec["hi"] for n in nums):
        raise ScrapeError(f"{game}: number out of range "
                          f"{spec['lo']}-{spec['hi']}: {nums}")
    if spec["kind"] == "lotto" and len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def parse_draw(game, row):
    """One LottoMatik API row -> draw dict (br-compatible rounds)."""
    spec = GAMES[game]
    if row.get("lottery") != spec["code"]:
        raise ScrapeError(f"{game}: row lottery {row.get('lottery')!r} "
                          f"!= {spec['code']!r}")
    date = str(row.get("drawDate") or "")
    time = str(row.get("drawTime") or "")[:5]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or \
            time not in spec["draw_times"]:
        raise ScrapeError(f"{game}: bad draw date/time {date!r} {time!r}")
    try:
        nums = [int(str(v).strip()) for v in row.get("result") or []]
    except ValueError:
        raise ScrapeError(f"{game}: non-numeric result {row.get('result')!r}")
    _validate(game, nums)
    m = re.search(r"(\d+)$", str(row.get("id") or ""))
    if not m:
        raise ScrapeError(f"{game}: row id has no draw number: "
                          f"{row.get('id')!r}")
    if spec["kind"] == "lotto":
        rounds = [{"label": None, "main": sorted(nums), "extra": []}]
    elif spec["kind"] == "digits":
        rounds = [{"label": None, "main": nums, "extra": [],
                   "digits": "".join(str(n) for n in nums)}]
    else:  # pair, order matters
        rounds = [{"label": None, "main": nums, "extra": []}]
    jackpot = _php(row.get("jackpot"))
    return {
        "date": date,
        "time": time,
        "game": game,
        "game_name": spec["name"],
        "draw_no": int(m.group(1)),
        "draw_id": str(row.get("id")),
        "rounds": rounds,
        "prize_breakdown": [],
        "jackpot": jackpot,
        "winners": int(row.get("totalWinners") or 0) if jackpot else None,
        "next_draw_date": None,
        "next_jackpot": None,
        "source_url": SOURCE_URL,
    }


def _key(draw):
    return (draw["date"], draw.get("time") or "21:00", draw["draw_no"])


def _signature(draw):
    return json.dumps(draw.get("rounds"), sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Fetch + validate one game. payload = raw draws list (all games,
    both months); fetched live when None. Returns {latest, history,
    is_new, warnings}. Raises ScrapeError on any problem."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Philippines game: {game!r}")
    if payload is None:
        payload = fetch_draws()
    rows = [r for r in payload if r.get("lottery") == GAMES[game]["code"]]
    if not rows:
        raise ScrapeError(f"{game}: no rows in LottoMatik payload")
    draws = sorted((parse_draw(game, r) for r in rows), key=_key,
                   reverse=True)
    # Same draw listed twice (month overlap) must agree on numbers.
    seen = {}
    for d in draws:
        if d["draw_no"] in seen and _signature(d) != _signature(seen[d["draw_no"]]):
            raise ScrapeError(f"{game}: conflicting numbers for draw "
                              f"{d['draw_no']} in payload")
        seen.setdefault(d["draw_no"], d)
    draw = draws[0]
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    is_new = stored_latest is None or _key(draw) > _key(stored_latest)
    if stored_latest is not None:
        if _key(draw) < _key(stored_latest):
            raise ScrapeError(
                f"{game}: official latest {_key(draw)} older than stored "
                f"{_key(stored_latest)} — refusing to regress")
        if _key(draw) == _key(stored_latest) and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for draw {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        if is_new and draw["draw_no"] - stored_latest["draw_no"] > 1:
            warnings.append(
                f"{game}: draw gap {stored_latest['draw_no']} -> "
                f"{draw['draw_no']} (missed draws backfilled from the "
                "month payload into history)")
    # History: merge every payload draw (backfills gaps + jackpot
    # fill-ins) over stored history, newest first, capped.
    merged = {h["draw_no"]: h for h in (stored_history or [])}
    for d in draws:
        entry = {k: d[k] for k in
                 ("date", "time", "draw_no", "rounds", "jackpot", "winners")}
        old = merged.get(d["draw_no"])
        if old is not None and _signature(entry) != _signature(old):
            raise ScrapeError(
                f"{game}: history numbers for draw {d['draw_no']} changed "
                "vs stored copy — refusing to publish")
        # A jackpot fill-in replaces the null; never erase a known one.
        if old is not None and entry["jackpot"] is None:
            entry["jackpot"], entry["winners"] = old.get("jackpot"), \
                old.get("winners")
        merged[d["draw_no"]] = entry
    history = sorted(merged.values(), key=_key, reverse=True)[:HISTORY_CAP]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}

def run(data_dir):
    """Scrape all games (one payload fetch) vs stored data; write JSON.
    Returns (results, warnings). All games validate before any write."""
    import os as _os
    payload = fetch_draws()
    results, warnings, pending = {}, [], {}
    for game in GAMES:
        latest = history = None
        try:
            with open(_os.path.join(data_dir, f"{game}.json"), encoding="utf-8") as f:
                latest = json.load(f)
            with open(_os.path.join(data_dir, f"{game}-history.json"), encoding="utf-8") as f:
                history = json.load(f)
        except (OSError, ValueError):
            pass
        r = scrape_game(game, latest, history, payload=payload)
        warnings.extend(r["warnings"])
        results[game] = r["latest"]
        pending[game] = r
    _os.makedirs(data_dir, exist_ok=True)
    for game, r in pending.items():
        with open(_os.path.join(data_dir, f"{game}.json"), "w", encoding="utf-8") as f:
            json.dump(r["latest"], f, ensure_ascii=False, indent=1); f.write("\n")
        with open(_os.path.join(data_dir, f"{game}-history.json"), "w", encoding="utf-8") as f:
            json.dump(r["history"], f, ensure_ascii=False, indent=1); f.write("\n")
    return results, warnings


def main(argv=None):
    import os as _os, sys
    argv = argv if argv is not None else sys.argv[1:]
    here = _os.path.dirname(_os.path.abspath(__file__))
    data_dir = _os.path.join(here, "..", "data", "ph")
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
        print(f"{d['game_name']}: draw {d['draw_no']} {d['date']} "
              f"{d['time']} {d['rounds']} jackpot={d['jackpot']} "
              f"winners={d['winners']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
