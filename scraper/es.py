#!/usr/bin/env python3
"""Spain (SELAE) lottery results scraper for lotteryspeed.com (site CLI).

CLI: python3 es.py [--data-dir DIR] — writes data/es/<game>.json +
history. The Lambda copy at lambda/es_scrape.py is the same parser
used in production; keep the two in sync.

Source (official only): https://www.loteriasyapuestas.es
  JSON service used by the official site itself:
  /servicios/buscadorSorteos?game_id=<ID>&celebrados=true
      &fechaInicioInclusiva=aaaammdd&fechaFinInclusiva=aaaammdd
  Upcoming draws (next jackpot estimate): celebrados=false.

Games: Euromillones (EMIL), La Primitiva (LAPR), Bonoloto (BONO),
El Gordo de la Primitiva (ELGR), Lotería Nacional (LNAC, regular
Thu/Sat draws plus extraordinary draws such as Navidad 22 Dec and
El Niño 6 Jan, which arrive through the same feed and are flagged
via draw_name).

NOTE (verified 2026-12-26): loteriasyapuestas.es sits behind Akamai
and returned HTTP 403 to this project's dev VM (non-Spanish datacenter
IP). The same URLs return full JSON from a normal browser. Lambda
egress must be verified after deployment; if ap-southeast-2 is also
blocked, run the Spain schedules from an EU region (eu-south-2 /
eu-west-3). A 403 raises ScrapeError and nothing is published.

Pure stdlib. scrape_game() is storage-pure: caller passes stored
latest/history and receives merged latest/history to commit, exactly
like uk_scrape.py. Validation: count/range/distinctness per game,
complementario not among main numbers, draw-number continuity
(composite draw_no = anyo*1000 + numero, since SELAE numbers reset
each year), combinacion vs combinacion_acta cross-check.
"""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _MADRID = ZoneInfo("Europe/Madrid")
except Exception:
    _MADRID = timezone.utc

BASE = "https://www.loteriasyapuestas.es"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9",
    "Accept": "application/json, text/plain, */*",
    "Referer": BASE + "/es/resultados",
}

# main: (count, min, max); extra: list of (min, max, label)
GAMES = {
    "euromillones": {
        "name": "Euromillones", "game_id": "EMIL",
        "main": (5, 1, 50), "extra": [(1, 12, "Estrellas"), (1, 12, "Estrellas")],
        "draw_days": [1, 4],  # Tue, Fri
        "slug": "euromillones",
    },
    "la-primitiva": {
        "name": "La Primitiva", "game_id": "LAPR",
        "main": (6, 1, 49), "extra": [(1, 49, "Complementario"), (0, 9, "Reintegro")],
        "draw_days": [0, 3, 5],  # Mon, Thu, Sat
        "slug": "la-primitiva",
    },
    "bonoloto": {
        "name": "Bonoloto", "game_id": "BONO",
        "main": (6, 1, 49), "extra": [(1, 49, "Complementario"), (0, 9, "Reintegro")],
        "draw_days": [0, 1, 2, 3, 4, 5, 6],  # daily
        "slug": "bonoloto",
    },
    "el-gordo": {
        "name": "El Gordo de la Primitiva", "game_id": "ELGR",
        "main": (5, 1, 54), "extra": [(0, 9, "Clave")],
        "draw_days": [6],  # Sun
        "slug": "gordo-primitiva",
    },
    "loteria-nacional": {
        "name": "Lotería Nacional", "game_id": "LNAC",
        "main": (1, 0, 99999), "extra": [],
        "draw_days": [3, 5],  # Thu, Sat (extraordinary draws vary)
        "slug": "loteria-nacional",
    },
}


class ScrapeError(Exception):
    pass


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"official source HTTP {e.code} for {url} "
                          f"(Akamai may block this egress IP)") from e
    except urllib.error.URLError as e:
        raise ScrapeError(f"official source unreachable: {e}") from e
    try:
        data = json.loads(body)
    except json.JSONDecodeError as e:
        raise ScrapeError(f"official source returned non-JSON: {body[:120]!r}") from e
    if not isinstance(data, list):
        raise ScrapeError(f"official source returned unexpected payload: {str(data)[:120]!r}")
    return data


def _url(game_id, celebrados, start, end):
    return (f"{BASE}/servicios/buscadorSorteos?game_id={game_id}"
            f"&celebrados={'true' if celebrados else 'false'}"
            f"&fechaInicioInclusiva={start:%Y%m%d}"
            f"&fechaFinInclusiva={end:%Y%m%d}")


