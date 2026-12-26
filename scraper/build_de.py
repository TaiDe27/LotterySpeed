#!/usr/bin/env python3
"""Generate static Germany pages for lotteryspeed.com (site CLI).

build_de_files(data) returns {repo-relative path: content} for /de/;
homepage + sitemap assembled by build_uk.py (coordinator integrates —
this CLI deliberately does NOT call build_uk.main(), unlike build_br,
so shared files stay untouched until integration). Site copy at
site/scraper/build_de.py adds a local CLI.
Languages (TD's rule): de-DE first at /de/...; permanent second-choice
en /de/en/..., es /de/es/..., pt /de/pt/..., fr /de/fr/...
(no duplicate German). Every number rendered comes from scraper JSON
— nothing invented. Prize-tier names stay in official German.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _BERLIN = ZoneInfo("Europe/Berlin")
except Exception:
    _BERLIN = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["lotto-6aus49", "eurojackpot", "gluecksspirale", "keno",
         "spiel-77", "super-6"]
DRAW_DAYS = {"lotto-6aus49": [2, 5], "eurojackpot": [1, 4],
             "gluecksspirale": [5], "keno": [0, 1, 2, 3, 4, 5, 6],
             "spiel-77": [2, 5], "super-6": [2, 5]}
# Draw times Europe/Berlin. Display string only (German, all languages).
DRAW_TIMES = {"lotto-6aus49": "Mi 18:25 Uhr · Sa 19:25 Uhr",
              "eurojackpot": "Di + Fr 20:00 Uhr",
              "gluecksspirale": "Sa (Bekanntgabe 19:57 Uhr)",
              "keno": "täglich 19:10 Uhr",
              "spiel-77": "Mi 18:25 Uhr · Sa 19:25 Uhr",
              "super-6": "Mi 18:25 Uhr · Sa 19:25 Uhr"}
LANGS = ["de", "en", "es", "pt", "fr"]
HREFLANG = {"de": "de-DE", "en": "en", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"de": "Deutsch", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
MONTHS = {
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
}
WEEKDAYS = {
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag",
           "Samstag", "Sonntag"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
GAME_TITLES_DE = {
    "lotto-6aus49": "Lottozahlen 6aus49 — Gewinnzahlen und Lottoquoten",
    "eurojackpot": "Eurojackpot Zahlen — Gewinnzahlen und Quoten",
    "gluecksspirale": "GlücksSpirale Gewinnzahlen — alle Gewinnklassen",
    "keno": "KENO Zahlen — Gewinnzahlen und plus5",
    "spiel-77": "Spiel 77 Gewinnzahlen — Endziffern und Quoten",
    "super-6": "SUPER 6 Gewinnzahlen — Endziffern und Quoten",
}
# Extra-ball label per game (Superzahl / Eurozahlen / plus5).
EXTRA_LABEL = {
    "de": {"lotto-6aus49": "Superzahl", "eurojackpot": "Eurozahlen",
           "keno": "plus5"},
    "en": {"lotto-6aus49": "Superzahl (bonus)", "eurojackpot": "Euro numbers",
           "keno": "plus5"},
    "es": {"lotto-6aus49": "Superzahl (número extra)",
           "eurojackpot": "Eurozahlen", "keno": "plus5"},
    "pt": {"lotto-6aus49": "Superzahl (número extra)",
           "eurojackpot": "Eurozahlen", "keno": "plus5"},
    "fr": {"lotto-6aus49": "Superzahl (numéro complémentaire)",
           "eurojackpot": "Eurozahlen", "keno": "plus5"},
}
T = {
    "de": {
        "de_title": "Lottozahlen Deutschland — 6aus49, Eurojackpot, GlücksSpirale, KENO",
        "de_desc": "Aktuelle Gewinnzahlen aus Deutschland: Lottozahlen 6aus49 mit Superzahl, Eurojackpot Zahlen, GlücksSpirale, KENO mit plus5, Spiel 77 und SUPER 6. Quoten, Jackpot und Gewinnzahlen-Archiv.",
        "de_h1": "Gewinnzahlen Deutschland",
        "de_lede": "Lottozahlen und Gewinnzahlen des Deutschen Lotto- und Totoblocks, kurz nach jeder Ziehung veröffentlicht.",
        "results_word": "Gewinnzahlen", "latest_draw": "Letzte Ziehung",
        "next_draw": "Nächste Ziehung",
        "next_estimate": "Jackpot der nächsten Ziehung (offizielle Schätzung)",
        "draw_days": "Ziehungstage", "history": "Frühere Gewinnzahlen",
        "date": "Datum", "numbers": "Gewinnzahlen",
        "view_results": "Gewinnzahlen ansehen",
        "source": "Quelle: LOTTO.de (offiziell)",
        "official_prevails": "Die Gewinnzahlen werden vom offiziellen Portal LOTTO.de übernommen. Alle Angaben ohne Gewähr — maßgeblich ist allein die amtliche Gewinnzahlenbekanntgabe. Prüfen Sie Ihren Spielschein vor einer Gewinnauszahlung immer bei der Annahmestelle.",
        "responsible": "Glücksspiel kann süchtig machen. Teilnahme ab 18 Jahren. Hilfe und Beratung: BZgA unter check-dein-spiel.de. Diese Seite veröffentlicht nur Gewinnzahlen — wir verkaufen keine Spielscheine und sagen keine Gewinnzahlen voraus.",
        "game_desc": "{game} Gewinnzahlen vom {date}: {numbers}. Quoten, nächste Ziehung und frühere Gewinnzahlen.",
        "game_title": "{game} Gewinnzahlen — aktuelle Zahlen und Quoten",
        "game_h1": "{game} Gewinnzahlen",
        "prize_breakdown": "Gewinnquoten", "tier": "Gewinnklasse",
        "winners": "Gewinne", "prize_each": "Quote je Gewinn",
    },
    "en": {
        "de_title": "Germany Lottery Results — Lotto 6aus49, Eurojackpot, GlücksSpirale, KENO",
        "de_desc": "Latest German lottery results: Lotto 6aus49 winning numbers with Superzahl, Eurojackpot numbers, GlücksSpirale, KENO with plus5, Spiel 77 and SUPER 6. Prize quotas, jackpot and results archive.",
        "de_h1": "Germany Lottery Results",
        "de_lede": "Winning numbers from the Deutscher Lotto- und Totoblock, published shortly after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "next_draw": "Next draw",
        "next_estimate": "Next draw jackpot (official estimate)",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: LOTTO.de (official)",
        "official_prevails": "Results are reproduced from the official LOTTO.de portal. No guarantee — only the official winning-numbers announcement is binding. Always check your ticket at a retail outlet before claiming a prize.",
        "responsible": "Gambling can be addictive. Players must be 18 or over. Help and advice (BZgA, Germany): check-dein-spiel.de. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results from {date}: {numbers}. Prize quotas, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize quotas", "tier": "Prize class (official German)",
        "winners": "Winners", "prize_each": "Prize per win",
    },
    "es": {
        "de_title": "Resultados de la lotería de Alemania — 6aus49, Eurojackpot, GlücksSpirale, KENO",
        "de_desc": "Últimos resultados de la lotería alemana: Lotto 6aus49 con Superzahl, números del Eurojackpot, GlücksSpirale, KENO con plus5, Spiel 77 y SUPER 6. Cuotas, bote y archivo de resultados.",
        "de_h1": "Resultados de la lotería de Alemania",
        "de_lede": "Números ganadores del Deutscher Lotto- und Totoblock, publicados poco después de cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "next_draw": "Próximo sorteo",
        "next_estimate": "Bote del próximo sorteo (estimación oficial)",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: LOTTO.de (oficial)",
        "official_prevails": "Los resultados se reproducen desde el portal oficial LOTTO.de. Sin garantía: solo es vinculante el anuncio oficial de los números ganadores. Comprueba siempre tu boleto en un punto de venta antes de cobrar un premio.",
        "responsible": "El juego puede crear adicción. Solo para mayores de 18 años. Ayuda y asesoramiento (BZgA, Alemania): check-dein-spiel.de. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game} del {date}: {numbers}. Cuotas, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Cuotas de premios", "tier": "Categoría (alemán oficial)",
        "winners": "Ganadores", "prize_each": "Premio por acierto",
    },
    "pt": {
        "de_title": "Resultados da loteria da Alemanha — 6aus49, Eurojackpot, GlücksSpirale, KENO",
        "de_desc": "Últimos resultados da loteria alemã: Lotto 6aus49 com Superzahl, números do Eurojackpot, GlücksSpirale, KENO com plus5, Spiel 77 e SUPER 6. Quotas, jackpot e arquivo de resultados.",
        "de_h1": "Resultados da loteria da Alemanha",
        "de_lede": "Números sorteados do Deutscher Lotto- und Totoblock, publicados pouco depois de cada sorteio.",
        "results_word": "Resultados", "latest_draw": "Último sorteio",
        "next_draw": "Próximo sorteio",
        "next_estimate": "Jackpot do próximo sorteio (estimativa oficial)",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Números sorteados",
        "view_results": "Ver resultados",
        "source": "Fonte: LOTTO.de (oficial)",
        "official_prevails": "Os resultados são reproduzidos do portal oficial LOTTO.de. Sem garantia — só o anúncio oficial dos números sorteados é vinculativo. Confira sempre o seu bilhete num ponto de venda antes de resgatar um prêmio.",
        "responsible": "O jogo pode causar dependência. Apenas para maiores de 18 anos. Ajuda e aconselhamento (BZgA, Alemanha): check-dein-spiel.de. Este site apenas publica resultados — não vendemos bilhetes nem prevemos números vencedores.",
        "game_desc": "Últimos resultados de {game} de {date}: {numbers}. Quotas, próximo sorteio e resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números sorteados",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Quotas de prêmios", "tier": "Classe (alemão oficial)",
        "winners": "Ganhadores", "prize_each": "Prêmio por aposta",
    },
    "fr": {
        "de_title": "Résultats de la loterie allemande — 6aus49, Eurojackpot, GlücksSpirale, KENO",
        "de_desc": "Derniers résultats de la loterie allemande : Lotto 6aus49 avec Superzahl, numéros Eurojackpot, GlücksSpirale, KENO avec plus5, Spiel 77 et SUPER 6. Quotités, jackpot et archive des résultats.",
        "de_h1": "Résultats de la loterie allemande",
        "de_lede": "Numéros gagnants du Deutscher Lotto- und Totoblock, publiés peu après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "next_draw": "Prochain tirage",
        "next_estimate": "Jackpot du prochain tirage (estimation officielle)",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : LOTTO.de (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le portail officiel LOTTO.de. Sans garantie — seule l'annonce officielle des numéros gagnants fait foi. Vérifiez toujours votre ticket en point de vente avant de réclamer un gain.",
        "responsible": "Les jeux d'argent peuvent créer une dépendance. Réservé aux personnes de 18 ans et plus. Aide et conseils (BZgA, Allemagne) : check-dein-spiel.de. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game} du {date} : {numbers}. Quotités, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Quotités des gains", "tier": "Classe (allemand officiel)",
        "winners": "Gagnants", "prize_each": "Gain par mise",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "de":
        return (f"{WEEKDAYS[lang][d.weekday()]}, {d.day}. "
                f"{MONTHS[lang][d.month - 1]} {d.year}")
    if lang in ("es", "pt"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def fmt_int(n, lang):
    s = f"{n:,}"
    if lang in ("de", "es", "pt"):
        return s.replace(",", ".")
    if lang == "fr":
        return s.replace(",", " ")
    return s


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_BERLIN).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "de" else f"{lang}/"


def page_path(lang, game=None):
    base = f"de/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def page_paths():
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for game in GAMES:
            paths.append(page_path(lang, game))
    return paths


def balls_html(draw, lang):
    out = []
    for rnd in draw["rounds"]:
        if rnd.get("label"):
            out.append(f'<div class="round-label">{esc(rnd["label"])}</div>')
        if rnd.get("digits") and not rnd.get("main"):
            balls = "".join(f'<span class="ball">{c}</span>'
                            for c in rnd["digits"])
        else:
            balls = "".join(f'<span class="ball">{n}</span>'
                            for n in rnd["main"])
            label = EXTRA_LABEL[lang].get(draw["game"], "")
            for n in rnd.get("extra") or []:
                balls += f'<span class="ball extra">{n}</span>'
            if rnd.get("extra") and label:
                balls += f'<span class="ball-label">{esc(label)}</span>'
        out.append(f'<div class="balls">{balls}</div>')
    if draw.get("extra_text"):
        label = EXTRA_LABEL[lang].get(draw["game"], "")
        out.append(f'<p class="meta">{esc(label)}: '
                   f'<strong>{esc(draw["extra_text"])}</strong></p>')
    return "\n".join(out)


def numbers_text(draw, lang="de"):
    parts = []
    for rnd in draw["rounds"]:
        if rnd.get("digits") and not rnd.get("main"):
            s = rnd["digits"]
        else:
            s = " ".join(str(n) for n in rnd["main"])
            if rnd.get("extra"):
                label = EXTRA_LABEL[lang].get(draw["game"], "")
                s += f' + {label} ' + " ".join(str(n) for n in rnd["extra"])
        if rnd.get("label"):
            s = f'{rnd["label"]}: {s}'
        parts.append(s)
    text = " · ".join(parts)
    if draw.get("extra_text"):
        label = EXTRA_LABEL[lang].get(draw["game"], "")
        text += f' · {label} {draw["extra_text"]}'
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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('de', game)}">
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
<p><span class="age">18+</span>{esc(t["responsible"])} <a href="https://www.check-dein-spiel.de" rel="nofollow noopener">check-dein-spiel.de</a></p>
<p>{esc(t["official_prevails"])}</p>
{src}
<p>© LotterySpeed</p>
</footer>
</body>
</html>"""


