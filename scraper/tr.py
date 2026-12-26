#!/usr/bin/env python3
"""Turkey (Milli Piyango / Sisal Şans) results scraper for lotteryspeed.com (site CLI).

CLI: python3 tr.py [--data-dir DIR] — validates official fetch path;
Lambda copy at lambda/tr_scrape.py; keep in sync.

Official source only: https://www.millipiyangoonline.com/<game>/cekilis-sonuclari
(Milli Piyango Online, operated by Sisal Şans). Milli Piyango ticket
draws (monthly / yılbaşı) are NOT included: no verified latest winning
ticket could be cross-checked at seed time (2026-12-26); the yılbaşı
draw was upcoming 2026-12-31 (büyük ikramiye 1.000.000.000 TL).

⚠️ Egress: millipiyangoonline.com returned HTTP 403 (AkamaiGHost) for
the homepage and every /cekilis-sonuclari page from the dev VM on
2026-12-26, like Spain's SELAE Akamai wall. www.millipiyango.gov.tr
homepage was reachable (200) but carries no machine-readable results.
Lambda (Sydney) egress unproven — TR is NOT in the auto set; test
{"country":"tr"} after deploy and only then consider schedules.
Because the official payload could not be read, parse_payload() takes
a normalized dict (date, draw_no, main, extra, prize_breakdown,
jackpot, devretti, next_draw_date) and validates it strictly; the
fetch layer raises ScrapeError on the Akamai 403 so nothing partial
is ever published. Seed data was cross-checked across multiple
reports of the official Milli Piyango results (2026-12-26).

Draw days/times Europe/Istanbul (Dec 2026 calendar):
Çılgın Sayısal Loto Mon/Wed/Sat 21:30 (6/90 + Joker + SüperStar),
Süper Loto Tue/Thu/Sun 21:30 (6/60),
Şans Topu Wed/Sun 20:00 (5/34 + 1/14),
On Numara Mon/Fri 20:00 (22 drawn from 1-80, pick 10).
draw_no is the within-year çekiliş number as published officially
(e.g. 2026 Sayısal #153); it resets each January, so the regression
guard compares (year, draw_no) via the draw date.
Pure stdlib; scrape_game() storage-pure like uk/es/mx/br.
"""
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

BASE = "https://www.millipiyangoonline.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/json",
    "Accept-Language": "tr-TR,tr;q=0.9",
    "Referer": BASE + "/",
}

# count/range validation per game; extra = Joker+SüperStar / Şans Topu (+)
GAMES = {
    "cilgin-sayisal-loto": {
        "name": "Çılgın Sayısal Loto", "path": "sayisal-loto",
        "count": 6, "lo": 1, "hi": 90, "draw_days": [0, 2, 5],
        "time": "21.30", "extra_count": 2, "extra_lo": 1, "extra_hi": 90,
        "extra_labels": ["Joker", "SüperStar"]},
    "super-loto": {
        "name": "Süper Loto", "path": "super-loto",
        "count": 6, "lo": 1, "hi": 60, "draw_days": [1, 3, 6],
        "time": "21.30"},
    "sans-topu": {
        "name": "Şans Topu", "path": "sans-topu",
        "count": 5, "lo": 1, "hi": 34, "draw_days": [2, 6],
        "time": "20.00", "extra_count": 1, "extra_lo": 1, "extra_hi": 14,
        "extra_labels": ["Şans Topu (+)"]},
    "on-numara": {
        "name": "On Numara", "path": "on-numara",
        "count": 22, "lo": 1, "hi": 80, "draw_days": [0, 4],
        "time": "20.00"},
}

MONTHS_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
             "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def fetch_official(game, timeout=30):
    """Fetch the official results page. Raises ScrapeError on the
    Akamai bot wall (403 from dev VM 2026-12-26) — never falls back
    to a non-official source."""
    url = f"{BASE}/{GAMES[game]['path']}/cekilis-sonuclari"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(
            f"Milli Piyango Online HTTP {e.code} for {url} "
            "(Akamai blocks some egress; TR stays manual until a "
            "fetch path is proven)")
    except Exception as e:
        raise ScrapeError(f"Milli Piyango Online fetch failed for {url}: {e}")


def _ints(values, game, what):
    out = []
    for v in values or []:
        try:
            out.append(int(str(v).strip()))
        except ValueError:
            raise ScrapeError(f"{game}: non-numeric {what}: {v!r}")
    return out


