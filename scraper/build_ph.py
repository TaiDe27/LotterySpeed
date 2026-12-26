#!/usr/bin/env python3
"""Generate static Philippines pages for lotteryspeed.com (site CLI).

build_ph_files(data) returns {repo-relative path: content} for /ph/;
homepage + sitemap assembled by build_uk.py. Site copy at
site/scraper/build_ph.py adds a local CLI (PH pages only — it does
NOT touch homepage/sitemap; the integrator wires those).
Languages (TD's rule): Filipino (fil-PH) first at /ph/...; permanent
second-choice en /ph/en/..., es /ph/es/..., pt /ph/pt/...,
fr /ph/fr/... (English is second choice, no duplicate Filipino).
Every number rendered comes from scraper JSON — nothing invented.
Jackpot shown is the latest draw's official jackpot (next-draw
jackpot is not in the official payload); a null jackpot (fresh
2D/3D draw, fill-in pending) renders no jackpot line at all.
"""
import html
import os
from datetime import date, datetime, time, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _MNL = ZoneInfo("Asia/Manila")
except Exception:
    _MNL = timezone(timedelta(hours=8))

SITE = "https://lotteryspeed.com"
GAMES = ["ultra-lotto-6-58", "grand-lotto-6-55", "super-lotto-6-49",
         "mega-lotto-6-45", "lotto-6-42", "6d-lotto", "4d-lotto",
         "3d-lotto", "2d-lotto"]
DRAW_DAYS = {"ultra-lotto-6-58": [1, 4, 6], "grand-lotto-6-55": [0, 2, 5],
             "super-lotto-6-49": [1, 3, 6], "mega-lotto-6-45": [0, 2, 4],
             "lotto-6-42": [1, 3, 5], "6d-lotto": [1, 3, 5],
             "4d-lotto": [0, 2, 4], "3d-lotto": [0, 1, 2, 3, 4, 5, 6],
             "2d-lotto": [0, 1, 2, 3, 4, 5, 6]}
DRAW_TIMES = {g: ["21:00"] for g in GAMES}
DRAW_TIMES.update({"3d-lotto": ["14:00", "17:00", "21:00"],
                   "2d-lotto": ["14:00", "17:00", "21:00"]})
LANGS = ["fil", "en", "es", "pt", "fr"]
HREFLANG = {"fil": "fil-PH", "en": "en", "es": "es", "pt": "pt",
            "fr": "fr"}