def fmt_eur(value):
    """SELAE money string ('189424,69' euros, or '54000000') -> es-ES
    '189.424,69 €' / '54.000.000 €'. Returns None for 0/empty."""
    if value is None:
        return None
    s = str(value).strip()
    if not s or s == "0":
        return None
    if "," in s:
        whole, frac = s.split(",", 1)
        frac = (frac + "00")[:2]
    else:
        whole, frac = s, None
    whole = whole.lstrip("0") or "0"
    grouped = f"{int(whole):,}".replace(",", ".")
    if frac and frac != "00":
        return f"{grouped},{frac} €"
    return f"{grouped} €"


def _ints(text):
    return [int(x) for x in re.findall(r"\d+", text or "")]


def parse_combinacion(game, raw):
    """Official 'combinacion' string -> rounds list (UK-compatible)."""
    comb = (raw.get("combinacion") or "").strip()
    if game == "euromillones":
        nums = _ints(comb)
        if len(nums) != 7:
            raise ScrapeError(f"{game}: bad combinacion {comb!r}")
        return [{"main": nums[:5], "extra": nums[5:]}]
    if game in ("la-primitiva", "bonoloto"):
        m = re.match(r"([\d\s-]+)C\((\d+)\)\s*R\((\d+)\)", comb)
        if not m:
            raise ScrapeError(f"{game}: bad combinacion {comb!r}")
        return [{"main": _ints(m.group(1)),
                 "extra": [int(m.group(2)), int(m.group(3))]}]
    if game == "el-gordo":
        m = re.match(r"([\d\s-]+)R\((\d+)\)", comb)
        if not m:
            raise ScrapeError(f"{game}: bad combinacion {comb!r}")
        return [{"main": _ints(m.group(1)), "extra": [int(m.group(2))]}]
    raise ScrapeError(f"{game}: no combinacion parser")


def parse_nacional(raw):
    """Lotería Nacional prize structure (5-digit décimo numbers kept
    as zero-padded strings)."""
    def decimo(obj):
        if not obj or not obj.get("decimo"):
            return None
        return str(obj["decimo"]).zfill(5)

    def decimo_list(key, width):
        return [str(o["decimo"]).zfill(width) for o in (raw.get(key) or [])
                if o.get("decimo") is not None]

    primer = decimo(raw.get("primerPremio"))
    if not primer:
        raise ScrapeError("loteria-nacional: primerPremio missing")
    return {
        "primer": primer,
        "segundo": decimo(raw.get("segundoPremio")),
        "terceros": decimo_list("tercerosPremios", 5),
        "cuartos": decimo_list("cuartosPremios", 5),
        "quintos": decimo_list("quintosPremios", 5),
        "extracciones_4": decimo_list("extraccionesDeCuatroCifras", 4),
        "extracciones_3": decimo_list("extraccionesDeTresCifras", 3),
        "extracciones_2": decimo_list("extraccionesDeDosCifras", 2),
        "reintegros": decimo_list("reintegros", 1),
        "precio_decimo": raw.get("precioDecimo"),
    }


