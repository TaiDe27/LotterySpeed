#!/usr/bin/env python3
"""Generate static UK pages for lotteryspeed.com from data/uk/*.json.

Languages (TD's rule): en-GB first choice at /uk/...; permanent
second-choice es /uk/es/..., pt /uk/pt/..., fr /uk/fr/...
Also regenerates the global homepage, sitemap.xml and robots.txt.
Every number rendered comes from the scraper JSON — nothing invented.
"""
import html
import json
import os
from datetime import date, timedelta

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SITE = "https://lotteryspeed.com"

try:
    import build_es
except ImportError:  # Spain section not present
    build_es = None
try:
    import build_mx
except ImportError:  # Mexico section not present
    build_mx = None
try:
    import build_br
except ImportError:  # Brazil section not present
    build_br = None
try:
    import build_fr
except ImportError:  # France section not present
    build_fr = None
try:
    import build_de
except ImportError:  # Germany section not present
    build_de = None
try:
    import build_it
except ImportError:  # Italy section not present
    build_it = None
try:
    import build_jp
except ImportError:  # Japan section not present
    build_jp = None
try:
    import build_vn
except ImportError:  # Vietnam section not present
    build_vn = None
try:
    import build_th
except ImportError:  # Thailand section not present
    build_th = None
try:
    import build_tr
except ImportError:  # Turkey section not present
    build_tr = None
try:
    import build_ph
except ImportError:  # Philippines section not present
    build_ph = None
try:
    import build_in
except ImportError:  # India section not present
    build_in = None
try:
    import build_ng
except ImportError:  # Nigeria section not present
    build_ng = None
GAMES = ["lotto", "euromillions", "set-for-life", "thunderball"]
DRAW_DAYS = {"lotto": [2, 5], "euromillions": [1, 4],
             "set-for-life": [0, 3], "thunderball": [1, 2, 4, 5]}
LANGS = ["en", "es", "pt", "fr"]
HREFLANG = {"en": "en-GB", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"en": "English", "es": "Español", "pt": "Português", "fr": "Français"}

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
           "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
}
WEEKDAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
}