def _validate(game, nums, count, lo, hi, distinct=True):
    if len(nums) != count:
        raise ScrapeError(f"{game}: expected {count} numbers, got {nums}")
    if any(n < lo or n > hi for n in nums):
        raise ScrapeError(f"{game}: number out of range {lo}-{hi}: {nums}")
    if distinct and len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def tl(value):
    """1234567.89 -> '1.234.567,89 TL' (tr-TR). None-safe; strings pass."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    s = f"{float(value):,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


def parse_payload(game, payload):
    """Normalized official draw dict -> validated draw dict.

    payload: {date 'yyyy-mm-dd', draw_no int, main [ints],
    extra [ints] (Joker, SüperStar / Şans Topu), jackpot number|str,
    devretti bool, next_draw_date, next_jackpot,
    prize_breakdown [{tier, winners, prize_per_winner}]}.
    Schema is ours until the Akamai wall lets us read the official
    payload directly; validation is strict either way."""
    spec = GAMES[game]
    if not isinstance(payload, dict) or payload.get("draw_no") is None \
            or not payload.get("date"):
        raise ScrapeError(f"{game}: payload missing date/draw_no")
    main = sorted(_ints(payload.get("main"), game, "main"))
    _validate(game, main, spec["count"], spec["lo"], spec["hi"])
    extra = _ints(payload.get("extra"), game, "extra")
    if spec.get("extra_count"):
        _validate(game, extra, spec["extra_count"],
                  spec["extra_lo"], spec["extra_hi"], distinct=False)
    elif extra:
        raise ScrapeError(f"{game}: unexpected extra numbers {extra}")
    rnd = {"label": None, "main": main, "extra": extra}
    if extra:
        rnd["extra_labels"] = spec["extra_labels"]
    draw = {
        "date": payload["date"],
        "game": game,
        "game_name": spec["name"],
        "draw_no": int(payload["draw_no"]),
        "rounds": [rnd],
        "prize_breakdown": [],
        "jackpot": tl(payload.get("jackpot")),
        "devretti": (None if payload.get("devretti") is None
                     else bool(payload.get("devretti"))),
        "next_draw_date": payload.get("next_draw_date"),
        "next_jackpot": tl(payload.get("next_jackpot")),
        "next_draw_promo": None,
        "source_url": f"{BASE}/{spec['path']}/cekilis-sonuclari",
    }
    for row in payload.get("prize_breakdown") or []:
        draw["prize_breakdown"].append({
            "tier": str(row.get("tier") or "").strip(),
            "winners": int(row.get("winners") or 0),
            "prize_per_winner": tl(row.get("prize_per_winner")) or "0,00 TL",
        })
    return draw


def _signature(draw):
    return json.dumps({"rounds": draw.get("rounds")}, sort_keys=True)


def _key(draw):
    """(year, draw_no): çekiliş numbers reset every January."""
    return (int(draw["date"][:4]), draw["draw_no"])


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Validate one game. Returns {latest, history, is_new, warnings}.
    Raises ScrapeError on any problem (nothing published). Without a
    payload it tries the official page, which currently 403s."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Turkey game: {game!r}")
    if payload is None:
        fetch_official(game)  # raises on Akamai wall; parser TBD once readable
        raise ScrapeError(
            f"{game}: official page fetched but parser not yet mapped "
            "to the live payload — refusing to guess")
    draw = parse_payload(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or _key(draw) > _key(stored_latest)
    if stored_latest is not None:
        if _key(draw) < _key(stored_latest):
            raise ScrapeError(
                f"{game}: official çekiliş {_key(draw)} older than "
                f"stored {_key(stored_latest)} — refusing to regress")
        if _key(draw) == _key(stored_latest) and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for çekiliş {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        if draw["date"][:4] == stored_latest["date"][:4]:
            gap = draw["draw_no"] - stored_latest["draw_no"]
            if gap > 1:
                warnings.append(
                    f"{game}: çekiliş gap {stored_latest['draw_no']} -> "
                    f"{draw['draw_no']} (history may miss draws)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot", "devretti")
                 if k in draw}
        history = [entry] + [h for h in history
                             if not (h["draw_no"] == draw["draw_no"]
                                     and h["date"][:4] == draw["date"][:4])]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def run(data_dir):
    """Attempt official fetch for all games; write JSON only on success.
    Currently raises ScrapeError (Akamai 403) before writing anything."""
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
    data_dir = _os.path.join(here, "..", "data", "tr")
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
        print(f"{d['game_name']}: çekiliş {d['draw_no']} {d['date']} {d['rounds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