def validate_draw(game, draw):
    cfg = GAMES[game]
    errors = []
    if game == "loteria-nacional":
        nac = draw.get("nacional") or {}
        for label in ("primer", "segundo"):
            v = nac.get(label)
            if v is not None and not re.fullmatch(r"\d{5}", v):
                errors.append(f"{label} not 5 digits: {v!r}")
        for key, width in (("terceros", 5), ("cuartos", 5), ("quintos", 5),
                           ("extracciones_4", 4), ("extracciones_3", 3),
                           ("extracciones_2", 2), ("reintegros", 1)):
            for v in nac.get(key) or []:
                if not re.fullmatch(r"\d{%d}" % width, v):
                    errors.append(f"{key} entry not {width} digits: {v!r}")
        if errors:
            raise ScrapeError(f"{game} draw {draw.get('draw_no')}: " + "; ".join(errors))
        return
    if len(draw["rounds"]) != 1:
        errors.append(f"expected 1 round, got {len(draw['rounds'])}")
    rnd = draw["rounds"][0]
    count, lo, hi = cfg["main"]
    if len(rnd["main"]) != count:
        errors.append(f"main: expected {count} numbers, got {len(rnd['main'])}")
    if len(set(rnd["main"])) != len(rnd["main"]):
        errors.append(f"main: duplicate numbers {rnd['main']}")
    bad = [n for n in rnd["main"] if not lo <= n <= hi]
    if bad:
        errors.append(f"main: out of range {lo}-{hi}: {bad}")
    if len(rnd["extra"]) != len(cfg["extra"]):
        errors.append(f"extra: expected {len(cfg['extra'])}, got {len(rnd['extra'])}")
    for n, (elo, ehi, label) in zip(rnd["extra"], cfg["extra"]):
        if not elo <= n <= ehi:
            errors.append(f"{label}: out of range {elo}-{ehi}: {n}")
    if game == "euromillones" and len(set(rnd["extra"])) != len(rnd["extra"]):
        errors.append(f"Estrellas duplicate: {rnd['extra']}")
    if game in ("la-primitiva", "bonoloto") and rnd["extra"] \
            and rnd["extra"][0] in rnd["main"]:
        errors.append(f"Complementario {rnd['extra'][0]} duplicates a main number")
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
        if game == "loteria-nacional" and \
                (new_draw.get("nacional") or {}).get("primer") != \
                (stored_latest.get("nacional") or {}).get("primer"):
            raise ScrapeError(f"{game}: draw {new_draw['draw_no']} primer premio changed")
    elif new_draw["draw_no"] > stored_latest["draw_no"] + 1:
        # Composite numbers jump at year change (2026104 -> 2027001);
        # only warn within the same year.
        if new_draw["anyo"] == stored_latest.get("anyo"):
            warnings.append(
                f"{game}: draw gap {stored_latest['draw_no']} -> {new_draw['draw_no']}")
    if new_draw["date"] < stored_latest["date"]:
        raise ScrapeError(f"{game}: draw date went backwards")
    return warnings


def _prize_rows(raw):
    rows = []
    for r in raw.get("escrutinio") or []:
        tier = re.sub(r"\s+", " ", str(r.get("tipo") or "")).strip()
        # SELAE tipo strings use HTML entities for º/ª in some games.
        tier = tier.replace("&#x00ba;", "º").replace("&#x00aa;", "ª")
        row = {"tier": tier,
               "winners": int(r.get("ganadores") or 0),
               "prize_per_winner": fmt_eur(r.get("premio")) or "0 €"}
        if r.get("ganadores_eu") is not None:
            row["eu_winners"] = int(r["ganadores_eu"])
        if r.get("resultado") is not None:
            row["resultado"] = str(r["resultado"]).zfill(5)
        rows.append(row)
    return rows


def parse_draw(game, raw):
    cfg = GAMES[game]
    fecha = str(raw.get("fecha_sorteo") or "")
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:\s+(\d{2}:\d{2}))?", fecha)
    if not m:
        raise ScrapeError(f"{game}: bad fecha_sorteo {fecha!r}")
    anyo = int(raw.get("anyo") or m.group(1)[:4])
    numero = int(raw.get("numero") or raw.get("num_sorteo") or 0)
    if not numero:
        raise ScrapeError(f"{game}: draw numero missing in {fecha!r}")
    draw = {
        "date": m.group(1),
        "draw_time": m.group(2),
        "draw_no": anyo * 1000 + numero,
        "numero": numero,
        "anyo": anyo,
        "id_sorteo": raw.get("id_sorteo"),
    }
    if game == "loteria-nacional":
        nac = parse_nacional(raw)
        draw["nacional"] = nac
        draw["rounds"] = [{"main": [int(nac["primer"])], "extra": []}]
        nombre = (raw.get("nombre") or "").strip().lower()
        draw["draw_name"] = nombre[:1].upper() + nombre[1:] if nombre else None
        # Primer premio per décimo from escrutinio (premio field).
        primer_row = next((r for r in _prize_rows(raw)
                           if r["tier"].startswith("1er")), None)
        draw["jackpot"] = primer_row["prize_per_winner"] if primer_row else None
    else:
        draw["rounds"] = parse_combinacion(game, raw)
        # Cross-check against combinacion_acta (draw order): same set.
        acta = raw.get("combinacion_acta") or ""
        if acta:
            acta_main = _ints(re.split(r"[CR]\(", acta)[0])[:cfg["main"][0]]
            if sorted(acta_main) != sorted(draw["rounds"][0]["main"]):
                raise ScrapeError(
                    f"{game}: combinacion vs acta disagree on {draw['date']}")
        draw["jackpot"] = fmt_eur(raw.get("premio_bote"))
    if raw.get("millon") and raw["millon"].get("combinacion") not in (None, "-"):
        draw["millon"] = raw["millon"]["combinacion"]
    if raw.get("joker") and raw["joker"].get("combinacion"):
        draw["joker"] = str(raw["joker"]["combinacion"]).zfill(7)
    validate_draw(game, draw)
    return draw