T = {
    "en": {
        "uk_title": "UK Lottery Results — Lotto, EuroMillions, Set For Life, Thunderball",
        "uk_desc": "Latest UK National Lottery results: Lotto, EuroMillions, Set For Life and Thunderball winning numbers, jackpots, prize breakdowns and draw history, updated after every draw.",
        "uk_h1": "UK Lottery Results",
        "uk_lede": "Latest winning numbers from The National Lottery, published fast after every draw.",
        "results_word": "Results",
        "latest_draw": "Latest draw", "draw_no": "Draw", "round": "Round",
        "jackpot": "Jackpot", "top_prize": "Top prize",
        "next_draw": "Next draw", "next_estimate": "Next jackpot (official estimate)",
        "prize_breakdown": "Prize breakdown", "tier": "Match", "winners": "Winners",
        "uk_winners": "UK winners", "prize_each": "Prize per winner",
        "prize_fund": "Prize fund", "history": "Previous results", "date": "Date",
        "numbers": "Winning numbers", "view_results": "View results",
        "draw_days": "Draw days", "source": "Source: The National Lottery (official)",
        "official_prevails": "Results are reproduced from the official National Lottery website. In case of any discrepancy, the official results prevail. Always check your ticket with the official operator before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. Help and advice: BeGambleAware.org. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results for {date}: winning numbers {numbers}. Jackpot, prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "match_word": "Match", "game_h1": "{game} Results",
        "provisional": "Numbers from the live TV draw, pending official confirmation",
    },
    "es": {
        "uk_title": "Resultados de la lotería del Reino Unido — Lotto, EuroMillions, Set For Life, Thunderball",
        "uk_desc": "Últimos resultados de la Lotería Nacional del Reino Unido: números ganadores de Lotto, EuroMillions, Set For Life y Thunderball, botes, reparto de premios e historial de sorteos.",
        "uk_h1": "Resultados de la lotería del Reino Unido",
        "uk_lede": "Últimos números ganadores de The National Lottery, publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados",
        "latest_draw": "Último sorteo", "draw_no": "Sorteo", "round": "Ronda",
        "jackpot": "Bote", "top_prize": "Premio mayor",
        "next_draw": "Próximo sorteo", "next_estimate": "Próximo bote (estimación oficial)",
        "prize_breakdown": "Reparto de premios", "tier": "Aciertos", "winners": "Ganadores",
        "uk_winners": "Ganadores en el Reino Unido", "prize_each": "Premio por ganador",
        "prize_fund": "Fondo de premios", "history": "Resultados anteriores", "date": "Fecha",
        "numbers": "Números ganadores", "view_results": "Ver resultados",
        "draw_days": "Días de sorteo", "source": "Fuente: The National Lottery (oficial)",
        "official_prevails": "Los resultados se reproducen desde el sitio oficial de The National Lottery. En caso de discrepancia, prevalecen los resultados oficiales. Comprueba siempre tu boleto con el operador oficial antes de reclamar un premio.",
        "responsible": "Juega con responsabilidad. Los juegos de lotería son para mayores de 18 años. Ayuda y consejos: BeGambleAware.org. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game} del {date}: números ganadores {numbers}. Bote, reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados de {game} — Últimos números ganadores",
        "match_word": "Aciertos", "game_h1": "Resultados de {game}",
        "provisional": "Números del sorteo en directo por televisión, pendiente de confirmación oficial",
    },
    "pt": {
        "uk_title": "Resultados da loteria do Reino Unido — Lotto, EuroMillions, Set For Life, Thunderball",
        "uk_desc": "Últimos resultados da Loteria Nacional do Reino Unido: números vencedores do Lotto, EuroMillions, Set For Life e Thunderball, jackpots, repartição de prémios e histórico de sorteios.",
        "uk_h1": "Resultados da loteria do Reino Unido",
        "uk_lede": "Últimos números vencedores da The National Lottery, publicados rapidamente após cada sorteio.",
        "results_word": "Resultados",
        "latest_draw": "Último sorteio", "draw_no": "Sorteio", "round": "Ronda",
        "jackpot": "Jackpot", "top_prize": "Prémio máximo",
        "next_draw": "Próximo sorteio", "next_estimate": "Próximo jackpot (estimativa oficial)",
        "prize_breakdown": "Repartição de prémios", "tier": "Acertos", "winners": "Vencedores",
        "uk_winners": "Vencedores no Reino Unido", "prize_each": "Prémio por vencedor",
        "prize_fund": "Fundo de prémios", "history": "Resultados anteriores", "date": "Data",
        "numbers": "Números vencedores", "view_results": "Ver resultados",
        "draw_days": "Dias de sorteio", "source": "Fonte: The National Lottery (oficial)",
        "official_prevails": "Os resultados são reproduzidos do site oficial da The National Lottery. Em caso de discrepância, prevalecem os resultados oficiais. Verifique sempre o seu bilhete junto do operador oficial antes de reclamar um prémio.",
        "responsible": "Jogue com responsabilidade. Os jogos de loteria são para maiores de 18 anos. Ajuda e aconselhamento: BeGambleAware.org. Este site apenas publica resultados — não vendemos bilhetes nem prevemos números vencedores.",
        "game_desc": "Últimos resultados do {game} de {date}: números vencedores {numbers}. Jackpot, repartição de prémios, próximo sorteio e resultados anteriores.",
        "game_title": "Resultados do {game} — Últimos números vencedores",
        "match_word": "Acertos", "game_h1": "Resultados do {game}",
        "provisional": "Números do sorteio ao vivo na televisão, aguardando confirmação oficial",
    },
    "fr": {
        "uk_title": "Résultats de la loterie britannique — Lotto, EuroMillions, Set For Life, Thunderball",
        "uk_desc": "Derniers résultats de la Loterie nationale britannique : numéros gagnants Lotto, EuroMillions, Set For Life et Thunderball, jackpots, répartition des gains et historique des tirages.",
        "uk_h1": "Résultats de la loterie britannique",
        "uk_lede": "Derniers numéros gagnants de The National Lottery, publiés rapidement après chaque tirage.",
        "results_word": "Résultats",
        "latest_draw": "Dernier tirage", "draw_no": "Tirage", "round": "Manche",
        "jackpot": "Jackpot", "top_prize": "Gain maximum",
        "next_draw": "Prochain tirage", "next_estimate": "Prochain jackpot (estimation officielle)",
        "prize_breakdown": "Répartition des gains", "tier": "Bons numéros", "winners": "Gagnants",
        "uk_winners": "Gagnants au Royaume-Uni", "prize_each": "Gain par gagnant",
        "prize_fund": "Fonds de gains", "history": "Résultats précédents", "date": "Date",
        "numbers": "Numéros gagnants", "view_results": "Voir les résultats",
        "draw_days": "Jours de tirage", "source": "Source : The National Lottery (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le site officiel de The National Lottery. En cas de divergence, les résultats officiels prévalent. Vérifiez toujours votre ticket auprès de l'opérateur officiel avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Aide et conseils : BeGambleAware.org. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game} du {date} : numéros gagnants {numbers}. Jackpot, répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "match_word": "Bons numéros", "game_h1": "Résultats {game}",
        "provisional": "Numéros du tirage en direct à la télévision, en attente de confirmation officielle",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def next_draw_date(game, latest_iso):
    latest = date.fromisoformat(latest_iso)
    start = max(date.today(), latest + timedelta(days=1)) \
        if latest >= date.today() else date.today()
    d = start
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "en" else f"{lang}/"


def page_path(lang, game=None):
    base = f"uk/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def balls_html(draw, lang):
    t = T[lang]
    out = []
    multi = len(draw["rounds"]) > 1
    for i, rnd in enumerate(draw["rounds"], 1):
        if multi:
            out.append(f'<div class="round-label">{esc(t["round"])} {i}</div>')
        balls = "".join(f'<span class="ball">{n}</span>' for n in rnd["main"])
        if rnd["extra"]:
            balls += "".join(f'<span class="ball extra">{n}</span>' for n in rnd["extra"])
            if draw.get("extra_label"):
                balls += f'<span class="ball-label">{esc(draw["extra_label"])}</span>'
        out.append(f'<div class="balls">{balls}</div>')
    return "\n".join(out)


def provisional_html(lang, draw):
    """Plain note under live-read provisional numbers (TD 2026-12-26:
    no badge/highlight - just say TV live draw, pending official
    confirmation; removed automatically once official scrape matches)."""
    if not draw.get("provisional"):
        return ""
    return f'<p class="meta">{esc(T[lang]["provisional"])}</p>'


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        s = " ".join(map(str, rnd["main"]))
        if rnd["extra"]:
            s += " + " + " ".join(map(str, rnd["extra"]))
        parts.append(s)
    return " | ".join(parts)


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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('en', game)}">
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


def write_page(path, content):
    full = os.path.join(ROOT, path, "index.html") if path else os.path.join(ROOT, "index.html")
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def load(game):
    with open(os.path.join(ROOT, "data", "uk", f"{game}.json"), encoding="utf-8") as f:
        latest = json.load(f)
    with open(os.path.join(ROOT, "data", "uk", f"{game}-history.json"), encoding="utf-8") as f:
        history = json.load(f)
    return latest, history


def game_card(lang, game, latest, link=True):
    t = T[lang]
    nd = next_draw_date(game, latest["date"])
    jackpot_label = t["jackpot"] if game in ("lotto", "euromillions") else t["top_prize"]
    jackpot = (f'<p class="jackpot">{esc(jackpot_label)}: {esc(latest["jackpot"])}</p>'
               if latest.get("jackpot") else "")
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>
{balls_html(latest, lang)}
{provisional_html(lang, latest)}
{jackpot}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_uk_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["uk_title"], t["uk_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["uk_h1"])}</h1><p class="lede">{esc(t["uk_lede"])}</p>',
        cards,
        "</main>",
        footer_html(lang, "https://www.national-lottery.co.uk/results"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest["date"])
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    jackpot_label = t["jackpot"] if game in ("lotto", "euromillions") else t["top_prize"]
    jackpot = (f'<p class="jackpot">{esc(jackpot_label)}: {esc(latest["jackpot"])}</p>'
               if latest.get("jackpot") else "")
    promo = (f'<p class="meta">{esc(t["next_estimate"])}: {esc(latest["next_draw_promo"])}</p>'
             if latest.get("next_draw_promo") else "")

    prize_html = ""
    if latest.get("prize_breakdown"):
        has_uk = any("uk_winners" in r for r in latest["prize_breakdown"])
        has_fund = any("prize_fund" in r for r in latest["prize_breakdown"])
        head = f'<th>{esc(t["tier"])}</th><th class="num">{esc(t["winners"])}</th>'
        if has_uk:
            head += f'<th class="num">{esc(t["uk_winners"])}</th>'
        head += f'<th class="num">{esc(t["prize_each"])}</th>'
        if has_fund:
            head += f'<th class="num">{esc(t["prize_fund"])}</th>'
        rows = []
        for r in latest["prize_breakdown"]:
            tier = r["tier"].replace("Match", t["match_word"], 1)
            cells = f'<td>{esc(tier)}</td><td class="num">{r["winners"]:,}</td>'
            if has_uk:
                cells += f'<td class="num">{r.get("uk_winners", 0):,}</td>'
            cells += f'<td class="num">{esc(r["prize_per_winner"])}</td>'
            if has_fund:
                cells += f'<td class="num">{esc(r.get("prize_fund", ""))}</td>'
            rows.append(f"<tr>{cells}</tr>")
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2><div class="table-wrap">'
                      f'<table><thead><tr>{head}</tr></thead>'
                      f'<tbody>{"".join(rows)}</tbody></table></div>')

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
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["uk_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>',
        f'<section class="card">{balls_html(latest, lang)}'
        f'{provisional_html(lang, latest)}{jackpot}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)}</p>{promo}</section>',
        prize_html,
        history_html,
        "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


COUNTRIES_SOON = []  # all 14 planned countries are live

# (code, builder module, homepage English label, country card name,
#  country card game line) for sections added after Brazil.
EXTRA_SECTIONS = [
    ("fr", build_fr, "France", "France",
     "Loto · EuroMillions · EuroDreams · Keno"),
    ("de", build_de, "Germany", "Deutschland",
     "LOTTO 6aus49 · Eurojackpot · GlücksSpirale · KENO"),
    ("it", build_it, "Italy", "Italia",
     "SuperEnalotto · Lotto · 10eLotto · MillionDay · Eurojackpot"),
    ("jp", build_jp, "Japan", "日本",
     "ロト7 · ロト6 · ミニロト · ビンゴ5 · ナンバーズ"),
    ("vn", build_vn, "Vietnam", "Việt Nam",
     "Mega 6/45 · Power 6/55 · Lotto 5/35 · Max 3D · Keno"),
    ("th", build_th, "Thailand", "Thailand",
     "สลากกินแบ่งรัฐบาล · Government Lottery"),
    ("tr", build_tr, "Türkiye", "Türkiye",
     "Çılgın Sayısal Loto · Süper Loto · Şans Topu · On Numara"),
    ("ph", build_ph, "Philippines", "Pilipinas",
     "Ultra Lotto 6/58 · Grand Lotto 6/55 · Super Lotto 6/49 · "
     "Mega Lotto 6/45 · 2D/3D Lotto"),
    ("in", build_in, "India", "भारत",
     "Kerala Lottery · Bhagyathara · Karunya · Samrudhi"),
    ("ng", build_ng, "Nigeria", "Nigeria",
     "Diamond · Peoples · Bingo · Gold · 06 · Jackpot"),
]


def build_homepage(data, es_data=None, mx_data=None, br_data=None,
                   fr_data=None, de_data=None, it_data=None,
                   jp_data=None, vn_data=None, th_data=None,
                   tr_data=None, ph_data=None, in_data=None,
                   ng_data=None):
    cards = "\n".join(game_card("en", g, data[g][0]) for g in GAMES)
    es_cards = ""
    if es_data and build_es:
        es_cards = ('<h2>Latest Spain results</h2>\n' + "\n".join(
            build_es.game_card("en", g, es_data[g][0]) for g in build_es.GAMES))
    mx_cards = ""
    if mx_data and build_mx:
        mx_cards = ('<h2>Latest Mexico results</h2>\n' + "\n".join(
            build_mx.game_card("en", g, mx_data[g][0]) for g in build_mx.GAMES))
    br_cards = ""
    if br_data and build_br:
        br_cards = ('<h2>Latest Brazil results</h2>\n' + "\n".join(
            build_br.game_card("en", g, br_data[g][0]) for g in build_br.GAMES))
    extra_data = {"fr": fr_data, "de": de_data, "it": it_data,
                  "jp": jp_data, "vn": vn_data, "th": th_data,
                  "tr": tr_data, "ph": ph_data, "in": in_data,
                  "ng": ng_data}
    extra_cards = ""
    for code, module, label, _name, _line in EXTRA_SECTIONS:
        section_data = extra_data[code]
        if section_data and module:
            extra_cards += (f'<h2>Latest {label} results</h2>\n'
                            + "\n".join(
                                module.game_card("en", g, section_data[g][0])
                                for g in module.GAMES) + "\n")
    extra_country_cards = "\n".join(
        f'<a class="country" href="/{code}/">{esc(name)}'
        f'<small>{esc(line)}</small></a>'
        for code, module, _label, name, line in EXTRA_SECTIONS
        if module and extra_data[code])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LotterySpeed — Lottery Results Around the World, Fast</title>
<meta name="description" content="Lottery results from around the world in local languages, published fast after every draw. UK, Spain, Mexico, Brazil, France, Germany, Italy, Japan, Vietnam, Thailand, Türkiye, Philippines, India and Nigeria lottery results now live: Lotto, EuroMillions, La Primitiva, Melate, Mega-Sena, SuperEnalotto and more.">
<link rel="canonical" href="{SITE}/">
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>
<header class="site"><a class="logo" href="/">Lottery<span>Speed</span></a></header>
<main>
<h1>Lottery results, fast.</h1>
<p class="lede">Winning numbers from official sources, in your local language, published right after every draw.</p>
<h2>Countries</h2>
<div class="countries">
<a class="country" href="/uk/">United Kingdom<small>Lotto · EuroMillions · Set For Life · Thunderball</small></a>
<a class="country" href="/es/">España<small>Euromillones · La Primitiva · Bonoloto · El Gordo · Lotería Nacional</small></a>
<a class="country" href="/mx/">México<small>Melate · Melate Retro · Chispazo · Tris · Sorteo Mayor</small></a>
<a class="country" href="/br/">Brasil<small>Mega-Sena · Lotofácil · Quina · Lotomania · Timemania</small></a>
{extra_country_cards}
</div>
<h2>Latest UK results</h2>
{cards}
{es_cards}
{mx_cards}
{br_cards}
{extra_cards}</main>
{footer_html("en")}
"""


def load_es():
    if not build_es:
        return None
    es_data = {}
    for game in build_es.GAMES:
        try:
            with open(os.path.join(ROOT, "data", "es", f"{game}.json"),
                      encoding="utf-8") as f:
                latest = json.load(f)
            with open(os.path.join(ROOT, "data", "es",
                                   f"{game}-history.json"),
                      encoding="utf-8") as f:
                history = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return None
        es_data[game] = (latest, history)
    return es_data


def load_mx():
    if not build_mx:
        return None
    mx_data = {}
    for game in build_mx.GAMES:
        try:
            with open(os.path.join(ROOT, "data", "mx", f"{game}.json"),
                      encoding="utf-8") as f:
                latest = json.load(f)
            with open(os.path.join(ROOT, "data", "mx",
                                   f"{game}-history.json"),
                      encoding="utf-8") as f:
                history = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return None
        mx_data[game] = (latest, history)
    return mx_data


def load_country(module, country):
    if not module:
        return None
    data = {}
    for game in module.GAMES:
        try:
            with open(os.path.join(ROOT, "data", country, f"{game}.json"),
                      encoding="utf-8") as f:
                latest = json.load(f)
            with open(os.path.join(ROOT, "data", country,
                                   f"{game}-history.json"),
                      encoding="utf-8") as f:
                history = json.load(f)
        except (OSError, ValueError):
            return None
        data[game] = (latest, history)
    return data


def main():
    data = {g: load(g) for g in GAMES}
    es_data = load_es()
    mx_data = load_mx()
    br_data = load_country(build_br, "br")
    extra_data = {code: load_country(module, code)
                  for code, module, _l, _n, _g in EXTRA_SECTIONS}
    paths = [write_page("", build_homepage(
        data, es_data, mx_data, br_data, extra_data["fr"],
        extra_data["de"], extra_data["it"], extra_data["jp"],
        extra_data["vn"], extra_data["th"], extra_data["tr"],
        extra_data["ph"], extra_data["in"], extra_data["ng"]))]
    for lang in LANGS:
        paths.append(write_page(page_path(lang), build_uk_home(lang, data)))
        for game in GAMES:
            latest, history = data[game]
            paths.append(write_page(page_path(lang, game),
                                    build_game_page(lang, game, latest, history)))
    if es_data:
        for path, content in build_es.build_es_files(es_data).items():
            full = os.path.join(ROOT, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            paths.append(path[:-len("index.html")])
    if mx_data:
        for path, content in build_mx.build_mx_files(mx_data).items():
            full = os.path.join(ROOT, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            paths.append(path[:-len("index.html")])

    if br_data:
        for path, content in build_br.build_br_files(br_data).items():
            full = os.path.join(ROOT, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            paths.append(path[:-len("index.html")])
    for code, module, _l, _n, _g in EXTRA_SECTIONS:
        section_data = extra_data[code]
        if section_data and module:
            build_files = getattr(module, f"build_{code}_files")
            for path, content in build_files(section_data).items():
                full = os.path.join(ROOT, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8") as f:
                    f.write(content)
                paths.append(path[:-len("index.html")])
    urls = []
    for p in paths:
        game = next((g for g in GAMES if p.endswith(f"{g}/")), None)
        alts = ""
        if p.startswith("uk/"):
            alts = "".join(
                f'<xhtml:link rel="alternate" hreflang="{HREFLANG[l]}" '
                f'href="{SITE}/{page_path(l, game)}"/>' for l in LANGS)
        elif p.startswith("es/") and build_es:
            es_game = next((g for g in build_es.GAMES
                            if p.endswith(f"{g}/")), None)
            alts = "".join(
                f'<xhtml:link rel="alternate" hreflang="{build_es.HREFLANG[l]}" '
                f'href="{SITE}/{build_es.page_path(l, es_game)}"/>'
                for l in build_es.LANGS)
        elif p.startswith("mx/") and build_mx:
            mx_game = next((g for g in build_mx.GAMES
                            if p.endswith(f"{g}/")), None)
            alts = "".join(
                f'<xhtml:link rel="alternate" hreflang="{build_mx.HREFLANG[l]}" '
                f'href="{SITE}/{build_mx.page_path(l, mx_game)}"/>'
                for l in build_mx.LANGS)
        elif p.startswith("br/") and build_br:
            br_game = next((g for g in build_br.GAMES
                            if p.endswith(f"{g}/")), None)
            alts = "".join(
                f'<xhtml:link rel="alternate" hreflang="{build_br.HREFLANG[l]}" '
                f'href="{SITE}/{build_br.page_path(l, br_game)}"/>'
                for l in build_br.LANGS)
        else:
            for code, module, _label, _name, _line in EXTRA_SECTIONS:
                if p.startswith(code + "/") and module:
                    # Slug = segment after /<code>/ and any non-local
                    # language prefix (covers game pages and India's
                    # kerala-lottery / nagaland-dear-lottery pages).
                    parts = p.strip("/").split("/")[1:]
                    if (parts and parts[0] in module.LANGS
                            and parts[0] != module.LANGS[0]):
                        parts = parts[1:]
                    section_game = parts[0] if parts else None
                    alts = "".join(
                        f'<xhtml:link rel="alternate" '
                        f'hreflang="{module.HREFLANG[l]}" '
                        f'href="{SITE}/{module.page_path(l, section_game)}"/>'
                        for l in module.LANGS)
                    break
        urls.append(f"<url><loc>{SITE}/{p}</loc>{alts}</url>")
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
               + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap)
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"generated {len(paths)} pages + sitemap.xml + robots.txt")
    for p in paths:
        print(" /" + p)


if __name__ == "__main__":
    main()
