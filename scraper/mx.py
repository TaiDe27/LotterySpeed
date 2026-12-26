#!/usr/bin/env python3
"""Mexico (Lotería Nacional) results scraper for lotteryspeed.com (site CLI).

CLI: python3 mx.py [--data-dir DIR] — writes data/mx/<game>.json +
history. The Lambda copy at lambda/mx_scrape.py is the same parser
used in production; keep the two in sync.

Source (official only): https://www.loterianacional.gob.mx/Home/Resultados
Server-rendered page with one panel per game (pnlResul<...>), verified
fetchable with a plain HTTP client from the dev VM on 2026-12-26
(HTTP 200, no bot wall — unlike Spain/Akamai). The panel shows only
the latest draw per game (Tris: all 5 daily slots; Chispazo: both
daily draws; Melate: Melate+Revancha+Revanchita together), so
history accumulates from our own appends; missed days leave a gap
warning, never fabricated backfill.

Games/formats/draw times (America/Mexico_City, from official game
pages, verified 2026-12-26):
  melate          6/56 + adicional (+Revancha, Revanchita 6/56)
                  Wed/Fri/Sun 21:00
  melate-retro    6/39 + adicional, Tue/Sat 21:00
  chispazo        5/28, daily 15:00 (de las Tres) + 21:00 (Clásico)
  tris            5 digits 0-9, daily 13/15/17/19/21:00
  sorteo-mayor    billete 00001-60000, Tue (20:00 per secondary
                  sources; official page states day only)
  sorteo-superior billete 00001-60000, Fri (20:00, same caveat)
  sorteo-zodiaco  billete 0000-9999 + signo, Sun (20:00, same caveat)
  sorteo-especial billete 00001-60000, monthly (20:00, same caveat)
Excluded: Sorteo Magno / Gordo (occasional/annual), Zodiaco Especial,
Gana Gato, Progol/Protouch (sports) — not in TD's Mexico list.

Pure stdlib. scrape_game() is storage-pure like uk/es scrapers.
Validation: count/range/distinctness, adicional not among main,
sorteo continuity (gap = warning), same-sorteo number conflict vs
stored copy = hard failure, nothing published.
"""
import html as _html
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "https://www.loterianacional.gob.mx"
RESULTS_URL = BASE + "/Home/Resultados"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "es-MX,es;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
}

GAMES = {
    "melate": {"name": "Melate", "panel": "pnlResulMelates",
               "draw_days": [2, 4, 6]},
    "melate-retro": {"name": "Melate Retro", "panel": "pnlResulMelateRetro",
                     "draw_days": [1, 5]},
    "chispazo": {"name": "Chispazo", "panel": "pnlResulChispazo",
                 "draw_days": [0, 1, 2, 3, 4, 5, 6]},
    "tris": {"name": "Tris", "panel": "pnlResulTris",
             "draw_days": [0, 1, 2, 3, 4, 5, 6]},
    "sorteo-mayor": {"name": "Sorteo Mayor", "panel": "pnlResulMayor",
                     "draw_days": [1]},
    "sorteo-superior": {"name": "Sorteo Superior", "panel": "pnlResulSuperior",
                        "draw_days": [4]},
    "sorteo-zodiaco": {"name": "Sorteo Zodiaco", "panel": "pnlResulZodiaco",
                       "draw_days": [6]},
    "sorteo-especial": {"name": "Sorteo Especial", "panel": "pnlResulEspecial",
                        "draw_days": []},  # monthly, date varies
}

TRIS_SLOTS = [("Medio día", "13:00"), ("De las 3", "15:00"),
              ("Extra", "17:00"), ("De las 7", "19:00"),
              ("Clásico", "21:00")]
CHISPAZO_SLOTS = [("De las Tres", "15:00"), ("Clásico", "21:00")]


class ScrapeError(Exception):
    pass


_cache = {"at": 0.0, "html": None}


def fetch_results_html():
    """Official results page, cached 60s so one Lambda invocation
    checking 8 games fetches once."""
    if _cache["html"] and time.time() - _cache["at"] < 60:
        return _cache["html"]
    req = urllib.request.Request(RESULTS_URL, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"official source HTTP {e.code} for {RESULTS_URL}") from e
    except urllib.error.URLError as e:
        raise ScrapeError(f"official source unreachable: {e}") from e
    if "pnlResulMelates" not in body:
        raise ScrapeError("official results page missing game panels "
                          f"({len(body)} bytes) — layout changed?")
    _cache.update(at=time.time(), html=body)
    return body


