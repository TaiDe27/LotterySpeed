#!/usr/bin/env python3
"""Brazil (Caixa Econômica Federal) results scraper for lotteryspeed.com (site CLI).

CLI: python3 br.py [--data-dir DIR] — writes data/br/<game>.json +
history. Lambda copy at lambda/br_scrape.py; keep in sync.

Official source only: https://servicebus2.caixa.gov.br/portaldeloterias/api/<game>
(latest) and /api/<game>/<concurso> (specific draw). Verified schema
2026-12-26 via cached official response (numero, dataApuracao,
listaDezenas, listaDezenasSegundoSorteio, listaRateioPremio,
nomeTimeCoracaoMesSorte, valorEstimadoProximoConcurso,
dataProximoConcurso, acumulado).

⚠️ Egress: all 10 endpoints returned HTTP 403 (Azion WAF default error
page) from the dev VM on 2026-12-26. Lambda (Sydney) egress unproven —
BR is NOT in the {} auto set; test {"country":"br"} after deploy.
Seed data was cross-checked across multiple reports of the official
Caixa results (see data/br/*.json scraped_at note in DEPLOY.md §11).

Draw days/times America/Sao_Paulo (Caixa calendar, Dec 2026; Sat draws
moved to Sun 11h from Jul 2026): weekday draws 21:00, Sunday 11:00,
Federal Wed 20:00. +Milionária Wed + Sun/Fri conflicting secondary
reports — next-draw date comes from the API when available.
Pure stdlib; scrape_game() storage-pure like uk/es/mx.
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

API = "https://servicebus2.caixa.gov.br/portaldeloterias/api"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "pt-BR,pt;q=0.9",
    "Referer": "https://loterias.caixa.gov.br/",
}

# count/range validation per game; extra = trevos (mais-milionaria)
GAMES = {
    "mega-sena": {"name": "Mega-Sena", "api": "megasena", "count": 6,
                  "lo": 1, "hi": 60, "draw_days": [1, 3, 6]},
    "lotofacil": {"name": "Lotofácil", "api": "lotofacil", "count": 15,
                  "lo": 1, "hi": 25, "draw_days": [0, 1, 2, 3, 4, 6]},
    "quina": {"name": "Quina", "api": "quina", "count": 5,
              "lo": 1, "hi": 80, "draw_days": [0, 1, 2, 3, 4, 6]},
    "lotomania": {"name": "Lotomania", "api": "lotomania", "count": 20,
                  "lo": 0, "hi": 99, "draw_days": [0, 2, 4]},
    "timemania": {"name": "Timemania", "api": "timemania", "count": 7,
                  "lo": 1, "hi": 80, "draw_days": [1, 3, 6]},
    "dupla-sena": {"name": "Dupla Sena", "api": "duplasena", "count": 6,
                   "lo": 1, "hi": 50, "draw_days": [0, 2, 4], "rounds": 2},
    "dia-de-sorte": {"name": "Dia de Sorte", "api": "diadesorte", "count": 7,
                     "lo": 1, "hi": 31, "draw_days": [0, 1, 2, 3, 4, 6]},
    "super-sete": {"name": "Super Sete", "api": "supersete", "count": 7,
                   "lo": 0, "hi": 9, "draw_days": [0, 2, 4], "digits": True},
    "mais-milionaria": {"name": "+Milionária", "api": "maismilionaria",
                        "count": 6, "lo": 1, "hi": 50, "draw_days": [2, 6],
                        "extra_count": 2, "extra_lo": 1, "extra_hi": 6},
    "loteria-federal": {"name": "Loteria Federal", "api": "federal",
                        "count": 0, "lo": 0, "hi": 0, "draw_days": [2, 6],
                        "federal": True},
}

MONTHS_PT = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
             "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def fetch_json(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"Caixa API HTTP {e.code} for {url} "
                          "(Azion WAF blocks some egress; see DEPLOY.md §11)")
    except Exception as e:
        raise ScrapeError(f"Caixa API fetch failed for {url}: {e}")
    try:
        return json.loads(body)
    except ValueError:
        raise ScrapeError(f"Caixa API returned non-JSON for {url}: {body[:120]!r}")


def _iso(br_date):
    """dd/mm/yyyy -> yyyy-mm-dd, None-safe."""
    if not br_date:
        return None
    try:
        d, m, y = br_date.strip().split("/")
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    except (ValueError, AttributeError):
        raise ScrapeError(f"unparseable Caixa date: {br_date!r}")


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


def _brl(value):
    if value is None:
        return None
    s = f"{float(value):,.2f}"  # 1,234,567.89 -> pt-BR 1.234.567,89
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def parse_payload(game, payload):
    """Caixa API JSON -> draw dict (mx-compatible rounds shape)."""
    spec = GAMES[game]
    if not isinstance(payload, dict) or payload.get("numero") is None:
        raise ScrapeError(f"{game}: payload missing concurso numero")
    draw = {
        "date": _iso(payload.get("dataApuracao")),
        "game": game,
        "game_name": spec["name"],
        "draw_no": int(payload["numero"]),
        "rounds": [],
        "prize_breakdown": [],
        "next_draw_date": _iso(payload.get("dataProximoConcurso")),
        "next_jackpot": _brl(payload.get("valorEstimadoProximoConcurso")),
        "next_draw_promo": None,
        "acumulado": bool(payload.get("acumulado")),
        "source_url": "https://loterias.caixa.gov.br/",
    }
    if draw["date"] is None:
        raise ScrapeError(f"{game}: payload missing dataApuracao")

    if spec.get("federal"):
        # listaDezenas carries the 5 prize tickets in some payloads;
        # rateio rows carry ticket values. Keep whatever official
        # fields exist, never invent.
        tickets = [str(v).strip() for v in (payload.get("listaDezenas") or [])]
        draw["bilhetes"] = tickets
        draw["rounds"] = [{"label": f"{i+1}º prêmio", "main": [],
                           "extra": [], "digits": t}
                          for i, t in enumerate(tickets)]
    elif spec.get("digits"):
        nums = _ints(payload.get("listaDezenas"), game, "dezenas")
        _validate(game, nums, spec["count"], spec["lo"], spec["hi"],
                  distinct=False)
        draw["rounds"] = [{"label": None, "main": nums, "extra": [],
                           "digits": "".join(str(n) for n in nums)}]
    else:
        nums = sorted(_ints(payload.get("listaDezenas"), game, "dezenas"))
        _validate(game, nums, spec["count"], spec["lo"], spec["hi"])
        extra = []
        if spec.get("extra_count"):
            # Trevos arrive in listaDezenasSegundoSorteio or trevos field
            raw = payload.get("listaDezenasSegundoSorteio") or \
                payload.get("trevosSorteados") or []
            extra = sorted(_ints(raw, game, "trevos"))
            _validate(game, extra, spec["extra_count"],
                      spec["extra_lo"], spec["extra_hi"])
        draw["rounds"] = [{"label": "1º sorteio" if spec.get("rounds") else None,
                           "main": nums, "extra": extra}]
        if spec.get("rounds") == 2:
            nums2 = sorted(_ints(payload.get("listaDezenasSegundoSorteio"),
                                 game, "dezenas 2º sorteio"))
            _validate(game, nums2, spec["count"], spec["lo"], spec["hi"])
            draw["rounds"].append({"label": "2º sorteio", "main": nums2,
                                   "extra": []})

    # Timemania team / Dia de Sorte month share one field.
    team_month = (payload.get("nomeTimeCoracaoMesSorte") or "").strip("\x00 ").strip()
    if team_month:
        draw["extra_text"] = team_month

    for row in payload.get("listaRateioPremio") or []:
        draw["prize_breakdown"].append({
            "tier": str(row.get("descricaoFaixa") or "").strip(),
            "winners": int(row.get("numeroDeGanhadores") or 0),
            "prize_per_winner": _brl(row.get("valorPremio")) or "R$ 0,00",
        })
    draw["jackpot"] = draw["next_jackpot"]
    return draw


def _signature(draw):
    return json.dumps(
        {"rounds": draw.get("rounds"), "extra_text": draw.get("extra_text"),
         "bilhetes": draw.get("bilhetes")}, sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Brazil game: {game!r}")
    if payload is None:
        payload = fetch_json(f"{API}/{GAMES[game]['api']}")
    draw = parse_payload(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official concurso {draw['draw_no']} older than "
                f"stored {stored_latest['draw_no']} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for concurso {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        gap = draw["draw_no"] - stored_latest["draw_no"]
        if gap > 1:
            warnings.append(
                f"{game}: concurso gap {stored_latest['draw_no']} -> "
                f"{draw['draw_no']} (history may miss draws; backfill via "
                f"/api/{GAMES[game]['api']}/<concurso> when egress works)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot", "extra_text",
                  "bilhetes") if k in draw}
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
    data_dir = _os.path.join(here, "..", "data", "br")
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
        print(f"{d['game_name']}: concurso {d['draw_no']} {d['date']} {d['rounds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