LANG_NAMES = {"fil": "Filipino", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
MONTHS = {
    "fil": ["Enero", "Pebrero", "Marso", "Abril", "Mayo", "Hunyo",
            "Hulyo", "Agosto", "Setyembre", "Oktubre", "Nobyembre",
            "Disyembre"],
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November",
           "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio",
           "julio", "agosto", "septiembre", "octubre", "noviembre",
           "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro",
           "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre",
           "décembre"],
}
WEEKDAYS = {
    "fil": ["Lunes", "Martes", "Miyerkules", "Huwebes", "Biyernes",
            "Sabado", "Linggo"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes",
           "sábado", "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira",
           "quinta-feira", "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
           "samedi", "dimanche"],
}
# Filipino search-term titles ("resulta ng lotto ngayon" family).
GAME_TITLES_FIL = {
    "ultra-lotto-6-58": "Resulta ng Ultra Lotto 6/58 Ngayon — Mga Nanalong Numero",
    "grand-lotto-6-55": "Resulta ng Grand Lotto 6/55 Ngayon — Mga Nanalong Numero",
    "super-lotto-6-49": "Resulta ng Super Lotto 6/49 Ngayon — Mga Nanalong Numero",
    "mega-lotto-6-45": "Resulta ng Mega Lotto 6/45 Ngayon — Mga Nanalong Numero",
    "lotto-6-42": "Resulta ng Lotto 6/42 Ngayon — Mga Nanalong Numero",
    "6d-lotto": "Resulta ng 6D Lotto Ngayon — Mga Nanalong Numero",
    "4d-lotto": "Resulta ng 4D Lotto Ngayon — Mga Nanalong Numero",
    "3d-lotto": "Resulta ng Swertres (3D Lotto) Ngayon — 2PM, 5PM at 9PM",
    "2d-lotto": "Resulta ng EZ2 (2D Lotto) Ngayon — 2PM, 5PM at 9PM",
}
T = {
    "fil": {
        "ph_title": "Resulta ng Lotto Ngayon — PCSO Lotto Results: 6/58, 6/55, 6/49, 6/45, 6/42, Swertres at EZ2",
        "ph_desc": "Pinakabagong opisyal na resulta ng PCSO lotto ngayon: Ultra Lotto 6/58, Grand Lotto 6/55, Super Lotto 6/49, Mega Lotto 6/45, Lotto 6/42, 6D, 4D, Swertres (3D) at EZ2 (2D). Mga nanalong numero, jackpot at mga nakaraang resulta.",
        "ph_h1": "Resulta ng lotto ngayon (PCSO)",
        "ph_lede": "Mga nanalong numero ng PCSO, inilalathala agad pagkatapos ng bawat draw (2PM, 5PM at 9PM, oras sa Maynila).",
        "results_word": "Resulta", "latest_draw": "Pinakabagong draw",
        "draw_no": "Draw", "next_draw": "Susunod na draw",
        "jackpot": "Jackpot", "winners": "Bilang ng nanalo",
        "no_winner": "walang nanalo ng jackpot",
        "draw_days": "Mga araw ng draw",
        "history": "Mga nakaraang resulta",
        "date": "Petsa", "time": "Oras", "numbers": "Mga nanalong numero",
        "view_results": "Tingnan ang resulta",
        "source": "Pinagmulan: PCSO (opisyal)",
        "official_prevails": "Ang mga resulta ay mula sa opisyal na PCSO (pcso.gov.ph at LottoMatik, ang opisyal na online hub ng PCSO). Kung may pagkakaiba, ang opisyal na resulta ng PCSO ang masusunod. Palaging i-verify ang iyong ticket sa PCSO bago mag-claim ng premyo.",
        "responsible": "Maglaro nang responsable. Para lamang sa 18 taong gulang pataas ang lotto. Resulta lamang ang inilalathala ng site na ito — hindi kami nagbebenta ng ticket at hindi kami nanghuhula ng mga nanalong numero.",
        "game_desc": "Resulta ng {game} ngayon, draw {no} noong {date}: mga nanalong numero {numbers}. Jackpot, susunod na draw at mga nakaraang resulta.",
        "game_title": "Resulta ng {game} Ngayon — Mga Nanalong Numero",
        "game_h1": "Resulta ng {game}",
        "manila_time": "oras sa Maynila",
        "every_day": "araw-araw",
    },
    "en": {
        "ph_title": "PCSO Lotto Results Today — 6/58, 6/55, 6/49, 6/45, 6/42, Swertres and EZ2",
        "ph_desc": "Latest official PCSO lotto results from the Philippines: Ultra Lotto 6/58, Grand Lotto 6/55, Super Lotto 6/49, Mega Lotto 6/45, Lotto 6/42, 6D, 4D, 3D Swertres and 2D EZ2 winning numbers, jackpots and previous results.",
        "ph_h1": "Philippines Lotto Results (PCSO)",
        "ph_lede": "Winning numbers from the Philippine Charity Sweepstakes Office, published fast after every 2PM, 5PM and 9PM draw (Manila time).",
        "results_word": "Results", "latest_draw": "Latest draw",
        "draw_no": "Draw", "next_draw": "Next draw",
        "jackpot": "Jackpot", "winners": "Winners",
        "no_winner": "no jackpot winner",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "time": "Time", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: PCSO (official)",
        "official_prevails": "Results are reproduced from the official PCSO sources (pcso.gov.ph and LottoMatik, the official PCSO online hub). In case of any discrepancy, the official PCSO results prevail. Always check your ticket with PCSO before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results, draw {no} on {date}: winning numbers {numbers}. Jackpot, next draw and previous results.",
        "game_title": "{game} Results Today — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "manila_time": "Manila time",
        "every_day": "every day",
    },
    "es": {
        "ph_title": "Resultados de la lotería de Filipinas hoy — PCSO: 6/58, 6/55, 6/49, 6/45, 6/42, Swertres y EZ2",
        "ph_desc": "Últimos resultados oficiales de la lotería PCSO de Filipinas: Ultra Lotto 6/58, Grand Lotto 6/55, Super Lotto 6/49, Mega Lotto 6/45, Lotto 6/42, 6D, 4D, 3D Swertres y 2D EZ2. Números ganadores, botes e historial.",
        "ph_h1": "Resultados de la lotería de Filipinas (PCSO)",
        "ph_lede": "Números ganadores de la PCSO, publicados rápidamente después de cada sorteo de las 14:00, 17:00 y 21:00 (hora de Manila).",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "draw_no": "Sorteo", "next_draw": "Próximo sorteo",
        "jackpot": "Bote", "winners": "Ganadores",
        "no_winner": "sin ganador del bote",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "time": "Hora", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: PCSO (oficial)",
        "official_prevails": "Los resultados se reproducen desde las fuentes oficiales de la PCSO (pcso.gov.ph y LottoMatik, su plataforma oficial en línea). En caso de discrepancia, prevalecen los resultados oficiales de la PCSO. Comprueba siempre tu billete con la PCSO antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game}, sorteo {no} del {date}: números ganadores {numbers}. Bote, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} hoy — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "manila_time": "hora de Manila",
        "every_day": "todos los días",
    },
    "pt": {
        "ph_title": "Resultados da loteria das Filipinas hoje — PCSO: 6/58, 6/55, 6/49, 6/45, 6/42, Swertres e EZ2",
        "ph_desc": "Últimos resultados oficiais da loteria PCSO das Filipinas: Ultra Lotto 6/58, Grand Lotto 6/55, Super Lotto 6/49, Mega Lotto 6/45, Lotto 6/42, 6D, 4D, 3D Swertres e 2D EZ2. Números sorteados, prêmios e histórico.",
        "ph_h1": "Resultados da loteria das Filipinas (PCSO)",
        "ph_lede": "Números sorteados da PCSO, publicados rapidamente após cada sorteio das 14h, 17h e 21h (horário de Manila).",
        "results_word": "Resultado", "latest_draw": "Último sorteio",
        "draw_no": "Sorteio", "next_draw": "Próximo sorteio",
        "jackpot": "Prêmio", "winners": "Ganhadores",
        "no_winner": "sem ganhador do prêmio principal",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "time": "Hora", "numbers": "Números sorteados",
        "view_results": "Ver resultado",
        "source": "Fonte: PCSO (oficial)",
        "official_prevails": "Os resultados são reproduzidos das fontes oficiais da PCSO (pcso.gov.ph e LottoMatik, a plataforma oficial online da PCSO). Em caso de divergência, prevalecem os resultados oficiais da PCSO. Confira sempre o seu bilhete junto à PCSO antes de resgatar um prêmio.",
        "responsible": "Jogue com responsabilidade. Loterias são proibidas para menores de 18 anos. Este site apenas publica resultados: não vendemos apostas nem prevemos números vencedores.",
        "game_desc": "Resultado de {game} hoje, sorteio {no} de {date}: números sorteados {numbers}. Prêmio, próximo sorteio e resultados anteriores.",
        "game_title": "Resultado {game} hoje — Últimos números sorteados",
        "game_h1": "Resultado {game}",
        "manila_time": "horário de Manila",
        "every_day": "todos os dias",
    },
    "fr": {
        "ph_title": "Résultats de la loterie philippine aujourd'hui — PCSO : 6/58, 6/55, 6/49, 6/45, 6/42, Swertres et EZ2",
        "ph_desc": "Derniers résultats officiels de la loterie PCSO des Philippines : Ultra Lotto 6/58, Grand Lotto 6/55, Super Lotto 6/49, Mega Lotto 6/45, Lotto 6/42, 6D, 4D, 3D Swertres et 2D EZ2. Numéros gagnants, jackpots et historique.",
        "ph_h1": "Résultats de la loterie philippine (PCSO)",
        "ph_lede": "Numéros gagnants de la PCSO, publiés rapidement après chaque tirage de 14h, 17h et 21h (heure de Manille).",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "draw_no": "Tirage", "next_draw": "Prochain tirage",
        "jackpot": "Jackpot", "winners": "Gagnants",
        "no_winner": "aucun gagnant du jackpot",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "time": "Heure", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : PCSO (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis les sources officielles de la PCSO (pcso.gov.ph et LottoMatik, sa plateforme officielle en ligne). En cas de divergence, les résultats officiels de la PCSO prévalent. Vérifiez toujours votre ticket auprès de la PCSO avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game}, tirage {no} du {date} : numéros gagnants {numbers}. Jackpot, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} aujourd'hui — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "manila_time": "heure de Manille",
        "every_day": "tous les jours",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "fil":
        return (f"{WEEKDAYS[lang][d.weekday()]}, {d.day} ng "
                f"{MONTHS[lang][d.month - 1]} {d.year}")
    if lang in ("es", "pt"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} "
            f"{MONTHS[lang][d.month - 1]} {d.year}")