def _panel_text(page, panel):
    """Visible text of one game panel (up to the next panel)."""
    starts = [(m.group(1), m.start())
              for m in re.finditer(r'id="(pnlResul[^"]+)"', page)]
    for i, (name, start) in enumerate(starts):
        if name == panel:
            end = starts[i + 1][1] if i + 1 < len(starts) else len(page)
            seg = page[start:end]
            seg = re.sub(r"<script.*?</script>", " ", seg, flags=re.S)
            seg = re.sub(r"<style.*?</style>", " ", seg, flags=re.S)
            seg = re.sub(r"<[^>]+>", " ", seg)
            return re.sub(r"\s+", " ", _html.unescape(seg)).strip()
    raise ScrapeError(f"panel {panel} not found on official results page")


def _date(text, game):
    m = re.search(r"Fecha (\d{2})/(\d{2})/(\d{4})", text)
    if not m:
        raise ScrapeError(f"{game}: no Fecha in official panel: {text[:160]!r}")
    d, mo, y = (int(x) for x in m.groups())
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _check_main(game, main, count, lo, hi):
    if len(main) != count or len(set(main)) != count \
            or any(not lo <= n <= hi for n in main):
        raise ScrapeError(f"{game}: invalid main numbers {main} "
                          f"(want {count} distinct in {lo}-{hi})")


def _bolsa(value):
    return f"${value} millones" if value else None


def parse_panel(game, text):
    """Panel text -> draw dict (without scraped_at). Raises ScrapeError."""
    date = _date(text, game)
    base = {"date": date, "game": game, "game_name": GAMES[game]["name"],
            "prize_breakdown": [], "next_draw_date": None,
            "next_jackpot": None, "next_draw_promo": None,
            "source_url": RESULTS_URL}
    if game == "melate":
        pat = (r"Número ganador {name} ((?:\d{{2}} ){{5}}\d{{2}})"
               r"(?:-(\d{{2}}))? Bolsa acumulada ([\d.]+)")
        rounds = []
        for name in ("Melate", "Revancha", "Revanchita"):
            m = re.search(pat.format(name=name), text)
            if not m:
                raise ScrapeError(f"melate: {name} not found in panel: {text[:200]!r}")
            main = [int(x) for x in m.group(1).split()]
            _check_main("melate", main, 6, 1, 56)
            extra = [int(m.group(2))] if m.group(2) else []
            if extra and (extra[0] in main or not 1 <= extra[0] <= 56):
                raise ScrapeError(f"melate: adicional {extra} conflicts {main}")
            rounds.append({"label": name, "main": main, "extra": extra,
                           "bolsa_millones": float(m.group(3))})
        m = re.search(r"Bolsa acumulada ([\d.]+) Millones Sorteo (\d+)", text)
        if not m:
            raise ScrapeError(f"melate: sorteo not found: {text[:200]!r}")
        return {**base, "draw_no": int(m.group(2)), "rounds": rounds,
                "extra_label": "Adicional",
                "jackpot": _bolsa(m.group(1))}
    if game == "melate-retro":
        m = re.search(r"Número ganador ((?:\d{2} ){5}\d{2})-(\d{2}) "
                      r"Bolsa acumulada ([\d.]+) Millones Sorteo (\d+)", text)
        if not m:
            raise ScrapeError(f"melate-retro: pattern not found: {text[:200]!r}")
        main = [int(x) for x in m.group(1).split()]
        _check_main(game, main, 6, 1, 39)
        extra = [int(m.group(2))]
        if extra[0] in main or not 1 <= extra[0] <= 39:
            raise ScrapeError(f"melate-retro: adicional {extra} conflicts {main}")
        return {**base, "draw_no": int(m.group(4)),
                "rounds": [{"main": main, "extra": extra}],
                "extra_label": "Adicional", "jackpot": _bolsa(m.group(3))}
    if game == "chispazo":
        found = re.findall(r"Número ganador ((?:\d{2} ){4}\d{2}) Sorteo (\d+)", text)
        if len(found) != 2:
            raise ScrapeError(f"chispazo: want 2 draws, found {len(found)}: {text[:200]!r}")
        rounds = []
        for (nums, sorteo), (label, t) in zip(found, CHISPAZO_SLOTS):
            main = [int(x) for x in nums.split()]
            _check_main(game, main, 5, 1, 28)
            rounds.append({"label": label, "time": t, "draw_no": int(sorteo),
                           "main": main, "extra": []})
        if rounds[1]["draw_no"] != rounds[0]["draw_no"] + 1:
            raise ScrapeError(f"chispazo: sorteo numbers not consecutive: {rounds}")
        return {**base, "draw_no": rounds[-1]["draw_no"], "rounds": rounds,
                "extra_label": None, "jackpot": None}
    if game == "tris":
        rounds = []
        for label, t in TRIS_SLOTS:
            m = re.search(re.escape(label) +
                          r" Número ganador (\d{5}) Sorteo (\d+)", text)
            if not m:
                raise ScrapeError(f"tris: slot {label} not found: {text[:240]!r}")
            rounds.append({"label": label, "time": t,
                           "draw_no": int(m.group(2)),
                           "main": [int(c) for c in m.group(1)],
                           "extra": [], "digits": m.group(1)})
        nos = [r["draw_no"] for r in rounds]
        if nos != list(range(nos[0], nos[0] + 5)):
            raise ScrapeError(f"tris: sorteo numbers not consecutive: {nos}")
        return {**base, "draw_no": nos[-1], "rounds": rounds,
                "extra_label": None, "jackpot": None}
    # Traditional billete draws
    m = re.search(r"Billete 1° Lugar (\d+) Sorteo (\d+) Fecha [\d/]+ "
                  r"Num\. Terminacion(?: / Signo)? (\d)(?: / ([A-ZÁÉÍÓÚÑ]+))?",
                  text)
    if not m:
        raise ScrapeError(f"{game}: billete pattern not found: {text[:200]!r}")
    billete, sorteo, terminacion, signo = m.groups()
    width = 4 if game == "sorteo-zodiaco" else 5
    if len(billete) != width or not (0 <= int(billete) <= (9999 if width == 4 else 60000)):
        raise ScrapeError(f"{game}: invalid billete {billete!r}")
    if int(billete[-1]) != int(terminacion):
        raise ScrapeError(f"{game}: terminación {terminacion} != billete {billete}")
    draw = {**base, "draw_no": int(sorteo),
            "rounds": [{"main": [int(c) for c in billete], "extra": [],
                        "digits": billete}],
            "extra_label": None, "jackpot": None,
            "billete": billete, "terminacion": terminacion}
    if signo:
        draw["signo"] = signo.title()
    return draw


