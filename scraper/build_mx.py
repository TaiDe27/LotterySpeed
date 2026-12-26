#!/usr/bin/env python3
"""Generate static Mexico pages for lotteryspeed.com (site CLI).

build_mx_files(data) returns {repo-relative path: content} for the
/mx/ section only; homepage + sitemap are assembled by build_uk.py
(which imports this module). The site copy at
site/scraper/build_mx.py adds a local CLI.

Languages (TD's rule): Spanish es-MX first choice at /mx/...;
permanent second-choice en /mx/en/..., pt /mx/pt/..., fr /mx/fr/...
(no duplicate Spanish). Every number rendered comes from scraper
JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _MEXICO = ZoneInfo("America/Mexico_City")
except Exception:
    _MEXICO = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["melate", "melate-retro", "chispazo", "tris",
         "sorteo-mayor", "sorteo-superior", "sorteo-zodiaco",
         "sorteo-especial"]
DRAW_DAYS = {"melate": [2, 4, 6], "melate-retro": [1, 5],
             "chispazo": [0, 1, 2, 3, 4, 5, 6],
             "tris": [0, 1, 2, 3, 4, 5, 6],
             "sorteo-mayor": [1], "sorteo-superior": [4],
             "sorteo-zodiaco": [6], "sorteo-especial": []}
DRAW_TIMES = {"melate": "21:00", "melate-retro": "21:00",
              "chispazo": "15:00 y 21:00",
              "tris": "13:00, 15:00, 17:00, 19:00 y 21:00",
              "sorteo-mayor": "20:00", "sorteo-superior": "20:00",
              "sorteo-zodiaco": "20:00", "sorteo-especial": "20:00"}
LANGS = ["es", "en", "pt", "fr"]
HREFLANG = {"es": "es-MX", "en": "en", "pt": "pt", "fr": "fr"}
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

# Mexican Spanish search terms lead the es titles.
GAME_TITLES = {
    "es": {
        "melate": "Resultados Melate — Números ganadores, Revancha y Revanchita",
        "melate-retro": "Resultados Melate Retro — Números ganadores de hoy",
        "chispazo": "Resultados Chispazo — Números ganadores de las Tres y Clásico",
        "tris": "Tris resultados — Números ganadores de hoy, los 5 sorteos",
        "sorteo-mayor": "Resultados Sorteo Mayor — Billete ganador y terminación",
        "sorteo-superior": "Resultados Sorteo Superior — Billete ganador y terminación",
        "sorteo-zodiaco": "Resultados Sorteo Zodiaco — Billete ganador y signo",
        "sorteo-especial": "Resultados Sorteo Especial — Billete ganador y terminación",
    },
    "en": {g: None for g in GAMES},
    "pt": {g: None for g in GAMES},
    "fr": {g: None for g in GAMES},
}

T = {
    "es": {
        "mx_title": "Resultados de Lotería Nacional — Melate, Tris, Chispazo, Sorteo Mayor y más",
        "mx_desc": "Últimos resultados oficiales de Lotería Nacional de México: Melate, Revancha, Revanchita, Melate Retro, Chispazo, Tris, Sorteo Mayor, Superior, Zodiaco y Especial. Números ganadores, bolsas acumuladas e historial.",
        "mx_h1": "Resultados de lotería de México",
        "mx_lede": "Números ganadores de Lotería Nacional, publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados",
        "latest_draw": "Último sorteo", "draw_no": "Sorteo",
        "provisional": "Números del sorteo en directo por televisión, pendiente de confirmación oficial",
        "jackpot": "Bolsa acumulada total", "bolsa": "Bolsa acumulada",
        "next_draw": "Próximo sorteo", "draw_days": "Días de sorteo",
        "history": "Resultados anteriores", "date": "Fecha",
        "numbers": "Números ganadores", "view_results": "Ver resultados",
        "source": "Fuente: Lotería Nacional (oficial)",
        "official_prevails": "Los resultados se reproducen desde el sitio oficial de Lotería Nacional (loterianacional.gob.mx). En caso de discrepancia, prevalecen los resultados oficiales. Verifica siempre tu boleto o cachito con el operador oficial antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game} del {date}: números ganadores {numbers}. Bolsa acumulada, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "adicional": "Adicional", "billete": "Billete ganador",
        "terminacion": "Terminación", "signo": "Signo",
        "every_day": "Todos los días", "monthly": "Una vez al mes",
        "millones": "millones",
    },
    "en": {
        "mx_title": "Mexico Lottery Results — Melate, Tris, Chispazo, Sorteo Mayor and more",
        "mx_desc": "Latest official Mexico lottery results from Lotería Nacional: Melate, Revancha, Revanchita, Melate Retro, Chispazo, Tris, Sorteo Mayor, Superior, Zodiaco and Especial winning numbers, jackpots and draw history.",
        "mx_h1": "Mexico Lottery Results",
        "mx_lede": "Winning numbers from Lotería Nacional, published fast after every draw.",
        "results_word": "Results",
        "latest_draw": "Latest draw", "draw_no": "Draw",
        "provisional": "Numbers from the live TV draw, pending official confirmation",
        "jackpot": "Total accumulated jackpot", "bolsa": "Accumulated jackpot",
        "next_draw": "Next draw", "draw_days": "Draw days",
        "history": "Previous results", "date": "Date",
        "numbers": "Winning numbers", "view_results": "View results",
        "source": "Source: Lotería Nacional (official)",
        "official_prevails": "Results are reproduced from the official Lotería Nacional website (loterianacional.gob.mx). In case of any discrepancy, the official results prevail. Always check your ticket with the official operator before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results for {date}: winning numbers {numbers}. Jackpot, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "adicional": "Additional number", "billete": "Winning ticket",
        "terminacion": "Last digit (terminación)", "signo": "Sign",
        "every_day": "Every day", "monthly": "Once a month",
        "millones": "million",
    },
    "pt": {
        "mx_title": "Resultados da loteria do México — Melate, Tris, Chispazo, Sorteo Mayor e mais",
        "mx_desc": "Últimos resultados oficiais da Lotería Nacional do México: Melate, Revancha, Revanchita, Melate Retro, Chispazo, Tris, Sorteo Mayor, Superior, Zodiaco e Especial. Números vencedores, jackpots e histórico.",
        "mx_h1": "Resultados da loteria do México",
        "mx_lede": "Números vencedores da Lotería Nacional, publicados rapidamente após cada sorteio.",
        "results_word": "Resultados",
        "latest_draw": "Último sorteio", "draw_no": "Sorteio",
        "provisional": "Números do sorteio ao vivo na televisão, aguardando confirmação oficial",
        "jackpot": "Jackpot acumulado total", "bolsa": "Jackpot acumulado",
        "next_draw": "Próximo sorteio", "draw_days": "Dias de sorteio",
        "history": "Resultados anteriores", "date": "Data",
        "numbers": "Números vencedores", "view_results": "Ver resultados",
        "source": "Fonte: Lotería Nacional (oficial)",
        "official_prevails": "Os resultados são reproduzidos do site oficial da Lotería Nacional (loterianacional.gob.mx). Em caso de discrepância, prevalecem os resultados oficiais. Verifique sempre o seu bilhete junto do operador oficial antes de reclamar um prémio.",
        "responsible": "Jogue com responsabilidade. Os jogos de loteria são para maiores de 18 anos. Este site apenas publica resultados — não vendemos bilhetes nem prevemos números vencedores.",
        "game_desc": "Últimos resultados do {game} de {date}: números vencedores {numbers}. Jackpot, próximo sorteio e resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números vencedores",
        "game_h1": "Resultados {game}",
        "adicional": "Número adicional", "billete": "Bilhete vencedor",
        "terminacion": "Último algarismo (terminación)", "signo": "Signo",
        "every_day": "Todos os dias", "monthly": "Uma vez por mês",
        "millones": "milhões",
    },
    "fr": {
        "mx_title": "Résultats de la loterie mexicaine — Melate, Tris, Chispazo, Sorteo Mayor et plus",
        "mx_desc": "Derniers résultats officiels de la Lotería Nacional du Mexique : Melate, Revancha, Revanchita, Melate Retro, Chispazo, Tris, Sorteo Mayor, Superior, Zodiaco et Especial. Numéros gagnants, jackpots et historique.",
        "mx_h1": "Résultats de la loterie mexicaine",
        "mx_lede": "Numéros gagnants de la Lotería Nacional, publiés rapidement après chaque tirage.",
        "results_word": "Résultats",
        "latest_draw": "Dernier tirage", "draw_no": "Tirage",
        "provisional": "Numéros du tirage en direct à la télévision, en attente de confirmation officielle",
        "jackpot": "Jackpot cumulé total", "bolsa": "Jackpot cumulé",
        "next_draw": "Prochain tirage", "draw_days": "Jours de tirage",
        "history": "Résultats précédents", "date": "Date",
        "numbers": "Numéros gagnants", "view_results": "Voir les résultats",
        "source": "Source : Lotería Nacional (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le site officiel de la Lotería Nacional (loterianacional.gob.mx). En cas de divergence, les résultats officiels prévalent. Vérifiez toujours votre ticket auprès de l'opérateur officiel avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game} du {date} : numéros gagnants {numbers}. Jackpot, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "adicional": "Numéro supplémentaire", "billete": "Ticket gagnant",
        "terminacion": "Dernier chiffre (terminación)", "signo": "Signe",
        "every_day": "Tous les jours", "monthly": "Une fois par mois",
        "millones": "millions",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "es":
        return f"{WEEKDAYS[lang][d.weekday()]} {d.day} de {MONTHS[lang][d.month - 1]} de {d.year}"
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def mexico_today():
    return datetime.now(_MEXICO).date()


def next_draw_date(game, latest):
    if not DRAW_DAYS[game]:
        return None
    latest_d = date.fromisoformat(latest["date"])
    today = mexico_today()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "es" else f"{lang}/"


def page_path(lang, game=None):
    base = f"mx/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def page_paths():
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for game in GAMES:
            paths.append(page_path(lang, game))
    return paths


def balls_html(draw, lang):
    t = T[lang]
    out = []
    for rnd in draw["rounds"]:
        label = rnd.get("label")
        if label:
            meta = label
            if rnd.get("time"):
                meta += f' · {rnd["time"]}'
            if rnd.get("draw_no"):
                meta += f' · {t["draw_no"]} {rnd["draw_no"]}'
            out.append(f'<div class="round-label">{esc(meta)}</div>')
        balls = "".join(f'<span class="ball">{n}</span>' for n in rnd["main"])
        for n in rnd["extra"]:
            balls += (f'<span class="ball extra">{n}</span>'
                      f'<span class="ball-label">{esc(t["adicional"])}</span>')
        out.append(f'<div class="balls">{balls}</div>')
        if rnd.get("bolsa_millones") is not None:
            out.append(f'<p class="meta">{esc(t["bolsa"])}: '
                       f'${rnd["bolsa_millones"]:g} {esc(t["millones"])}</p>')
    if draw.get("billete"):
        extra = f'{t["terminacion"]}: {draw["terminacion"]}'
        if draw.get("signo"):
            extra += f' · {t["signo"]}: {draw["signo"]}'
        out.append(f'<p class="meta">{esc(t["billete"])} {esc(draw["billete"])}'
                   f' · {esc(extra)}</p>')
    return "\n".join(out)


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        if rnd.get("digits"):
            s = rnd["digits"]
        else:
            s = " ".join(f"{n:02d}" for n in rnd["main"])
            if rnd["extra"]:
                s += "-" + " ".join(f"{n:02d}" for n in rnd["extra"])
        if rnd.get("label"):
            s = f'{rnd["label"]}: {s}'
        parts.append(s)
    text = " · ".join(parts)
    if draw.get("signo"):
        text += f' · {draw["signo"]}'
    return text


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
    jackpot = (f'<p class="jackpot">{esc(t["jackpot"])}: {esc(latest["jackpot"])}</p>'
               if latest.get("jackpot") else "")
    next_html = (f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>'
                 if nd else f'<p class="meta">{esc(t["monthly"])}</p>')
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>
{balls_html(latest, lang)}
{provisional_html(lang, latest)}
{jackpot}
{next_html}
{btn}
</section>"""


