#!/usr/bin/env python3
"""Thailand Government Lottery (สลากกินแบ่งรัฐบาล, GLO) scraper (site CLI).

CLI: python3 th.py [--data-dir DIR] — writes data/th/government-lottery.json
+ history. Lambda copy at lambda/th_scrape.py; keep in sync.

Official source only: Government Lottery Office (สำนักงานสลากกินแบ่งรัฐบาล),
https://www.glo.or.th — POST /api/lottery/getLatestLottery (latest draw,
no body needed) and POST /api/checking/getLotteryResult with
{"date":"17","month":"12","year":"2026"} (draw by date; response.result).
Verified live from the dev VM 2026-12-26: homepage + check-reward page
HTTP 200; getLatestLottery HTTP 200 in ~35s first call, by-date calls
~1.3s but intermittently "Remote end closed connection" (retry helps).
Bare glo.or.th (no www) returned an empty reply — always use www.
Response schema: response{date, period:[47,48], pdf_url, data:{first,
near1, second, third, fourth, fifth, last3f, last3b, last2}, n3{...}}.
Numbers are zero-padded strings — never int() them (leading zeros matter).
n3 (สลากตัวเลขสามหลัก) is a separate game and is NOT published here.
Note: GLO data catalogue licence is reported non-commercial — coordinator
to confirm terms before monetising TH pages.

Draws: 1st + 16th monthly, broadcast from 14:30 Asia/Bangkok; shifted
for major holidays (e.g. 16 Dec 2026 -> 17 Dec; 1 Jan 2027 -> 2 Jan;
16 Jan 2027 -> 17 Jan). Trust the API `date`, never assume 1/16.
Fixed prizes, no jackpot/rollover. Pure stdlib; scrape_game()
storage-pure like uk/br/vn. TH is NOT auto until coordinator wires it.
"""
import json
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

BASE = "https://www.glo.or.th"
LATEST_URL = BASE + "/api/lottery/getLatestLottery"
BY_DATE_URL = BASE + "/api/checking/getLotteryResult"
SOURCE_URL = BASE + "/mission/reward-payment/check-reward"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Accept-Language": "th-TH,th;q=0.9",
    "Referer": BASE + "/",
}

GAMES = {
    "government-lottery": {"name": "สลากกินแบ่งรัฐบาล",
                           "name_en": "Thailand Government Lottery"},
}

# tier key -> (count, digits, fixed prize baht per ticket)
TIERS = [
    ("first", 1, 6, 6000000),
    ("near1", 2, 6, 100000),
    ("second", 5, 6, 200000),
    ("third", 10, 6, 80000),
    ("fourth", 50, 6, 40000),
    ("fifth", 100, 6, 20000),
    ("last3f", 2, 3, 4000),
    ("last3b", 2, 3, 4000),
    ("last2", 1, 2, 2000),
]

# Announced holiday shifts (nominal -> actual), GLO announcements
# reported Dec 2026. Extend only from official announcements.
NEXT_DRAW_OVERRIDES = {"2027-01-01": "2027-01-02",
                       "2027-01-16": "2027-01-17"}


def next_draw_date(draw_iso):
    """Nominal next 1st/16th after a draw, with announced shifts."""
    d = date.fromisoformat(draw_iso)
    cand = [date(d.year, d.month, 1), date(d.year, d.month, 16)]
    nxt = d.replace(day=28) + timedelta(days=4)
    cand += [date(nxt.year, nxt.month, 1), date(nxt.year, nxt.month, 16)]
    nominal = min(c for c in cand if c > d).isoformat()
    return NEXT_DRAW_OVERRIDES.get(nominal, nominal)


def fetch_json(url, body=None, timeout=60, retries=3):
    """POST JSON to GLO; intermittent connection drops -> bounded retry."""
    data = json.dumps(body or {}).encode("utf-8")
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            raise ScrapeError(f"GLO API HTTP {e.code} for {url}")
        except Exception as e:  # connection closed / timeout: retry
            last = e
            if attempt + 1 < retries:
                time.sleep(3 * (attempt + 1))
    else:
        raise ScrapeError(f"GLO API fetch failed for {url}: {last}")
    try:
        return json.loads(text)
    except ValueError:
        raise ScrapeError(f"GLO API returned non-JSON for {url}: {text[:120]!r}")


def _result(payload):
    """Unwrap latest (response) and by-date (response.result) shapes."""
    if not isinstance(payload, dict):
        raise ScrapeError("GLO payload is not an object")
    resp = payload.get("response")
    if isinstance(resp, dict) and isinstance(resp.get("result"), dict):
        resp = resp["result"]
    if not isinstance(resp, dict) or not resp.get("date") or \
            not isinstance(resp.get("data"), dict):
        raise ScrapeError("GLO payload missing response date/data "
                          "(no draw on that date, or result not out yet)")
    return resp