def _numbers_signature(draw):
    return [(r.get("label"), tuple(r["main"]), tuple(r["extra"]))
            for r in draw["rounds"]]


def scrape_game(game, stored_latest=None, stored_history=None, page=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings} (uk/es shape). Raises ScrapeError on any problem."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Mexico game: {game!r}")
    page = page if page is not None else fetch_results_html()
    draw = parse_panel(game, _panel_text(page, GAMES[game]["panel"]))
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official sorteo {draw['draw_no']} older than "
                f"stored {stored_latest['draw_no']} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _numbers_signature(draw) != _numbers_signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for sorteo {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        # Expected sorteo step between polls of this game.
        step = {"tris": 5, "chispazo": 2}.get(game, 1)
        gap = draw["draw_no"] - stored_latest["draw_no"]
        if gap > step:
            warnings.append(
                f"{game}: sorteo gap {stored_latest['draw_no']} -> "
                f"{draw['draw_no']} (missed draws not in history; "
                "official panel shows latest only)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot") if k in draw}
        for k in ("billete", "terminacion", "signo"):
            if k in draw:
                entry[k] = draw[k]
        history = [entry] + [h for h in history
                             if h["draw_no"] != draw["draw_no"]]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def run(data_dir):
    import json as _json
    import os as _os
    results, all_warnings = {}, []
    for game in GAMES:
        stored_latest = stored_history = None
        for suffix in ("", "-history"):
            path = _os.path.join(data_dir, f"{game}{suffix}.json")
            try:
                with open(path, encoding="utf-8") as f:
                    value = _json.load(f)
            except (FileNotFoundError, _json.JSONDecodeError):
                value = None
            if suffix:
                stored_history = value or []
            else:
                stored_latest = value
        result = scrape_game(game, stored_latest, stored_history)
        _os.makedirs(data_dir, exist_ok=True)
        for name, payload in ((f"{game}.json", result["latest"]),
                              (f"{game}-history.json", result["history"])):
            tmp = _os.path.join(data_dir, name + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                _json.dump(payload, f, ensure_ascii=False, indent=1)
            _os.replace(tmp, _os.path.join(data_dir, name))
        results[game] = result["latest"]
        all_warnings.extend(result["warnings"])
    return results, all_warnings


def main(argv=None):
    import os as _os
    import sys
    argv = argv if argv is not None else sys.argv[1:]
    here = _os.path.dirname(_os.path.abspath(__file__))
    data_dir = _os.path.join(here, "..", "data", "mx")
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
        print(f"{d['game_name']}: sorteo {d['draw_no']} {d['date']}  "
              f"{d['rounds']}  bolsa={d.get('jackpot')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
