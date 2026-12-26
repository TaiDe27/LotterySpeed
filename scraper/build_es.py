#!/usr/bin/env python3
"""Generate static Spain pages for lotteryspeed.com (site CLI).

build_es_files(data) returns {repo-relative path: content} for the
/es/ section only; homepage + sitemap are assembled by build_uk.py
(which imports this module). The site copy at
site/scraper/build_es.py adds a local CLI.

Languages (TD's rule): Spanish es-ES first choice at /es/...;
permanent second-choice en /es/en/..., pt /es/pt/..., fr /es/fr/...
(no duplicate Spanish). Every number rendered comes from scraper
JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _MADRID = ZoneInfo("Europe/Madrid")
except Exception:
    _MADRID = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["euromillones", "la-primitiva", "bonoloto", "el-gordo",
         "loteria-nacional"]
DRAW_DAYS = {"euromillones": [1, 4], "la-primitiva": [0, 3, 5],
             "bonoloto": [0, 1, 2, 3, 4, 5, 6], "el-gordo": [6],
             "loteria-nacional": [3, 5]}
LANGS = ["es", "en", "pt", "fr"]
HREFLANG = {"es": "es-ES", "en": "en", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"es": "Español", "en": "English",
              "pt": "Português", "fr": "Français"}

MONTHS = {
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
           "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
}
WEEKDAYS = {
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
}

# Spanish search terms lead the es titles; other languages mirror UK style.
GAME_TITLES = {
    "es": {
        "euromillones": "Resultados Euromillones — Combinación ganadora y El Millón",
        "la-primitiva": "Resultados La Primitiva — Combinación ganadora, complementario y reintegro",
        "bonoloto": "Bonoloto resultados — Combinación ganadora de hoy",
        "el-gordo": "Resultados El Gordo de la Primitiva — Combinación ganadora y clave",
        "loteria-nacional": "Resultados Lotería Nacional — Primer premio y reintegros",
    },
    "en": {g: None for g in GAMES},
    "pt": {g: None for g in GAMES},
    "fr": {g: None for g in GAMES},
}

T = {
    "es": {
        "es_title": "Resultados de Loterías y Apuestas — Euromillones, Primitiva, Bonoloto, El Gordo y Lotería Nacional",
        "es_desc": "Últimos resultados oficiales de Loterías y Apuestas del Estado: Euromillones, La Primitiva, Bonoloto, El Gordo de la Primitiva y Lotería Nacional. Combinaciones ganadoras, botes, premios e historial de sorteos.",
        "es_h1": "Resultados de lotería de España",
        "es_lede": "Combinaciones ganadoras de Loterías y Apuestas del Estado, publicadas rápidamente después de cada sorteo.",
        "results_word": "Resultados",
        "latest_draw": "Último sorteo", "draw_no": "Sorteo",
        "provisional": "Números del sorteo en directo por televisión, pendiente de confirmación oficial",
        "jackpot": "Bote", "top_prize": "Primer premio (por décimo)",
        "next_draw": "Próximo sorteo",
        "next_estimate": "Bote del próximo sorteo (estimación oficial)",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "eu_winners": "Ganadores en Europa",
        "prize_each": "Premio por ganador",
        "history": "Resultados anteriores", "date": "Fecha",
        "numbers": "Combinación ganadora", "view_results": "Ver resultados",
        "draw_days": "Días de sorteo",
        "source": "Fuente: Loterías y Apuestas del Estado (oficial)",
        "official_prevails": "Los resultados se reproducen desde el sitio oficial de Loterías y Apuestas del Estado (SELAE). En caso de discrepancia, prevalecen los resultados oficiales. Comprueba siempre tu boleto o décimo con el operador oficial antes de reclamar un premio.",
        "responsible": "Juega con responsabilidad. Los juegos de lotería son para mayores de 18 años. Ayuda e información: jugarbien.es. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game} del {date}: combinación ganadora {numbers}. Bote, reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Última combinación ganadora",
        "game_h1": "Resultados {game}",
        "millon": "El Millón", "joker": "Joker",
        "primer": "Primer premio", "segundo": "Segundo premio",
        "tercero": "Tercer premio", "cuarto": "Cuarto premio",
        "quinto": "Quinto premio", "reintegros": "Reintegros",
        "extracciones": "Extracciones", "cifras": "cifras",
        "every_day": "Todos los días",
    },
    "en": {
        "es_title": "Spain Lottery Results — Euromillones, La Primitiva, Bonoloto, El Gordo, Lotería Nacional",
        "es_desc": "Latest official Spanish lottery results from Loterías y Apuestas del Estado: Euromillones, La Primitiva, Bonoloto, El Gordo de la Primitiva and Lotería Nacional winning numbers, jackpots, prize breakdowns and draw history.",
        "es_h1": "Spain Lottery Results",
        "es_lede": "Winning numbers from Loterías y Apuestas del Estado, published fast after every draw.",
        "results_word": "Results",
        "latest_draw": "Latest draw", "draw_no": "Draw",
        "provisional": "Numbers from the live TV draw, pending official confirmation",
        "jackpot": "Jackpot", "top_prize": "First prize (per décimo)",
        "next_draw": "Next draw",
        "next_estimate": "Next jackpot (official estimate)",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners in Spain", "eu_winners": "Winners in Europe",
        "prize_each": "Prize per winner",
        "history": "Previous results", "date": "Date",
        "numbers": "Winning numbers", "view_results": "View results",
        "draw_days": "Draw days",
        "source": "Source: Loterías y Apuestas del Estado (official)",
        "official_prevails": "Results are reproduced from the official Loterías y Apuestas del Estado (SELAE) website. In case of any discrepancy, the official results prevail. Always check your ticket with the official operator before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. Help and information: jugarbien.es. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results for {date}: winning numbers {numbers}. Jackpot, prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "millon": "El Millón", "joker": "Joker",
        "primer": "First prize", "segundo": "Second prize",
        "tercero": "Third prize", "cuarto": "Fourth prize",
        "quinto": "Fifth prize", "reintegros": "Refunds (reintegros)",
        "extracciones": "Extractions", "cifras": "digits",
        "every_day": "Every day",
    },
    "pt": {
        "es_title": "Resultados da loteria de Espanha — Euromillones, La Primitiva, Bonoloto, El Gordo, Lotería Nacional",
        "es_desc": "Últimos resultados oficiais das loterias de Espanha (Loterías y Apuestas del Estado): Euromillones, La Primitiva, Bonoloto, El Gordo de la Primitiva e Lotería Nacional. Números vencedores, jackpots, prémios e histórico.",
        "es_h1": "Resultados da loteria de Espanha",
        "es_lede": "Números vencedores da Loterías y Apuestas del Estado, publicados rapidamente após cada sorteio.",
        "results_word": "Resultados",
        "latest_draw": "Último sorteio", "draw_no": "Sorteio",
        "provisional": "Números do sorteio ao vivo na televisão, aguardando confirmação oficial",
        "jackpot": "Jackpot", "top_prize": "Primeiro prémio (por décimo)",
        "next_draw": "Próximo sorteio",
        "next_estimate": "Próximo jackpot (estimativa oficial)",
        "prize_breakdown": "Repartição de prémios", "tier": "Categoria",
        "winners": "Vencedores em Espanha", "eu_winners": "Vencedores na Europa",
        "prize_each": "Prémio por vencedor",
        "history": "Resultados anteriores", "date": "Data",
        "numbers": "Números vencedores", "view_results": "Ver resultados",
        "draw_days": "Dias de sorteio",
        "source": "Fonte: Loterías y Apuestas del Estado (oficial)",
        "official_prevails": "Os resultados são reproduzidos do site oficial da Loterías y Apuestas del Estado (SELAE). Em caso de discrepância, prevalecem os resultados oficiais. Verifique sempre o seu bilhete junto do operador oficial antes de reclamar um prémio.",
        "responsible": "Jogue com responsabilidade. Os jogos de loteria são para maiores de 18 anos. Ajuda e informação: jugarbien.es. Este site apenas publica resultados — não vendemos bilhetes nem prevemos números vencedores.",
        "game_desc": "Últimos resultados do {game} de {date}: números vencedores {numbers}. Jackpot, repartição de prémios, próximo sorteio e resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números vencedores",
        "game_h1": "Resultados {game}",
        "millon": "El Millón", "joker": "Joker",
        "primer": "Primeiro prémio", "segundo": "Segundo prémio",
        "tercero": "Terceiro prémio", "cuarto": "Quarto prémio",
        "quinto": "Quinto prémio", "reintegros": "Reintegros",
        "extracciones": "Extrações", "cifras": "algarismos",
        "every_day": "Todos os dias",
    },
    "fr": {
        "es_title": "Résultats de la loterie espagnole — Euromillones, La Primitiva, Bonoloto, El Gordo, Lotería Nacional",
        "es_desc": "Derniers résultats officiels des loteries espagnoles (Loterías y Apuestas del Estado) : Euromillones, La Primitiva, Bonoloto, El Gordo de la Primitiva et Lotería Nacional. Numéros gagnants, jackpots, gains et historique des tirages.",
        "es_h1": "Résultats de la loterie espagnole",
        "es_lede": "Numéros gagnants de Loterías y Apuestas del Estado, publiés rapidement après chaque tirage.",
        "results_word": "Résultats",
        "latest_draw": "Dernier tirage", "draw_no": "Tirage",
        "provisional": "Numéros du tirage en direct à la télévision, en attente de confirmation officielle",
        "jackpot": "Jackpot", "top_prize": "Premier prix (par décimo)",
        "next_draw": "Prochain tirage",
        "next_estimate": "Prochain jackpot (estimation officielle)",
        "prize_breakdown": "Répartition des gains", "tier": "Catégorie",
        "winners": "Gagnants en Espagne", "eu_winners": "Gagnants en Europe",
        "prize_each": "Gain par gagnant",
        "history": "Résultats précédents", "date": "Date",
        "numbers": "Numéros gagnants", "view_results": "Voir les résultats",
        "draw_days": "Jours de tirage",
        "source": "Source : Loterías y Apuestas del Estado (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le site officiel de Loterías y Apuestas del Estado (SELAE). En cas de divergence, les résultats officiels prévalent. Vérifiez toujours votre ticket auprès de l'opérateur officiel avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Aide et informations : jugarbien.es. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game} du {date} : numéros gagnants {numbers}. Jackpot, répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "millon": "El Millón", "joker": "Joker",
        "primer": "Premier prix", "segundo": "Deuxième prix",
        "tercero": "Troisième prix", "cuarto": "Quatrième prix",
        "quinto": "Cinquième prix", "reintegros": "Remboursements (reintegros)",
        "extracciones": "Extractions", "cifras": "chiffres",
        "every_day": "Tous les jours",
    },
}

EXTRA_LABELS = {
    "es": ["Estrellas", "Complementario", "Reintegro", "Clave"],
    "en": ["Stars", "Complementario", "Reintegro", "Clave"],
    "pt": ["Estrelas", "Complementario", "Reintegro", "Clave"],
    "fr": ["Étoiles", "Complementario", "Reintegro", "Clave"],
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "es":
        return f"{WEEKDAYS[lang][d.weekday()]} {d.day} de {MONTHS[lang][d.month - 1]} de {d.year}"
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def madrid_today():
    return datetime.now(_MADRID).date()


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = madrid_today()
    start = max(today, latest_d + timedelta(days=1)) \
        if latest_d >= today else today
    d = start
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "es" else f"{lang}/"


def page_path(lang, game=None):
    base = f"es/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def page_paths():
    """All /es/ page paths (for sitemap assembly in build_uk)."""
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for game in GAMES:
            paths.append(page_path(lang, game))
    return paths


def extra_label(lang, label):
    idx = EXTRA_LABELS["es"].index(label) if label in EXTRA_LABELS["es"] else None
    return EXTRA_LABELS[lang][idx] if idx is not None else label


def balls_html(draw, lang):
    if draw.get("nacional"):
        nac = draw["nacional"]
        balls = "".join(f'<span class="ball">{c}</span>' for c in nac["primer"])
        return (f'<div class="balls">{balls}'
                f'<span class="ball-label">{esc(T[lang]["primer"])}</span></div>')
    rnd = draw["rounds"][0]
    balls = "".join(f'<span class="ball">{n}</span>' for n in rnd["main"])
    labels = draw.get("extra_labels") or (
        [draw["extra_label"]] * len(rnd["extra"]) if draw.get("extra_label") else [])
    for n, label in zip(rnd["extra"], labels):
        balls += (f'<span class="ball extra">{n}</span>'
                  f'<span class="ball-label">{esc(extra_label(lang, label))}</span>')
    return f'<div class="balls">{balls}</div>'


def numbers_text(draw):
    if draw.get("nacional"):
        nac = draw["nacional"]
        s = nac["primer"]
        if nac.get("segundo"):
            s += f' / {nac["segundo"]}'
        if nac.get("reintegros"):
            s += " R(" + ",".join(nac["reintegros"]) + ")"
        return s
    rnd = draw["rounds"][0]
    s = " ".join(map(str, rnd["main"]))
    if rnd["extra"]:
        labels = draw.get("extra_labels") or []
        parts = []
        for n, label in zip(rnd["extra"], labels):
            if label == "Complementario":
                parts.append(f"C({n})")
            elif label in ("Reintegro", "Clave"):
                parts.append(f"R({n})" if label == "Reintegro" else f"Clave {n}")
            else:
                parts.append(str(n))
        s += " + " + " ".join(parts) if draw["game"] == "euromillones" \
            else " " + " ".join(parts)
    if draw.get("millon"):
        s += f' · El Millón {draw["millon"]}'
    if draw.get("joker"):
        s += f' · Joker {draw["joker"]}'
    return s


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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('es', game)}">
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


def draw_label(lang, draw):
    t = T[lang]
    numero = draw.get("numero")
    anyo = draw.get("anyo")
    if numero and anyo:
        return f'{t["draw_no"]} {numero}/{anyo}'
    return f'{t["draw_no"]} {draw["draw_no"]}'


def provisional_html(lang, draw):
    """Plain note under live-read provisional numbers (TD 2026-12-26:
    no badge/highlight; just say these are TV live draw numbers,
    pending official confirmation)."""
    if not draw.get("provisional"):
        return ""
    return f'<p class="meta">{esc(T[lang]["provisional"])}</p>'


def game_card(lang, game, latest, link=True):
    t = T[lang]
    nd = next_draw_date(game, latest)
    jackpot_label = t["top_prize"] if game == "loteria-nacional" else t["jackpot"]
    jackpot = (f'<p class="jackpot">{esc(jackpot_label)}: {esc(latest["jackpot"])}</p>'
               if latest.get("jackpot") else "")
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(draw_label(lang, latest))}</p>
{balls_html(latest, lang)}
{provisional_html(lang, latest)}
{jackpot}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_es_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["es_title"], t["es_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["es_h1"])}</h1><p class="lede">{esc(t["es_lede"])}</p>',
        cards,
        "</main>",
        footer_html(lang, "https://www.loteriasyapuestas.es/es/resultados"),
    ])


def nacional_html(lang, latest):
    t = T[lang]
    nac = latest["nacional"]
    rows = []
    for key, label in (("primer", "primer"), ("segundo", "segundo")):
        if nac.get(key):
            rows.append(f'<tr><td>{esc(t[label])}</td><td class="num">{esc(nac[key])}</td></tr>')
    for key, label in (("terceros", "tercero"), ("cuartos", "cuarto"),
                       ("quintos", "quinto")):
        for v in nac.get(key) or []:
            rows.append(f'<tr><td>{esc(t[label])}</td><td class="num">{esc(v)}</td></tr>')
    for key, width in (("extracciones_4", 4), ("extracciones_3", 3),
                       ("extracciones_2", 2)):
        vals = nac.get(key) or []
        if vals:
            rows.append(
                f'<tr><td>{esc(t["extracciones"])} {width} {esc(t["cifras"])}</td>'
                f'<td class="num">{esc(" · ".join(vals))}</td></tr>')
    if nac.get("reintegros"):
        rows.append(f'<tr><td>{esc(t["reintegros"])}</td>'
                    f'<td class="num">{esc(" · ".join(nac["reintegros"]))}</td></tr>')
    name = (f'<p class="meta">{esc(latest["draw_name"])}</p>'
            if latest.get("draw_name") else "")
    return (name + '<div class="table-wrap"><table><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES[lang].get(game) or \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest)
    if len(DRAW_DAYS[game]) == 7:
        draw_days = t["every_day"]
    else:
        draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    jackpot_label = t["top_prize"] if game == "loteria-nacional" else t["jackpot"]
    jackpot = (f'<p class="jackpot">{esc(jackpot_label)}: {esc(latest["jackpot"])}</p>'
               if latest.get("jackpot") else "")
    promo = (f'<p class="meta">{esc(t["next_estimate"])}: {esc(latest["next_jackpot"])}</p>'
             if latest.get("next_jackpot") else "")
    extras = ""
    if latest.get("millon"):
        extras += f'<p class="meta">{esc(t["millon"])}: <strong>{esc(latest["millon"])}</strong></p>'
    if latest.get("joker"):
        extras += f'<p class="meta">{esc(t["joker"])}: <strong>{esc(latest["joker"])}</strong></p>'

    prize_html = ""
    if latest.get("prize_breakdown") and game != "loteria-nacional":
        has_eu = any("eu_winners" in r for r in latest["prize_breakdown"])
        head = f'<th>{esc(t["tier"])}</th><th class="num">{esc(t["winners"])}</th>'
        if has_eu:
            head += f'<th class="num">{esc(t["eu_winners"])}</th>'
        head += f'<th class="num">{esc(t["prize_each"])}</th>'
        rows = []
        sep = "," if lang == "en" else "."
        def num(n):
            return f"{n:,}".replace(",", sep)
        for r in latest["prize_breakdown"]:
            cells = f'<td>{esc(r["tier"])}</td><td class="num">{num(r["winners"])}</td>'
            if has_eu:
                cells += f'<td class="num">{num(r.get("eu_winners", 0))}</td>'
            cells += f'<td class="num">{esc(r["prize_per_winner"])}</td>'
            rows.append(f"<tr>{cells}</tr>")
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2><div class="table-wrap">'
                      f'<table><thead><tr>{head}</tr></thead>'
                      f'<tbody>{"".join(rows)}</tbody></table></div>')

    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td class="num">{esc(draw_label(lang, h).split(" ", 1)[-1])}</td>'
        f'<td>{esc(numbers_text({**h, "game": game}))}</td></tr>'
        for h in history)
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th class="num">{esc(t["draw_no"])}</th>'
                    f'<th>{esc(t["numbers"])}</th></tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')

    nacional = nacional_html(lang, latest) if game == "loteria-nacional" else ""
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["es_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(draw_label(lang, latest))}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{jackpot}{extras}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)}</p>{promo}</section>',
        nacional,
        prize_html,
        history_html,
        "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_es_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_es_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files


def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "es", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "es", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /es/ pages, then homepage + sitemap via build_uk
    (which includes Spain when data/es exists)."""
    import os as _os
    root = _os.path.normpath(_os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_es_files(data)
    for path, content in files.items():
        full = _os.path.join(root, path)
        _os.makedirs(_os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Spain pages")
    import build_uk
    build_uk.main()


if __name__ == "__main__":
    main()