def fmt_time(hhmm, lang):
    h = int(hhmm[:2])
    if lang in ("fil", "en"):
        suffix = "AM" if h < 12 else "PM"
        return f"{h % 12 or 12}:00 {suffix}"
    return hhmm


def next_draw(game, latest, now=None):
    """Next scheduled slot (Manila) after the latest stored draw;
    if that slot is long past (stale data), the next slot from now."""
    now = now or datetime.now(_MNL)
    latest_dt = datetime.combine(
        date.fromisoformat(latest["date"]),
        time.fromisoformat(latest.get("time") or "21:00"), tzinfo=_MNL)
    start = max(latest_dt + timedelta(minutes=1),
                now - timedelta(hours=3))
    d = start.date()
    for _ in range(14):
        if d.weekday() in DRAW_DAYS[game]:
            for hhmm in DRAW_TIMES[game]:
                slot = datetime.combine(d, time.fromisoformat(hhmm),
                                        tzinfo=_MNL)
                if slot >= start:
                    return slot.date().isoformat(), hhmm
        d += timedelta(days=1)
    raise ValueError(f"no next draw slot for {game}")


def lang_prefix(lang):
    return "" if lang == "fil" else f"{lang}/"


def page_path(lang, game=None):
    base = f"ph/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def page_paths():
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for game in GAMES:
            paths.append(page_path(lang, game))
    return paths


