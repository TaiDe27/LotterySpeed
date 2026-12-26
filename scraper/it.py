#!/usr/bin/env python3
"""Italy (Sisal / Lottomatica, ADM concession) results scraper (site CLI).

CLI: python3 it.py [--data-dir DIR] — writes data/it/<game>.json +
history. Lambda copy at lambda/it_scrape.py; keep in sync.

Official sources only:
- SuperEnalotto + Eurojackpot: sisal.it / superenalotto.it (Sisal)
- Lotto + 10eLotto (serale) + MillionDay: lotto-italia.it (Lottomatica)
  MillionDay official bulletin PDF:
  /md/estrazioni-e-vincite/stampaEstrazione.do?data=YYYYMMDD

⚠️ Egress tested 2026-12-26 from dev VM: sisal.it and
superenalotto.it returned HTTP 403 on every path tried;
lotto-italia.it returned HTTP 200 initially (homepage, game pages,
MillionDay PDF bulletin) but after a few requests served a Radware
(perfdrive) CAPTCHA block page. IT is therefore NOT in the {} auto
set; test {"country":"it"} from Lambda egress before scheduling.
Seed data was cross-checked across multiple reports of the official
results (incl. sisal.it / lotto-italia.it news pages via search
cache). fetch_text() raises ScrapeError on 403 / bot-wall pages so
nothing bogus is ever published; parse_payload() is the validated
core and accepts an injected payload (manual/browser-assisted runs).

Draw days/times Europe/Rome: SuperEnalotto, Lotto and 10eLotto
serale Tue/Thu/Fri/Sat 20:00 (holiday weeks shift, e.g. Christmas
2026: Thu 24 Dec early, next Mon 28 Dec); MillionDay daily 13:00
and 20:30; Eurojackpot Tue/Fri evening (Helsinki draw, ~20:00 CET).
10eLotto also runs every-5-minutes daytime draws — this site
publishes the serale draw linked to the Lotto only, labelled as such.
Concorso numbers reset every year, so regression checks compare
(date, draw_no), not draw_no alone. Pure stdlib.
"""
import html as _html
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

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "it-IT,it;q=0.9",
}

RUOTE = ["Bari", "Cagliari", "Firenze", "Genova", "Milano", "Napoli",
         "Palermo", "Roma", "Torino", "Venezia", "Nazionale"]

GAMES = {
    "superenalotto": {"name": "SuperEnalotto", "count": 6, "lo": 1, "hi": 90,
                      "draw_days": [1, 3, 4, 5],
                      "url": "https://www.sisal.it/superenalotto/estrazioni",
                      "source_url": "https://www.superenalotto.it/"},
    "lotto": {"name": "Lotto", "count": 5, "lo": 1, "hi": 90,
              "draw_days": [1, 3, 4, 5], "ruote": True,
              "url": "https://www.lotto-italia.it/lotto/estratti-ruote",
              "source_url": "https://www.lotto-italia.it/lotto/estratti-ruote"},
    "10elotto": {"name": "10eLotto", "count": 20, "lo": 1, "hi": 90,
                 "draw_days": [1, 3, 4, 5],
                 "url": "https://www.lotto-italia.it/10-e-lotto/estratti",
                 "source_url": "https://www.lotto-italia.it/10-e-lotto/estratti"},
    "millionday": {"name": "MillionDay", "count": 5, "lo": 1, "hi": 55,
                   "draw_days": [0, 1, 2, 3, 4, 5, 6],
                   "url": "https://www.lotto-italia.it/millionday/estratti",
                   "source_url": "https://www.lotto-italia.it/millionday/estratti"},
    "eurojackpot": {"name": "Eurojackpot", "count": 5, "lo": 1, "hi": 50,
                    "draw_days": [1, 4],
                    "url": "https://www.sisal.it/eurojackpot/estrazioni",
                    "source_url": "https://www.sisal.it/eurojackpot/estrazioni"},
}

MONTHS_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
             "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]

_BLOCK_MARKERS = ("perfdrive", "radware", "captcha", "block page",
                  "prove your humanity", "access denied")


def fetch_text(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            final = resp.geturl()
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"official source HTTP {e.code} for {url} "
                          "(bot wall on this egress; see module docstring)")
    except Exception as e:
        raise ScrapeError(f"official source fetch failed for {url}: {e}")
    low = body[:20000].lower()
    if "perfdrive" in final or any(m in low for m in _BLOCK_MARKERS):
        raise ScrapeError(f"bot-wall page instead of results for {url} "
                          "(Radware/perfdrive; refusing to publish)")
    return body


def _validate(game, nums, count, lo, hi, distinct=True):
    if len(nums) != count:
        raise ScrapeError(f"{game}: expected {count} numbers, got {nums}")
    if any(not isinstance(n, int) or n < lo or n > hi for n in nums):
        raise ScrapeError(f"{game}: number out of range {lo}-{hi}: {nums}")
    if distinct and len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def _ints(values, game, what):
    out = []
    for v in values or []:
        try:
            out.append(int(str(v).strip()))
        except ValueError:
            raise ScrapeError(f"{game}: non-numeric {what}: {v!r}")
    return out