def parse_payload(game, payload):
    """GLO API JSON -> draw dict. Raises ScrapeError on any gap."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Thailand game: {game!r}")
    resp = _result(payload)
    try:
        draw_date = date.fromisoformat(resp["date"])
    except (ValueError, TypeError):
        raise ScrapeError(f"unparseable GLO date: {resp.get('date')!r}")
    prizes = []
    for key, count, digits, prize_baht in TIERS:
        tier = resp["data"].get(key)
        if not isinstance(tier, dict):
            raise ScrapeError(f"GLO payload missing tier {key}")
        numbers = [str(n.get("value", "")).strip()
                   for n in tier.get("number") or []]
        if len(numbers) != count:
            raise ScrapeError(f"{key}: expected {count} numbers, "
                              f"got {len(numbers)}: {numbers}")
        if any(len(n) != digits or not n.isdigit() for n in numbers):
            raise ScrapeError(f"{key}: numbers must be {digits} digits: {numbers}")
        if len(set(numbers)) != len(numbers):
            raise ScrapeError(f"{key}: duplicate numbers: {numbers}")
        try:
            price = int(float(tier.get("price")))
        except (TypeError, ValueError):
            raise ScrapeError(f"{key}: unparseable price {tier.get('price')!r}")
        if price != prize_baht:
            raise ScrapeError(f"{key}: prize {price} baht != fixed table "
                              f"{prize_baht} — refusing to publish until "
                              "the prize table change is verified")
        prizes.append({"key": key, "numbers": sorted(numbers),
                       "prize_baht": price})
    by_key = {p["key"]: p["numbers"] for p in prizes}
    first = int(by_key["first"][0])
    expect_near = sorted(f"{(first + d) % 1000000:06d}" for d in (-1, 1))
    if by_key["near1"] != expect_near:
        raise ScrapeError(f"near1 {by_key['near1']} is not first±1 "
                          f"({expect_near}) — refusing to publish")
    period = resp.get("period")
    return {
        "date": draw_date.isoformat(),
        "buddhist_year": draw_date.year + 543,
        "game": game,
        "game_name": GAMES[game]["name"],
        "game_name_en": GAMES[game]["name_en"],
        "draw_no": None,  # GLO identifies draws by date (+ period sets)
        "period": period if isinstance(period, list) else None,
        "draw_time": "14:30",
        "rounds": [{"label": None,
                    "main": [int(c) for c in by_key["first"][0]],
                    "extra": [], "digits": by_key["first"][0]}],
        "prizes": prizes,
        "prize_breakdown": [],
        "next_draw_date": next_draw_date(draw_date.isoformat()),
        "next_draw_time": "14:30",
        "next_jackpot": None,  # fixed prizes; no jackpot or rollover
        "next_draw_promo": None,
        "jackpot": None,
        "pdf_url": resp.get("pdf_url"),
        "source_url": SOURCE_URL,
    }


def _signature(draw):
    return json.dumps(draw.get("prizes"), sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Thailand game: {game!r}")
    if payload is None:
        payload = fetch_json(LATEST_URL)
    draw = parse_payload(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["date"] > stored_latest["date"]
    if stored_latest is not None:
        if draw["date"] < stored_latest["date"]:
            raise ScrapeError(
                f"{game}: official draw {draw['date']} older than stored "
                f"{stored_latest['date']} — refusing to regress")
        if draw["date"] == stored_latest["date"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for {draw['date']} changed vs stored "
                "copy — refusing to publish")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "buddhist_year", "period", "rounds", "prizes",
                  "pdf_url")}
        history = [entry] + [h for h in history if h["date"] != draw["date"]]
        history.sort(key=lambda h: h["date"], reverse=True)
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def fetch_draw(game, draw_iso):
    """One historical draw by date (backfill); returns draw dict."""
    d = date.fromisoformat(draw_iso)
    payload = fetch_json(BY_DATE_URL, {"date": f"{d.day:02d}",
                                       "month": f"{d.month:02d}",
                                       "year": str(d.year)})
    draw = parse_payload(game, payload)
    if draw["date"] != draw_iso:
        raise ScrapeError(f"asked GLO for {draw_iso}, got {draw['date']}")
    return draw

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
    data_dir = _os.path.join(here, "..", "data", "th")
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
        first = d["prizes"][0]["numbers"][0]
        print(f"{d['game_name']}: {d['date']} (พ.ศ. {d['buddhist_year']}) "
              f"รางวัลที่ 1 {first}, next {d['next_draw_date']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