def balls_html(draw):
    out = []
    for rnd in draw["rounds"]:
        if rnd.get("digits"):
            balls = "".join(f'<span class="ball">{c}</span>'
                            for c in rnd["digits"])
        else:
            balls = "".join(f'<span class="ball">{n:02d}</span>'
                            for n in rnd["main"])
        out.append(f'<div class="balls">{balls}</div>')
    return "\n".join(out)


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        if rnd.get("digits"):
            parts.append("-".join(rnd["digits"]))
        else:
            parts.append("-".join(f"{n:02d}" for n in rnd["main"]))
    return " · ".join(parts)


def jackpot_html(lang, latest):
    if not latest.get("jackpot"):
        return ""
    t = T[lang]
    winners = latest.get("winners")
    if winners is None:
        detail = ""
    elif winners == 0:
        detail = f' · {esc(t["no_winner"])}'
    else:
        detail = f' · {esc(t["winners"])}: {winners:,}'
    return (f'<p class="jackpot">{esc(t["jackpot"])}: '
            f'{esc(latest["jackpot"])}{detail}</p>')


def head_html(lang, title, desc, path, game=None):
    alternates = "\n".join(
        f'<link rel="alternate" hreflang="{HREFLANG[l]}" href="{SITE}/{page_path(l, game)}">'
        for l in LANGS)
    return f"""<!DOCTYPE html>
<html lang="{HREFLANG[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | LotterySpeed</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/{path}">
{alternates}
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('fil', game)}">
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>"""


