#!/usr/bin/env python3
"""France (FDJ) results scraper for lotteryspeed.com (site CLI).

CLI: python3 fr.py [--data-dir DIR] — writes data/fr/<game>.json +
history. Lambda copy at lambda/fr_scrape.py; keep in sync.

Official source only: https://www.fdj.fr/jeux-de-tirage/<slug>/resultats
server-rendered Next.js pages. Verified 2026-12-26 from the dev VM:
all four game pages HTTP 200 (no bot wall, ~0.85-1.4 MB). The RSC
flight payload (self.__next_f.push chunks) embeds React-Query
dehydrated draw objects for every FDJ draw game:
{"id","gameName","date" (Europe/Paris ISO),"externalId","numbers",
"complementariesNumbers","shares" (prize divisions),"jackpotAmount"
(cents),"myMillion"/"raffleCodes"/"options"}. We extract those
objects, pick the newest for the game's FDJ name(s) and validate
count/range/distinct before anything is published.

Loto family: regular draws arrive as gameName "loto" (Mon/Wed/Sat,
externalId 26153 on 2026-12-23); exceptional draws as "grandloto"
(e.g. Grand Loto de Noël Fri 2026-12-25, externalId 26002 — a
separate sequence) or "superloto". Identity is therefore the draw
DATE, not externalId: same-date different numbers = conflict-reject,
older date = refuse to regress, scheduled draw days skipped between
stored and new date = gap warning. Dated URLs
/resultats/<jour>-<d>-<mois>-<yyyy> embed that date's draw (used to
seed history; backfill path if a gap ever appears).

Draw times Europe/Paris (FDJ timestamps in the payload):
Loto 20:55 (Grand Loto 20:40), EuroMillions 21:45, EuroDreams
21:00, Keno 20:35 daily (page copy says "tous les soirs à 20h").
FR is NOT in the {} auto set yet — coordinator decision after a
Sydney test invoke {"country":"fr"} (fdj.fr may geo-fence Lambda
egress even though the dev VM gets 200). Pure stdlib;
scrape_game() storage-pure like uk/es/mx/br.
"""
import html as _html
import json
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

BASE = "https://www.fdj.fr/jeux-de-tirage"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html",
    "Accept-Language": "fr-FR,fr;q=0.9",
}

# count/range validation per game; extra = chance/stars/dream number
GAMES = {
    "loto": {"name": "Loto", "slug": "loto",
             "aliases": ["loto", "grandloto", "superloto"],
             "count": 5, "lo": 1, "hi": 49, "draw_days": [0, 2, 5],
             "extra_count": 1, "extra_lo": 1, "extra_hi": 10,
             "extra_label": "Numéro Chance"},
    "euromillions": {"name": "EuroMillions", "slug": "euromillions-my-million",
                     "aliases": ["euromillions"],
                     "count": 5, "lo": 1, "hi": 50, "draw_days": [1, 4],
                     "extra_count": 2, "extra_lo": 1, "extra_hi": 12,
                     "extra_label": "Étoiles"},
    "eurodreams": {"name": "EuroDreams", "slug": "eurodreams",
                   "aliases": ["eurodreams"],
                   "count": 6, "lo": 1, "hi": 40, "draw_days": [0, 3],
                   "extra_count": 1, "extra_lo": 1, "extra_hi": 5,
                   "extra_label": "Numéro Dream"},
    "keno": {"name": "Keno", "slug": "keno", "aliases": ["keno"],
             "count": 16, "lo": 1, "hi": 70,
             "draw_days": [0, 1, 2, 3, 4, 5, 6]},
}

MONTHS_FR = {"janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5,
             "juin": 6, "juillet": 7, "août": 8, "septembre": 9,
             "octobre": 10, "novembre": 11, "décembre": 12}
HISTORY_CAP = 60  # Keno is daily; keep pages bounded


def fetch_page(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"FDJ HTTP {e.code} for {url} "
                          "(geo/WAF block possible; see DEPLOY.md FR section)")
    except Exception as e:
        raise ScrapeError(f"FDJ fetch failed for {url}: {e}")


def _flight_text(page_html):
    """Concatenate Next.js RSC flight chunks into one string."""
    out = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)',
                         page_html):
        try:
            out.append(json.loads(m.group(1)))
        except ValueError:
            continue
    return "".join(out)


def _draw_objects(flight):
    """All embedded FDJ draw objects (deduped), any game."""
    seen, out = set(), []
    decoder = json.JSONDecoder()
    for m in re.finditer(r'\{"id":"[^"]+","gameName":"', flight):
        try:
            obj, _ = decoder.raw_decode(flight[m.start():])
        except ValueError:
            continue
        if not isinstance(obj, dict) or "numbers" not in obj or "date" not in obj:
            continue
        key = (obj.get("gameName"), obj.get("date"), obj.get("id"))
        if key not in seen:
            seen.add(key)
            out.append(obj)
    return out