def build_mx_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["mx_title"], t["mx_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["mx_h1"])}</h1><p class="lede">{esc(t["mx_lede"])}</p>',
        cards,
        "</main>",
        footer_html(lang, "https://www.loterianacional.gob.mx/Home/Resultados"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES[lang].get(game) or \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest)
    if not DRAW_DAYS[game]:
        draw_days = t["monthly"]
    elif len(DRAW_DAYS[game]) == 7:
        draw_days = t["every_day"]
    else:
        draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    jackpot = (f'<p class="jackpot">{esc(t["jackpot"])}: {esc(latest["jackpot"])}</p>'
               if latest.get("jackpot") else "")
    next_html = (f'{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
                 if nd else "")
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td class="num">{h["draw_no"]}</td>'
        f'<td>{esc(numbers_text(h))}</td></tr>'
        for h in history)
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th class="num">{esc(t["draw_no"])}</th>'
                    f'<th>{esc(t["numbers"])}</th></tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["mx_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{jackpot}'
        f'<p class="meta">{next_html}'
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(DRAW_TIMES[game])} '
        f'(hora del centro de México)</p></section>',
        history_html,
        "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_mx_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_mx_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files


def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "mx", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "mx", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /mx/ pages, then homepage + sitemap via build_uk."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_mx_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Mexico pages")
    import build_uk
    build_uk.main()


if __name__ == "__main__":
    main()