def eur(value):
    """1234567.89 -> '1.234.567,89 €' (Italian format)."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    s = f"{float(value):,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def parse_payload(game, payload):
    """Validated draw dict from a structured payload (manual or parsed).

    payload keys: date (yyyy-mm-dd), draw_no, rounds/main+extra fields
    per game, optional prize_breakdown [{tier, winners|None,
    prize_per_winner}], next_draw_date, next_jackpot, jackpot,
    extra_text, acumulado.
    """
    if game not in GAMES:
        raise ScrapeError(f"unknown Italy game: {game!r}")
    spec = GAMES[game]
    if not isinstance(payload, dict) or not payload.get("date") \
            or payload.get("draw_no") is None:
        raise ScrapeError(f"{game}: payload missing date/draw_no")
    draw = {
        "date": payload["date"], "game": game, "game_name": spec["name"],
        "draw_no": int(payload["draw_no"]), "rounds": [],
        "prize_breakdown": [],
        "next_draw_date": payload.get("next_draw_date"),
        "next_jackpot": eur(payload.get("next_jackpot")),
        "next_draw_promo": None,
        "acumulado": bool(payload.get("acumulado")),
        "jackpot": eur(payload.get("jackpot")) or eur(payload.get("next_jackpot")),
        "source_url": spec["source_url"],
    }
    datetime.strptime(draw["date"], "%Y-%m-%d")  # raises on bad date

    if game == "superenalotto":
        main = sorted(_ints(payload.get("main"), game, "sestina"))
        _validate(game, main, 6, 1, 90)
        jolly = _ints([payload.get("jolly")], game, "jolly")
        superstar = _ints([payload.get("superstar")], game, "superstar")
        _validate(game, jolly, 1, 1, 90)
        _validate(game, superstar, 1, 1, 90)
        if jolly[0] in main:
            raise ScrapeError(f"{game}: Jolly {jolly[0]} inside sestina {main}")
        draw["rounds"] = [{"label": None, "main": main,
                           "extra": jolly + superstar,
                           "extra_labels": ["Jolly", "SuperStar"]}]
    elif game == "lotto":
        ruote = payload.get("ruote") or {}
        for ruota in RUOTE:
            nums = _ints(ruote.get(ruota), game, ruota)  # extraction order
            _validate(game, nums, 5, 1, 90)
            draw["rounds"].append({"label": ruota, "main": nums, "extra": []})
    elif game == "10elotto":
        main = sorted(_ints(payload.get("main"), game, "numeri"))
        _validate(game, main, 20, 1, 90)
        oro = _ints([payload.get("numero_oro")], game, "numero oro")
        doppio = _ints([payload.get("doppio_oro")], game, "doppio oro")
        if oro[0] not in main or doppio[0] not in main:
            raise ScrapeError(f"{game}: Oro/Doppio Oro must be in the 20: "
                              f"{oro} {doppio} vs {main}")
        draw["rounds"] = [{"label": "Estrazione serale", "main": main,
                           "extra": oro + doppio,
                           "extra_labels": ["Numero Oro", "Doppio Oro"]}]
        if payload.get("extra"):
            extra = sorted(_ints(payload["extra"], game, "extra"))
            _validate(game, extra, 15, 1, 90)
            if set(extra) & set(main):
                raise ScrapeError(f"{game}: Extra overlaps main 20")
            draw["rounds"].append({"label": "Numeri Extra", "main": extra,
                                   "extra": []})
    elif game == "millionday":
        main = sorted(_ints(payload.get("main"), game, "numeri"))
        _validate(game, main, 5, 1, 55)
        draw["rounds"] = [{"label": None, "main": main, "extra": []}]
        if payload.get("extra"):
            extra = sorted(_ints(payload["extra"], game, "extra"))
            _validate(game, extra, 5, 1, 55)
            if set(extra) & set(main):
                raise ScrapeError(f"{game}: Extra overlaps main 5")
            draw["rounds"].append({"label": "Extra", "main": extra,
                                   "extra": []})
    elif game == "eurojackpot":
        main = sorted(_ints(payload.get("main"), game, "numeri"))
        _validate(game, main, 5, 1, 50)
        euro = sorted(_ints(payload.get("euronumeri"), game, "euronumeri"))
        _validate(game, euro, 2, 1, 12)
        draw["rounds"] = [{"label": None, "main": main, "extra": euro,
                           "extra_labels": ["EuroNumeri", "EuroNumeri"]}]

    if payload.get("extra_text"):
        draw["extra_text"] = str(payload["extra_text"])
    for row in payload.get("prize_breakdown") or []:
        winners = row.get("winners")
        draw["prize_breakdown"].append({
            "tier": str(row["tier"]),
            "winners": None if winners is None else int(winners),
            "prize_per_winner": eur(row.get("prize_per_winner")) or "0,00 €",
        })
    return draw


def _strip_tags(page):
    text = re.sub(r"<script.*?</script>", " ", page, flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", _html.unescape(text))


def _it_date(text):
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MONTHS_IT) + r")\s+(\d{4})",
                  text.lower())
    if not m:
        return None
    return (f"{int(m.group(3)):04d}-{MONTHS_IT.index(m.group(2)) + 1:02d}-"
            f"{int(m.group(1)):02d}")


def _num_list(s):
    return [int(x) for x in re.findall(r"\d{1,2}", s)]


def parse_html(game, page):
    """Best-effort parse of an official results/news page -> payload.

    Raises ScrapeError when the expected pattern is absent (layout
    change / bot wall) — never guesses.
    """
    text = _strip_tags(page)
    date = _it_date(text)
    m_no = re.search(r"concorso (?:numero |n\.?\s*)(\d+)", text, re.I)
    if not date or not m_no:
        raise ScrapeError(f"{game}: no concorso/date found on official page")
    payload = {"date": date, "draw_no": int(m_no.group(1))}
    if game == "superenalotto":
        m = re.search(r"([\d,\s]+)\.\s*Numero Jolly\s*(\d+),?\s*"
                      r"Numero SuperStar\s*(\d+)", text)
        if not m:
            raise ScrapeError(f"{game}: sestina pattern not found")
        payload.update(main=_num_list(m.group(1))[-6:],
                       jolly=int(m.group(2)), superstar=int(m.group(3)))
    elif game == "eurojackpot":
        m = re.search(r"([\d,\s]+)\+?\s*EuroNumeri\s*(\d+)[,\s]+(\d+)", text)
        if not m:
            raise ScrapeError(f"{game}: cinquina pattern not found")
        payload.update(main=_num_list(m.group(1))[-5:],
                       euronumeri=[int(m.group(2)), int(m.group(3))])
    elif game == "lotto":
        ruote = {}
        for ruota in RUOTE:
            m = re.search(rf"\b{ruota}\b\s*\|?\s*"
                          r"(\d{1,2})[|\s]+(\d{1,2})[|\s]+(\d{1,2})[|\s]+"
                          r"(\d{1,2})[|\s]+(\d{1,2})", text)
            if not m:
                raise ScrapeError(f"{game}: ruota {ruota} not found")
            ruote[ruota] = [int(g) for g in m.groups()]
        payload["ruote"] = ruote
    elif game == "10elotto":
        m = re.search(r"Numeri 10eLotto:?\s*([\d\s\-–]+)", text)
        oro = re.search(r"Numero Oro:?\s*(\d+)", text)
        doppio = re.search(r"Doppio Oro:?\s*(?:\d+\s*[-–]\s*)?(\d+)", text)
        if not m or not oro or not doppio:
            raise ScrapeError(f"{game}: 10eLotto pattern not found")
        payload.update(main=_num_list(m.group(1))[:20],
                       numero_oro=int(oro.group(1)),
                       doppio_oro=int(doppio.group(1)))
    elif game == "millionday":
        raise ScrapeError("millionday: official page is JS/PDF driven; "
                          "use injected payload (see docstring)")
    return payload


def _signature(draw):
    return json.dumps({"rounds": draw.get("rounds"),
                       "extra_text": draw.get("extra_text")}, sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None,
                payload=None, page=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Italy game: {game!r}")
    if payload is None:
        if page is None:
            page = fetch_text(GAMES[game]["url"])
        payload = parse_html(game, page)
    draw = parse_payload(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = True
    if stored_latest is not None:
        new_key = (draw["date"], draw["draw_no"])
        old_key = (stored_latest["date"], stored_latest["draw_no"])
        if new_key < old_key:
            raise ScrapeError(
                f"{game}: official draw {new_key} older than stored "
                f"{old_key} — refusing to regress")
        if new_key == old_key:
            is_new = False
            if _signature(draw) != _signature(stored_latest):
                raise ScrapeError(
                    f"{game}: numbers for concorso {draw['draw_no']} "
                    f"({draw['date']}) changed vs stored copy — refusing")
        elif draw["date"][:4] == stored_latest["date"][:4]:
            gap = draw["draw_no"] - stored_latest["draw_no"]
            if gap > 1:
                warnings.append(
                    f"{game}: concorso gap {stored_latest['draw_no']} -> "
                    f"{draw['draw_no']} (history may miss draws)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot", "extra_text")
                 if k in draw}
        history = [entry] + [h for h in history
                             if not (h["date"] == draw["date"]
                                     and h["draw_no"] == draw["draw_no"])]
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
    data_dir = _os.path.join(here, "..", "data", "it")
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
        print(f"{d['game_name']}: concorso {d['draw_no']} {d['date']} {d['rounds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