def scrape_game(game, stored_latest=None, stored_history=None, today=None):
    """Scrape + validate one game against stored repo data.

    Returns dict: latest, history, is_new, warnings (uk_scrape shape).
    Raises ScrapeError on any failure — caller must not publish.
    """
    cfg = GAMES[game]
    today = today or datetime.now(_MADRID).date()
    past = fetch_json(_url(cfg["game_id"], True, today - timedelta(days=21), today))
    draws = []
    for raw in past:
        # Upcoming draws sometimes leak into celebrados=true with no
        # combination yet; skip anything without a result.
        if game == "loteria-nacional":
            if not (raw.get("primerPremio") or {}).get("decimo"):
                continue
        elif not raw.get("combinacion"):
            continue
        draws.append((raw, parse_draw(game, raw)))
    if not draws:
        raise ScrapeError(f"{game}: no completed draws in official feed")
    draws.sort(key=lambda rd: rd[1]["draw_no"], reverse=True)
    latest_raw, latest = draws[0]

    # Next draw + official jackpot estimate (best effort: a failure
    # here must not block publishing the result itself).
    next_date, next_jackpot = None, None
    try:
        future = fetch_json(_url(cfg["game_id"], False, today,
                                 today + timedelta(days=14)))
        upcoming = []
        for raw in future:
            d = str(raw.get("fecha_sorteo") or "")[:10]
            if d > latest["date"]:
                upcoming.append((d, fmt_eur(raw.get("premio_bote"))))
        if upcoming:
            upcoming.sort()
            next_date, next_jackpot = upcoming[0]
    except ScrapeError:
        pass

    latest_full = dict(latest)
    latest_full.update({
        "game": game,
        "game_name": cfg["name"],
        "extra_label": cfg["extra"][0][2] if cfg["extra"] else None,
        "extra_labels": [e[2] for e in cfg["extra"]],
        "prize_breakdown": _prize_rows(latest_raw),
        "next_draw_date": next_date,
        "next_jackpot": next_jackpot,
        "next_draw_promo": (f"{next_date} · Bote {next_jackpot}"
                            if next_date and next_jackpot else None),
        "source_url": f"{BASE}/es/{cfg['slug']}/resultados",
        "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })

    warnings = check_continuity(game, latest_full, stored_latest)
    is_new = stored_latest is None or latest["draw_no"] > stored_latest["draw_no"]

    by_no = {d["draw_no"]: d for d in (stored_history or [])}
    for _raw, d in draws:
        entry = {"date": d["date"], "draw_no": d["draw_no"],
                 "numero": d["numero"], "anyo": d["anyo"],
                 "rounds": d["rounds"]}
        for key in ("millon", "joker", "draw_name"):
            if d.get(key):
                entry[key] = d[key]
        if game == "loteria-nacional":
            entry["nacional"] = {k: d["nacional"].get(k) for k in
                                 ("primer", "segundo", "reintegros")}
        if d["draw_no"] in by_no and by_no[d["draw_no"]]["rounds"] != d["rounds"]:
            raise ScrapeError(f"{game}: history conflict on draw {d['draw_no']}")
        by_no[d["draw_no"]] = entry
    history = sorted(by_no.values(), key=lambda d: d["draw_no"], reverse=True)

    return {"latest": latest_full, "history": history,
            "is_new": is_new, "warnings": warnings}


def run(data_dir):
    import json as _json
    results, all_warnings = {}, []
    for game in GAMES:
        stored_latest = stored_history = None
        for suffix in ("", "-history"):
            path = os.path.join(data_dir, f"{game}{suffix}.json")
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
        os.makedirs(data_dir, exist_ok=True)
        for name, payload in ((f"{game}.json", result["latest"]),
                              (f"{game}-history.json", result["history"])):
            tmp = os.path.join(data_dir, name + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                _json.dump(payload, f, ensure_ascii=False, indent=1)
            os.replace(tmp, os.path.join(data_dir, name))
        results[game] = result["latest"]
        all_warnings.extend(result["warnings"])
    return results, all_warnings


def main(argv=None):
    import sys
    argv = argv if argv is not None else sys.argv[1:]
    here = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(here, "..", "data", "es")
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
        print(f"{d['game_name']}: sorteo {d['numero']}/{d['anyo']} {d['date']}  "
              f"{d['rounds']}  bote={d.get('jackpot')}  "
              f"prize_rows={len(d.get('prize_breakdown') or [])}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