def header_html(lang, game=None):
    links = "".join(
        f'<a href="/{page_path(l, game)}" hreflang="{HREFLANG[l]}"'
        f'{" aria-current=\"true\"" if l == lang else ""}>{LANG_NAMES[l]}</a>'
        for l in LANGS)
    return (f'<header class="site"><a class="logo" href="/">Lottery<span>Speed</span></a>'
            f'<nav class="lang">{links}</nav></header>')


def footer_html(lang, source_url=None):
    t = T[lang]
    src = (f'<p><a href="{esc(source_url)}" rel="nofollow noopener">{esc(t["source"])}</a></p>'
           if source_url else "")
    return f"""<footer class="site">
<p><span class="age">18+</span>{esc(t["responsible"])}</p>
<p>{esc(t["official_prevails"])}</p>
{src}
<p>© LotterySpeed</p>
</footer>
</body>
</html>"""


PROVISIONAL_NOTE = {
    'fil': 'Mga numero mula sa live na TV draw, naghihintay ng opisyal na kumpirmasyon',
    'en': 'Numbers from the live TV draw, pending official confirmation',
    'es': 'Números del sorteo en directo por televisión, pendiente de confirmación oficial',
    'pt': 'Números do sorteio ao vivo na televisão, aguardando confirmação oficial',
    'fr': 'Numéros du tirage en direct à la télévision, en attente de confirmation officielle',
}


def provisional_html(lang, draw):
    """Plain note under live-read provisional numbers (TD 2026-12-26:
    publish live TV draw numbers first, no badge/highlight; official
    scrape confirms and clears provisional/source)."""
    if not draw.get("provisional"):
        return ""
    return f'<p class="meta">{esc(PROVISIONAL_NOTE[lang])}</p>'


def game_card(lang, game, latest, link=True):
    t = T[lang]
    nd_date, nd_time = next_draw(game, latest)
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(fmt_time(latest.get("time") or "21:00", lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>
{balls_html(latest)}{provisional_html(lang, latest)}
{jackpot_html(lang, latest)}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd_date, lang))} · {esc(fmt_time(nd_time, lang))} ({esc(t["manila_time"])})</p>
{btn}
</section>"""


def build_ph_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["ph_title"], t["ph_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["ph_h1"])}</h1><p class="lede">{esc(t["ph_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://www.pcso.gov.ph/searchlottoresult.aspx"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_FIL[game] if lang == "fil" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 no=latest["draw_no"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd_date, nd_time = next_draw(game, latest)
    if len(DRAW_DAYS[game]) == 7:
        draw_days = t["every_day"]
    else:
        draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    draw_times = ", ".join(fmt_time(x, lang) for x in DRAW_TIMES[game])
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td>{esc(fmt_time(h.get("time") or "21:00", lang))}</td>'
        f'<td>{esc(numbers_text(h))}</td>'
        f'<td class="num">{esc(h["jackpot"]) if h.get("jackpot") else "—"}</td>'
        f'<td class="num">{h["winners"]:,}</td></tr>'
        if h.get("winners") is not None else
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td>{esc(fmt_time(h.get("time") or "21:00", lang))}</td>'
        f'<td>{esc(numbers_text(h))}</td>'
        f'<td class="num">—</td><td class="num">—</td></tr>'
        for h in history)
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th>{esc(t["time"])}</th>'
                    f'<th>{esc(t["numbers"])}</th>'
                    f'<th class="num">{esc(t["jackpot"])}</th>'
                    f'<th class="num">{esc(t["winners"])}</th></tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["ph_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(fmt_time(latest.get("time") or "21:00", lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>',
        f'<section class="card">{balls_html(latest)}'
        f'{provisional_html(lang, latest)}{jackpot_html(lang, latest)}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd_date, lang))} · '
        f'{esc(fmt_time(nd_time, lang))} ({esc(t["manila_time"])}) · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(draw_times)}</p></section>',
        history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_ph_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_ph_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "ph", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "ph", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /ph/ pages only (homepage + sitemap are the
    integrator's shared files — not touched here)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_ph_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Philippines pages")


if __name__ == "__main__":
    main()