def _visible_text(page_html):
    text = re.sub(r"<script.*?</script>", " ", page_html, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", _html.unescape(text))


def _eur(amount):
    """Euros (float) -> fr format '53 926 034 €' / '189 424,60 €'."""
    if amount is None:
        return None
    value = float(amount)
    if value == int(value):
        return f"{int(value):,}".replace(",", " ") + " €"
    s = f"{value:,.2f}"  # 189,424.60 -> 189 424,60
    return s.replace(",", " ").replace(".", ",") + " €"


def _ints(values, game, what):
    out = []
    for v in values or []:
        try:
            out.append(int(str(v).strip()))
        except ValueError:
            raise ScrapeError(f"{game}: non-numeric {what}: {v!r}")
    return out


def _validate(game, nums, count, lo, hi):
    if len(nums) != count:
        raise ScrapeError(f"{game}: expected {count} numbers, got {nums}")
    if any(n < lo or n > hi for n in nums):
        raise ScrapeError(f"{game}: number out of range {lo}-{hi}: {nums}")
    if len(set(nums)) != len(nums):
        raise ScrapeError(f"{game}: duplicate numbers: {nums}")


def _prize_rows(game, obj):
    """FDJ shares -> [{tier, winners, prize_per_winner}] (winset 0,
    plus Loto 2e tirage winset 1 and raffle/My Million rows)."""
    rows = []
    shares = obj.get("shares") or []
    if game == "loto":
        for winset in shares:  # list of lists
            for div in winset or []:
                tier = str(div.get("divisionName") or "").strip()
                if tier == "Raffle":
                    tier = "Codes gagnants"
                elif div.get("winsetId") == 1:
                    tier = f"2e tirage — {tier}"
                rows.append({"tier": tier,
                             "winners": int(div.get("winners") or 0),
                             "prize_per_winner": _eur(div.get("amount")) or "—"})
    elif game in ("euromillions", "eurodreams"):
        for div in shares:
            if div.get("winsetId") not in (0, None):
                continue  # Etoile+ / option winsets not shown
            boards = div.get("winningBoards") or {}
            if boards.get("pensionAmount") is not None:
                prize = (f"{_eur(boards['pensionAmount'])}/mois pendant "
                         f"{boards.get('pensionDuration')} ans")
            else:
                prize = _eur(boards.get("amount")) or "—"
            row = {"tier": str(div.get("divisionName") or "").strip(),
                   "winners": int(div.get("europeWinners") or 0),
                   "prize_per_winner": prize}
            if div.get("franceWinners") is not None:
                row["france_winners"] = int(div["franceWinners"])
            rows.append(row)
        if game == "euromillions" and obj.get("myMillion"):
            rows.append({"tier": "My Million (France)", "winners": 1,
                         "prize_per_winner": "1 000 000 €"})
    # Keno shares are the fixed prize table (no winner counts) — not
    # a draw report; prize_breakdown stays empty, multiplier is shown.
    return rows


def _next_info(game, text):
    """Best-effort next draw date/jackpot from page copy. Never fatal:
    returns (None, None) when the wording changes (build then derives
    the next date from draw days)."""
    date_m = re.search(
        r"Prochain tirage[^.]*?prévu le (?:lundi|mardi|mercredi|jeudi|"
        r"vendredi|samedi|dimanche) (\d{1,2}) ([a-zéû]+) (\d{4})", text)
    jackpot_m = re.search(
        r"Prochain tirage[^.]*?(\d+(?:[.,]\d+)?)\s*millions d'€", text)
    if date_m and date_m.group(2) in MONTHS_FR:
        nd = date(int(date_m.group(3)), MONTHS_FR[date_m.group(2)],
                  int(date_m.group(1))).isoformat()
        nj = None
        if jackpot_m:
            nj = _eur(float(jackpot_m.group(1).replace(",", ".")) * 1_000_000)
        return nd, nj
    # Keno / EuroDreams announce card after "Voir l'émission"
    card = re.search(
        r"Voir l'émission (?:Lundi|Mardi|Mercredi|Jeudi|Vendredi|Samedi|"
        r"Dimanche) (\d{1,2}) ([a-zéû]+) (\d{4}) (.{0,60}?)(?:Jouez|1 tirage)",
        text)
    if card and card.group(2) in MONTHS_FR:
        nd = date(int(card.group(3)), MONTHS_FR[card.group(2)],
                  int(card.group(1))).isoformat()
        nj = None
        m = re.search(r"Jusqu'à (\d+(?:[.,]\d+)?) millions €", card.group(4))
        if m:
            nj = "Jusqu'à " + _eur(float(m.group(1).replace(",", ".")) * 1_000_000)
        m = re.search(r"Jusqu'à ([\d ]+) € / mois.*?pendant (\d+) ans",
                      card.group(4))
        if m:
            nj = (f"Jusqu'à {_eur(float(m.group(1).replace(' ', '')))}/mois "
                  f"pendant {m.group(2)} ans")
        return nd, nj
    return None, None


def parse_page(game, page_html, on_date=None):
    """FDJ result page HTML -> draw dict (mx/br-compatible rounds)."""
    spec = GAMES[game]
    candidates = [o for o in _draw_objects(_flight_text(page_html))
                  if o.get("gameName") in spec["aliases"]
                  and (on_date is None or str(o.get("date"))[:10] == on_date)]
    if not candidates:
        raise ScrapeError(f"{game}: no FDJ draw object for "
                          f"{spec['aliases']} in page (layout changed?)")
    obj = max(candidates, key=lambda o: o["date"])
    draw_date = str(obj["date"])[:10]
    try:
        date.fromisoformat(draw_date)
    except ValueError:
        raise ScrapeError(f"{game}: unparseable FDJ date {obj['date']!r}")
    main = sorted(_ints(obj.get("numbers"), game, "numbers"))
    _validate(game, main, spec["count"], spec["lo"], spec["hi"])
    extra = []
    if spec.get("extra_count"):
        extra = sorted(_ints(obj.get("complementariesNumbers"), game, "extra"))
        _validate(game, extra, spec["extra_count"],
                  spec["extra_lo"], spec["extra_hi"])
    rounds = [{"label": None, "main": main, "extra": extra}]
    options = obj.get("options") or {}
    if game == "loto" and options.get("numbers"):
        second = sorted(_ints(options["numbers"], game, "2e tirage"))
        _validate(game, second, spec["count"], spec["lo"], spec["hi"])
        rounds[0]["label"] = "1er tirage"
        rounds.append({"label": "2e tirage", "main": second, "extra": []})

    jackpot = None
    if obj.get("jackpotAmount") is not None:
        cents = float(obj["jackpotAmount"])
        if game == "eurodreams":  # pension: 20 000 €/month x 30 years
            jackpot = (f"{_eur(cents / 100)}/mois pendant "
                       f"{obj.get('jackpotDuration') or 30} ans")
        else:
            jackpot = _eur(cents / 100)
    extra_text = None
    if game == "euromillions" and obj.get("myMillion"):
        extra_text = "My Million : " + ", ".join(obj["myMillion"])
    elif game == "loto" and obj.get("raffleCodes"):
        amount = re.sub(r"[\u202f\xa0]", " ",
                        str(obj.get('raffleAmount') or '20 000 €'))
        extra_text = f"{len(obj['raffleCodes'])} codes gagnants à {amount}"
    elif game == "keno" and options.get("multiplier"):
        extra_text = f"Multiplicateur x{options['multiplier']}"

    next_date, next_jackpot = _next_info(game, _visible_text(page_html))
    try:
        draw_no = int(obj.get("externalId"))
    except (TypeError, ValueError):
        draw_no = None
    return {
        "date": draw_date,
        "draw_time": str(obj["date"])[11:16] or None,
        "game": game,
        "game_name": spec["name"],
        "fdj_game_name": obj.get("gameName"),
        "draw_no": draw_no,
        "rounds": rounds,
        "extra_label": spec.get("extra_label"),
        "extra_text": extra_text,
        "prize_breakdown": _prize_rows(game, obj),
        "jackpot": jackpot,
        "next_draw_date": next_date,
        "next_jackpot": next_jackpot,
        "next_draw_promo": None,
        "source_url": f"{BASE}/{spec['slug']}/resultats",
    }


def _signature(draw):
    return json.dumps({"rounds": draw.get("rounds"),
                       "extra_text": draw.get("extra_text")}, sort_keys=True)


def _missed_draw_days(game, stored_date, new_date):
    """Scheduled draw dates strictly between stored and new (gap)."""
    missed, d = [], stored_date + timedelta(days=1)
    while d < new_date:
        if d.weekday() in GAMES[game]["draw_days"]:
            missed.append(d.isoformat())
        d += timedelta(days=1)
    return missed


def scrape_game(game, stored_latest=None, stored_history=None, payload=None):
    """Fetch + validate one game. payload = page HTML (tests/seeding).
    Returns {latest, history, is_new, warnings}. Raises ScrapeError
    on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown France game: {game!r}")
    if payload is None:
        payload = fetch_page(f"{BASE}/{GAMES[game]['slug']}/resultats")
    draw = parse_page(game, payload)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["date"] > stored_latest["date"]
    if stored_latest is not None:
        if draw["date"] < stored_latest["date"]:
            raise ScrapeError(
                f"{game}: FDJ latest {draw['date']} older than stored "
                f"{stored_latest['date']} — refusing to regress")
        if draw["date"] == stored_latest["date"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for {draw['date']} changed vs stored "
                "copy — refusing to publish")
        if is_new:
            missed = _missed_draw_days(
                game, date.fromisoformat(stored_latest["date"]),
                date.fromisoformat(draw["date"]))
            if missed:
                warnings.append(
                    f"{game}: gap — scheduled draws {missed} not in "
                    "history (backfill via dated FDJ result URLs)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot", "extra_text",
                  "fdj_game_name") if k in draw}
        history = [entry] + [h for h in history if h["date"] != draw["date"]]
        history = history[:HISTORY_CAP]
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
    data_dir = _os.path.join(here, "..", "data", "fr")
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
