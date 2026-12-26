#!/usr/bin/env python3
"""Germany (Deutscher Lotto- und Totoblock / lotto.de) results scraper
for lotteryspeed.com (site CLI).

CLI: python3 de.py [--data-dir DIR] — writes data/de/<game>.json +
history. Lambda copy at lambda/de_scrape.py; keep in sync.

Official source only: https://www.lotto.de/api/stats/<endpoint>
(the JSON service behind lotto.de's Gewinnzahlen pages; verified
2026-12-26 from the dev VM, HTTP 200, no bot wall):
  entities.lotto/last                    LOTTO 6aus49 + Spiel 77 + SUPER 6
  entities.eurojackpot/last              Eurojackpot
  entities.gluecksspiraleziehung/last    GlücksSpirale
  entities.keno/last/1                   KENO (+ plus5), returns a list
Draw-by-date (history backfill): entities.lotto/draws/<ms>,
entities.eurojackpot/draw/<ms>, entities.gluecksspiraleziehung/draw/<ms>,
entities.keno/draw/<ms>, where <ms> is Berlin-midnight epoch millis of
the draw date. Date lists: entities.<game>/history/<now-ms>.
Schema verified 2026-12-26: drawDate (Berlin-midnight ms),
drawNumbersCollection[{drawNumber,drawNumberType}], superNumber,
oddsCollection[{winningClass,numberOfWinners,odds,
winningClassDescription.winningClassName}], jackpotNew (next jackpot,
whole Mio. EUR), game77/super6{numbers,oddsCollection};
GlücksSpirale gluecksspiraleClassCollection[{winningClass,
winningNumber1,winningNumber2,numberOfWinners (statistical, fractional),
odds,oddsDescription}]; KENO drawNumbers "n, n, ..." + plus5 digits,
oddsCollection null (fixed prize table by KENO type, not published
per draw — no prize table rendered for KENO).

Germany has no draw/concurso number: draw_no = YYYYMMDD int of the
draw date (monotonic; drives new-draw + conflict detection like br).
DE is NOT in the {} auto set until the coordinator integrates it and
a Sydney-egress test invoke passes (see DEPLOY.md Germany section
proposed in the build report).

Draw days/times Europe/Berlin: LOTTO 6aus49 + Spiel 77 + SUPER 6
Wed 18:25 / Sat 19:25; Eurojackpot Tue + Fri 20:00 (Helsinki draw);
GlücksSpirale Sat (announced 19:57); KENO daily 19:10.
Pure stdlib; scrape_game() storage-pure like uk/es/mx/br.
"""
import json
import urllib.error
import urllib.request
from datetime import date, datetime, time, timezone

try:
    from zoneinfo import ZoneInfo
    _BERLIN = ZoneInfo("Europe/Berlin")
except Exception:  # pragma: no cover
    _BERLIN = timezone.utc

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

API = "https://www.lotto.de/api/stats"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "de-DE,de;q=0.9",
    "Referer": "https://www.lotto.de/",
}

# count/range validation per game; extra = Superzahl / Eurozahlen.
# max_gap_days: warn (history may miss draws) beyond this date gap.
GAMES = {
    "lotto-6aus49": {"name": "LOTTO 6aus49", "endpoint": "entities.lotto/last",
                     "draw_endpoint": "entities.lotto/draws",
                     "count": 6, "lo": 1, "hi": 49,
                     "extra_count": 1, "extra_lo": 0, "extra_hi": 9,
                     "draw_days": [2, 5], "max_gap_days": 4,
                     "source_url": "https://www.lotto.de/lotto-6aus49/lottozahlen"},
    "eurojackpot": {"name": "Eurojackpot", "endpoint": "entities.eurojackpot/last",
                    "draw_endpoint": "entities.eurojackpot/draw",
                    "count": 5, "lo": 1, "hi": 50,
                    "extra_count": 2, "extra_lo": 1, "extra_hi": 12,
                    "draw_days": [1, 4], "max_gap_days": 4,
                    "source_url": "https://www.lotto.de/eurojackpot/zahlen"},
    "gluecksspirale": {"name": "GlücksSpirale",
                       "endpoint": "entities.gluecksspiraleziehung/last",
                       "draw_endpoint": "entities.gluecksspiraleziehung/draw",
                       "count": 0, "lo": 0, "hi": 0, "gluecksspirale": True,
                       "draw_days": [5], "max_gap_days": 8,
                       "source_url": "https://www.lotto.de/gluecksspirale/gewinnzahlen"},
    "keno": {"name": "KENO", "endpoint": "entities.keno/last/1",
             "draw_endpoint": "entities.keno/draw",
             "count": 20, "lo": 1, "hi": 70, "keno": True,
             "draw_days": [0, 1, 2, 3, 4, 5, 6], "max_gap_days": 2,
             "source_url": "https://www.lotto.de/keno/zahlen"},
    "spiel-77": {"name": "Spiel 77", "endpoint": "entities.lotto/last",
                 "draw_endpoint": "entities.lotto/draws",
                 "count": 0, "lo": 0, "hi": 9, "digits": 7, "sub": "game77",
                 "draw_days": [2, 5], "max_gap_days": 4,
                 "source_url": "https://www.lotto.de/lotto-6aus49/spiel77-super6/zahlen"},
    "super-6": {"name": "SUPER 6", "endpoint": "entities.lotto/last",
                "draw_endpoint": "entities.lotto/draws",
                "count": 0, "lo": 0, "hi": 9, "digits": 6, "sub": "super6",
                "draw_days": [2, 5], "max_gap_days": 4,
                "source_url": "https://www.lotto.de/lotto-6aus49/spiel77-super6/zahlen"},
}

MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
             "August", "September", "Oktober", "November", "Dezember"]


def fetch_json(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"lotto.de API HTTP {e.code} for {url}")
    except Exception as e:
        raise ScrapeError(f"lotto.de API fetch failed for {url}: {e}")
    try:
        return json.loads(body)
    except ValueError:
        raise ScrapeError(f"lotto.de API returned non-JSON for {url}: {body[:120]!r}")


def _draw_date(payload, game):
    """drawDate is Berlin-midnight epoch ms -> ISO date in Berlin."""
    ms = payload.get("drawDate") if isinstance(payload, dict) else None
    if not ms:
        raise ScrapeError(f"{game}: payload missing drawDate")
    return datetime.fromtimestamp(ms / 1000, _BERLIN).date().isoformat()


def _validate(game, nums, count, lo, hi, distinct=True):
    if len(nums) != count:
        raise ScrapeError(f"{game}: expected {count} numbers, got {nums}")
    if any(not isinstance(n, int) or n < lo or n > hi for n in nums):
        raise ScrapeError(f"{game}: number out of range {lo}-{hi}: {nums}")
    if distinct and len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def _eur(value):
    """1234567.89 -> '1.234.567,89 €' (German format)."""
    if value is None:
        return None
    s = f"{float(value):,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def _mio(value):
    """jackpotNew is whole Mio. EUR (official estimate) -> 'ca. 8 Mio. €'."""
    if not value:
        return None
    return f"ca. {int(value)} Mio. €"


def _prize_rows(rows):
    """oddsCollection -> prize_breakdown sorted by winning class.
    odds = prize per winner; 0 with no winners = class unbesetzt."""
    out = []
    for row in sorted(rows or [], key=lambda r: r.get("winningClass") or 0):
        desc = (row.get("winningClassDescription") or {}).get("winningClassName")
        winners = row.get("numberOfWinners") or 0
        prize = row.get("oddsDescription") or (
            _eur(row.get("odds")) if row.get("odds") else "—")
        out.append({
            "tier": f'Klasse {row.get("winningClass")}: {desc}' if desc
                    else f'Klasse {row.get("winningClass")}',
            "winners": int(round(float(winners))),
            "prize_per_winner": prize,
        })
    return out


