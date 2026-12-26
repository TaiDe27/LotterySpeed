#!/usr/bin/env python3
"""Generate static Brazil pages for lotteryspeed.com (site CLI).

build_br_files(data) returns {repo-relative path: content} for /br/;
homepage + sitemap assembled by build_uk.py. Site copy at
site/scraper/build_br.py adds a local CLI.
Languages (TD's rule): pt-BR first at /br/...; permanent second-choice
en /br/en/..., es /br/es/..., fr /br/fr/... (no duplicate Portuguese).
Every number rendered comes from scraper JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _SP = ZoneInfo("America/Sao_Paulo")
except Exception:
    _SP = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["mega-sena", "lotofacil", "quina", "lotomania", "timemania",
         "dupla-sena", "dia-de-sorte", "super-sete", "mais-milionaria",
         "loteria-federal"]
DRAW_DAYS = {"mega-sena": [1, 3, 6], "lotofacil": [0, 1, 2, 3, 4, 6],
             "quina": [0, 1, 2, 3, 4, 6], "lotomania": [0, 2, 4],
             "timemania": [1, 3, 6], "dupla-sena": [0, 2, 4],
             "dia-de-sorte": [0, 1, 2, 3, 4, 6], "super-sete": [0, 2, 4],
             "mais-milionaria": [2, 6], "loteria-federal": [2, 6]}
# Weekday draws 21:00 BRT, Sunday 11:00, Federal Wed 20:00 (Caixa
# calendar Dec 2026). Display string only.
DRAW_TIMES = {g: "21h (domingo 11h)" for g in GAMES}
DRAW_TIMES.update({"lotomania": "21h", "dupla-sena": "21h",
                   "super-sete": "21h", "mais-milionaria": "21h",
                   "loteria-federal": "20h (domingo 11h)"})
LANGS = ["pt", "en", "es", "fr"]
HREFLANG = {"pt": "pt-BR", "en": "en", "es": "es", "fr": "fr"}
LANG_NAMES = {"pt": "Português", "en": "English",
              "es": "Español", "fr": "Français"}
MONTHS = {
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
}
WEEKDAYS = {
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
GAME_TITLES_PT = {
    "mega-sena": "Resultado Mega-Sena — Dezenas sorteadas do último concurso",
    "lotofacil": "Resultado Lotofácil — Dezenas sorteadas de hoje",
    "quina": "Resultado Quina — Dezenas sorteadas do último concurso",
    "lotomania": "Resultado Lotomania — Dezenas sorteadas do último concurso",
    "timemania": "Resultado Timemania — Dezenas e Time do Coração",
    "dupla-sena": "Resultado Dupla Sena — 1º e 2º sorteios",
    "dia-de-sorte": "Resultado Dia de Sorte — Dezenas e Mês da Sorte",
    "super-sete": "Resultado Super Sete — Números das 7 colunas",
    "mais-milionaria": "Resultado +Milionária — Dezenas e trevos sorteados",
    "loteria-federal": "Resultado Loteria Federal — Bilhetes premiados",
}
T = {
    "pt": {
        "br_title": "Resultados das Loterias Caixa — Mega-Sena, Lotofácil, Quina e mais",
        "br_desc": "Últimos resultados oficiais das Loterias Caixa: Mega-Sena, Lotofácil, Quina, Lotomania, Timemania, Dupla Sena, Dia de Sorte, Super Sete, +Milionária e Loteria Federal. Dezenas sorteadas, rateio e histórico.",
        "br_h1": "Resultados das loterias do Brasil",
        "br_lede": "Dezenas sorteadas das Loterias Caixa, publicadas rapidamente após cada sorteio.",
        "results_word": "Resultado", "latest_draw": "Último concurso",
        "provisional": "Números do sorteio ao vivo na televisão, aguardando confirmação oficial",
        "draw_no": "Concurso", "next_draw": "Próximo sorteio",
        "next_estimate": "Prêmio estimado do próximo concurso",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Dezenas sorteadas",
        "view_results": "Ver resultado",
        "source": "Fonte: Loterias Caixa (oficial)",
        "official_prevails": "Os resultados são reproduzidos do portal oficial das Loterias Caixa (loterias.caixa.gov.br). Em caso de divergência, prevalece o resultado oficial. Confira sempre o seu bilhete junto à Caixa antes de resgatar um prêmio.",
        "responsible": "Jogue com responsabilidade. Loterias são proibidas para menores de 18 anos. Este site apenas publica resultados: não vendemos apostas nem prevemos dezenas vencedoras.",
        "game_desc": "Resultado da {game}, concurso {no} de {date}: dezenas {numbers}. Rateio, próximo sorteio e resultados anteriores.",
        "game_title": "Resultado {game} — Últimas dezenas sorteadas",
        "game_h1": "Resultado {game}",
        "prize_breakdown": "Rateio do prêmio", "tier": "Faixa",
        "winners": "Ganhadores", "prize_each": "Prêmio por aposta",
        "trevos": "Trevos", "acumulou": "Acumulou!",
        "extra_label": {"timemania": "Time do Coração",
                        "dia-de-sorte": "Mês da Sorte"},
    },
    "en": {
        "br_title": "Brazil Lottery Results — Mega-Sena, Lotofácil, Quina and more",
        "br_desc": "Latest official Caixa lottery results from Brazil: Mega-Sena, Lotofácil, Quina, Lotomania, Timemania, Dupla Sena, Dia de Sorte, Super Sete, +Milionária and Loteria Federal winning numbers, prize breakdowns and history.",
        "br_h1": "Brazil Lottery Results",
        "br_lede": "Winning numbers from Loterias Caixa, published fast after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "provisional": "Numbers from the live TV draw, pending official confirmation",
        "draw_no": "Draw", "next_draw": "Next draw",
        "next_estimate": "Next draw prize estimate (official)",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: Loterias Caixa (official)",
        "official_prevails": "Results are reproduced from the official Loterias Caixa portal (loterias.caixa.gov.br). In case of any discrepancy, the official results prevail. Always check your ticket with Caixa before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results, draw {no} on {date}: winning numbers {numbers}. Prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners", "prize_each": "Prize per bet",
        "trevos": "Clovers (trevos)", "acumulou": "Jackpot rolled over!",
        "extra_label": {"timemania": "Time do Coração (team)",
                        "dia-de-sorte": "Mês da Sorte (lucky month)"},
    },
    "es": {
        "br_title": "Resultados de la lotería de Brasil — Mega-Sena, Lotofácil, Quina y más",
        "br_desc": "Últimos resultados oficiales de las Loterias Caixa de Brasil: Mega-Sena, Lotofácil, Quina, Lotomania, Timemania, Dupla Sena, Dia de Sorte, Super Sete, +Milionária y Loteria Federal. Números ganadores, reparto de premios e historial.",
        "br_h1": "Resultados de la lotería de Brasil",
        "br_lede": "Números ganadores de las Loterias Caixa, publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "provisional": "Números del sorteo en directo por televisión, pendiente de confirmación oficial",
        "draw_no": "Concurso", "next_draw": "Próximo sorteo",
        "next_estimate": "Premio estimado del próximo concurso (oficial)",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: Loterias Caixa (oficial)",
        "official_prevails": "Los resultados se reproducen desde el portal oficial de las Loterias Caixa (loterias.caixa.gov.br). En caso de discrepancia, prevalecen los resultados oficiales. Comprueba siempre tu billete con Caixa antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game}, concurso {no} del {date}: números ganadores {numbers}. Reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "prize_each": "Premio por apuesta",
        "trevos": "Tréboles (trevos)", "acumulou": "¡Bote acumulado!",
        "extra_label": {"timemania": "Time do Coração (equipo)",
                        "dia-de-sorte": "Mês da Sorte (mes de la suerte)"},
    },
    "fr": {
        "br_title": "Résultats de la loterie brésilienne — Mega-Sena, Lotofácil, Quina et plus",
        "br_desc": "Derniers résultats officiels des Loterias Caixa du Brésil : Mega-Sena, Lotofácil, Quina, Lotomania, Timemania, Dupla Sena, Dia de Sorte, Super Sete, +Milionária et Loteria Federal. Numéros gagnants, répartition des gains et historique.",
        "br_h1": "Résultats de la loterie brésilienne",
        "br_lede": "Numéros gagnants des Loterias Caixa, publiés rapidement après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "provisional": "Numéros du tirage en direct à la télévision, en attente de confirmation officielle",
        "draw_no": "Concours", "next_draw": "Prochain tirage",
        "next_estimate": "Estimation officielle du prochain tirage",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : Loterias Caixa (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le portail officiel des Loterias Caixa (loterias.caixa.gov.br). En cas de divergence, les résultats officiels prévalent. Vérifiez toujours votre ticket auprès de Caixa avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game}, concours {no} du {date} : numéros gagnants {numbers}. Répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Répartition des gains", "tier": "Rang",
        "winners": "Gagnants", "prize_each": "Gain par mise",
        "trevos": "Trèfles (trevos)", "acumulou": "Jackpot reporté !",
        "extra_label": {"timemania": "Time do Coração (équipe)",
                        "dia-de-sorte": "Mês da Sorte (mois porte-bonheur)"},
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "pt":
        return (f"{WEEKDAYS[lang][d.weekday()]}, {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    if lang == "es":
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_SP).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "pt" else f"{lang}/"


def page_path(lang, game=None):
    base = f"br/{lang_prefix(lang)}"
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
        if rnd.get("label"):
            out.append(f'<div class="round-label">{esc(rnd["label"])}</div>')
        if rnd.get("digits") and not rnd.get("main"):
            balls = "".join(f'<span class="ball">{c}</span>'
                            for c in rnd["digits"])
        else:
            balls = "".join(f'<span class="ball">{n:02d}</span>'
                            for n in rnd["main"])
            for n in rnd.get("extra") or []:
                balls += (f'<span class="ball extra">{n}</span>'
                          f'<span class="ball-label">{esc(t["trevos"])}</span>')
        out.append(f'<div class="balls">{balls}</div>')
    if draw.get("extra_text"):
        label = t["extra_label"].get(draw["game"], "")
        out.append(f'<p class="meta">{esc(label)}: '
                   f'<strong>{esc(draw["extra_text"])}</strong></p>')
    if draw.get("acumulou"):
        out.append(f'<p class="meta"><strong>{esc(t["acumulou"])}</strong></p>')
    return "\n".join(out)


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        if rnd.get("digits") and not rnd.get("main"):
            s = rnd["digits"]
        elif rnd.get("digits"):
            s = " ".join(str(n) for n in rnd["main"])
        else:
            s = " ".join(f"{n:02d}" for n in rnd["main"])
            if rnd.get("extra"):
                s += " + trevos " + " ".join(str(n) for n in rnd["extra"])
        if rnd.get("label"):
            s = f'{rnd["label"]}: {s}'
        parts.append(s)
    text = " · ".join(parts)
    if draw.get("extra_text"):
        text += f' · {draw["extra_text"]}'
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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('pt', game)}">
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
    estimate = (f'<p class="jackpot">{esc(t["next_estimate"])}: '
                f'{esc(latest["next_jackpot"])}</p>'
                if latest.get("next_jackpot") else "")
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>
{balls_html(latest, lang)}
{provisional_html(lang, latest)}
{estimate}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_br_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["br_title"], t["br_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["br_h1"])}</h1><p class="lede">{esc(t["br_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://loterias.caixa.gov.br/"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_PT[game] if lang == "pt" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"], no=latest["draw_no"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest)
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    estimate = (f'<p class="jackpot">{esc(t["next_estimate"])}: '
                f'{esc(latest["next_jackpot"])}</p>'
                if latest.get("next_jackpot") else "")
    prize_html = ""
    if latest.get("prize_breakdown"):
        rows = "".join(
            f'<tr><td>{esc(r["tier"])}</td>'
            f'<td class="num">{r["winners"]:,}</td>'
            f'<td class="num">{esc(r["prize_per_winner"])}</td></tr>'
            for r in latest["prize_breakdown"])
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2>'
                      f'<div class="table-wrap"><table><thead><tr>'
                      f'<th>{esc(t["tier"])}</th>'
                      f'<th class="num">{esc(t["winners"])}</th>'
                      f'<th class="num">{esc(t["prize_each"])}</th></tr></thead>'
                      f'<tbody>{rows}</tbody></table></div>')
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td class="num">{h["draw_no"]}</td>'
        f'<td>{esc(numbers_text({**h, "game": game}))}</td></tr>'
        for h in history)
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th class="num">{esc(t["draw_no"])}</th>'
                    f'<th>{esc(t["numbers"])}</th></tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["br_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{estimate}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(DRAW_TIMES[game])} '
        f'(horário de Brasília)</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_br_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_br_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "br", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "br", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /br/ pages, then homepage + sitemap via build_uk."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_br_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Brazil pages")
    import build_uk
    build_uk.main()


if __name__ == "__main__":
    main()