PROVISIONAL_NOTE = {
    'de': 'Zahlen aus der Live-TV-Ziehung, offizielle Bestätigung ausstehend',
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
    nd = next_draw_date(game, latest)
    estimate = (f'<p class="jackpot">{esc(t["next_estimate"])}: '
                f'{esc(latest["next_jackpot"])}</p>'
                if latest.get("next_jackpot") else "")
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))}</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
{estimate}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_de_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["de_title"], t["de_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["de_h1"])}</h1><p class="lede">{esc(t["de_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://www.lotto.de/"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_DE[game] if lang == "de" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest, lang))
    nd = next_draw_date(game, latest)
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    estimate = (f'<p class="jackpot">{esc(t["next_estimate"])}: '
                f'{esc(latest["next_jackpot"])}</p>'
                if latest.get("next_jackpot") else "")
    prize_html = ""
    if latest.get("prize_breakdown"):
        rows = "".join(
            f'<tr><td>{esc(r["tier"])}</td>'
            f'<td class="num">{fmt_int(r["winners"], lang)}</td>'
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
        f'<td>{esc(numbers_text({**h, "game": game}, lang))}</td></tr>'
        for h in history)
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th>{esc(t["numbers"])}</th></tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["de_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{estimate}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(DRAW_TIMES[game])} '
        f'(Europe/Berlin)</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_de_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_de_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "de", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "de", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /de/ pages only. Homepage + sitemap are the
    coordinator's integration step (shared files untouched here)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_de_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Germany pages "
          "(homepage/sitemap: coordinator integrates)")


if __name__ == "__main__":
    main()