def parse_payload(game, payload):
    """lotto.de API JSON -> draw dict (br-compatible rounds shape)."""
    spec = GAMES[game]
    if isinstance(payload, list):  # KENO /last/1 and lotto draw-by-date
        if not payload:
            raise ScrapeError(f"{game}: empty list payload")
        payload = payload[0]
    if not isinstance(payload, dict):
        raise ScrapeError(f"{game}: payload is not an object")
    iso = _draw_date(payload, game)
    draw = {
        "date": iso,
        "game": game,
        "game_name": spec["name"],
        "draw_no": int(iso.replace("-", "")),
        "rounds": [],
        "prize_breakdown": [],
        "next_draw_date": None,
        "next_jackpot": None,
        "next_draw_promo": None,
        "source_url": spec["source_url"],
    }

    if spec.get("sub"):  # Spiel 77 / SUPER 6 ride in the lotto payload
        sub = payload.get(spec["sub"]) or {}
        digits = str(sub.get("numbers") or "").strip()
        if len(digits) != spec["digits"] or not digits.isdigit():
            raise ScrapeError(f"{game}: bad Gewinnzahl {digits!r}")
        draw["rounds"] = [{"label": None, "main": [], "extra": [],
                           "digits": digits}]
        draw["prize_breakdown"] = _prize_rows(sub.get("oddsCollection"))
        draw["next_jackpot"] = _eur(sub.get("jackpotNewDecimal")) \
            or _mio(sub.get("jackpotNew"))
    elif spec.get("gluecksspirale"):
        classes = sorted(payload.get("gluecksspiraleClassCollection") or [],
                         key=lambda r: r.get("winningClass") or 0)
        if len(classes) != 7:
            raise ScrapeError(f"{game}: expected 7 Gewinnklassen, "
                              f"got {len(classes)}")
        for row in classes:
            cls = row.get("winningClass")
            for suffix, key in (("", "winningNumber1"),
                                (" · 2. Gewinnzahl", "winningNumber2")):
                num = row.get(key)
                if num is None:
                    continue
                num = str(num).strip()
                if len(num) != cls or not num.isdigit():
                    raise ScrapeError(
                        f"{game}: Klasse {cls} Gewinnzahl {num!r} "
                        f"is not {cls} digits")
                draw["rounds"].append({
                    "label": f"Klasse {cls}{suffix}", "main": [],
                    "extra": [], "digits": num})
        draw["prize_breakdown"] = _prize_rows(classes)
    elif spec.get("keno"):
        raw = str(payload.get("drawNumbers") or "")
        try:
            nums = sorted(int(p) for p in raw.replace(";", ",").split(",")
                          if p.strip())
        except ValueError:
            raise ScrapeError(f"{game}: non-numeric drawNumbers {raw!r}")
        _validate(game, nums, spec["count"], spec["lo"], spec["hi"])
        draw["rounds"] = [{"label": None, "main": nums, "extra": []}]
        plus5 = str(payload.get("plus5") or "").strip()
        if plus5:
            if len(plus5) != 5 or not plus5.isdigit():
                raise ScrapeError(f"{game}: bad plus5 {plus5!r}")
            draw["extra_text"] = plus5
    else:  # LOTTO 6aus49 / Eurojackpot
        coll = payload.get("drawNumbersCollection") or []
        if game == "eurojackpot":
            main = sorted(r["drawNumber"] for r in coll
                          if r.get("drawNumberType") == 0)
            extra = sorted(r["drawNumber"] for r in coll
                           if r.get("drawNumberType") == 1)
        else:
            main = sorted(r["drawNumber"] for r in coll)
            extra = [payload["superNumber"]] \
                if payload.get("superNumber") is not None else []
        _validate(game, main, spec["count"], spec["lo"], spec["hi"])
        _validate(game, extra, spec["extra_count"],
                  spec["extra_lo"], spec["extra_hi"])
        draw["rounds"] = [{"label": None, "main": main, "extra": extra}]
        draw["prize_breakdown"] = _prize_rows(payload.get("oddsCollection"))
        draw["next_jackpot"] = _mio(payload.get("jackpotNew"))

    draw["jackpot"] = draw["next_jackpot"]
    return draw


def _signature(draw):
    return json.dumps(
        {"rounds": draw.get("rounds"), "extra_text": draw.get("extra_text")},
        sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Germany game: {game!r}")
    if payload is None:
        payload = fetch_json(f"{API}/{GAMES[game]['endpoint']}")
    draw = parse_payload(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official draw {draw['date']} older than stored "
                f"{stored_latest['date']} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for draw {draw['date']} changed vs "
                "stored copy — refusing to publish")
        gap = (date.fromisoformat(draw["date"])
               - date.fromisoformat(stored_latest["date"])).days
        if is_new and gap > GAMES[game]["max_gap_days"]:
            warnings.append(
                f"{game}: date gap {stored_latest['date']} -> {draw['date']} "
                f"({gap} days; history may miss draws — backfill via "
                f"{GAMES[game]['draw_endpoint']}/<berlin-midnight-ms>)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot", "extra_text")
                 if k in draw}
        history = [entry] + [h for h in history
                             if h["draw_no"] != draw["draw_no"]]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def fetch_draw(game, iso_date):
    """One historical draw by date (backfill). Returns draw dict."""
    d = date.fromisoformat(iso_date)
    ms = int(datetime.combine(d, time.min, _BERLIN).timestamp() * 1000)
    payload = fetch_json(f"{API}/{GAMES[game]['draw_endpoint']}/{ms}")
    draw = parse_payload(game, payload)
    if draw["date"] != iso_date:
        raise ScrapeError(f"{game}: asked {iso_date}, official returned "
                          f"{draw['date']}")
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
    data_dir = _os.path.join(here, "..", "data", "de")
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
        print(f"{d['game_name']}: {d['date']} {d['rounds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
