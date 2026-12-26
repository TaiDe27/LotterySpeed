#!/usr/bin/env python3
"""Generate static Italy pages for lotteryspeed.com (site CLI).

build_it_files(data) returns {repo-relative path: content} for /it/;
homepage + sitemap assembled by the coordinator (build_uk.py) — the
site CLI main() here regenerates /it/ only and never touches shared
files. Lambda copy at lambda/build_it.py; keep in sync.
Languages (TD's rule): it-IT first at /it/...; permanent second-choice
en /it/en/..., es /it/es/..., pt /it/pt/..., fr /it/fr/...
Every number rendered comes from scraper JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _ROME = ZoneInfo("Europe/Rome")
except Exception:
    _ROME = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["superenalotto", "lotto", "10elotto", "millionday", "eurojackpot"]
DRAW_DAYS = {"superenalotto": [1, 3, 4, 5], "lotto": [1, 3, 4, 5],
             "10elotto": [1, 3, 4, 5], "millionday": [0, 1, 2, 3, 4, 5, 6],
             "eurojackpot": [1, 4]}
DRAW_TIMES = {"superenalotto": "20:00", "lotto": "20:00",
              "10elotto": "20:00", "millionday": "13:00 e 20:30",
              "eurojackpot": "20:00 circa"}
LANGS = ["it", "en", "es", "pt", "fr"]
HREFLANG = {"it": "it-IT", "en": "en", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"it": "Italiano", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
MONTHS = {
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
           "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"],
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
    "it": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì",
           "sabato", "domenica"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
GAME_TITLES_IT = {
    "superenalotto": "Estrazioni SuperEnalotto — Numeri vincenti dell'ultima estrazione",
    "lotto": "Estrazioni Lotto — Numeri estratti su tutte le ruote",
    "10elotto": "Estrazioni 10eLotto — Numeri vincenti, Numero Oro e Doppio Oro",
    "millionday": "Estrazioni MillionDay — Numeri vincenti di oggi",
    "eurojackpot": "Estrazioni Eurojackpot — Numeri vincenti ed EuroNumeri",
}
GAME_NOTES_IT = {
    "10elotto": "Pubblichiamo l'estrazione serale del 10eLotto collegata al Lotto (20 numeri, Numero Oro, Doppio Oro e Numeri Extra), non le estrazioni ogni 5 minuti.",
    "millionday": "Due estrazioni al giorno, alle 13:00 e alle 20:30, con i numeri Extra.",
    "lotto": "Cinque numeri per ciascuna delle 11 ruote, in ordine di estrazione.",
}
T = {
    "it": {
        "it_title": "Estrazioni lotterie Italia — SuperEnalotto, Lotto, 10eLotto, MillionDay",
        "it_desc": "Ultime estrazioni ufficiali italiane: numeri vincenti SuperEnalotto (Jolly e SuperStar), Lotto su tutte le ruote, 10eLotto serale, MillionDay ed Eurojackpot. Quote, jackpot e storico.",
        "it_h1": "Estrazioni delle lotterie in Italia",
        "it_lede": "Numeri vincenti di SuperEnalotto, Lotto, 10eLotto, MillionDay ed Eurojackpot, pubblicati rapidamente dopo ogni estrazione.",
        "results_word": "Estrazioni", "latest_draw": "Ultima estrazione",
        "draw_no": "Concorso", "next_draw": "Prossima estrazione",
        "next_estimate": "Jackpot della prossima estrazione",
        "draw_days": "Giorni di estrazione", "history": "Estrazioni precedenti",
        "date": "Data", "numbers": "Numeri vincenti",
        "view_results": "Vedi i numeri vincenti",
        "source": "Fonte: Sisal / Lottomatica (ufficiale)",
        "official_prevails": "I risultati sono riprodotti dai canali ufficiali dei concessionari ADM (sisal.it, superenalotto.it, lotto-italia.it). In caso di divergenza fanno fede i risultati ufficiali: verifica sempre la tua schedina sui canali ufficiali prima di riscuotere una vincita.",
        "responsible": "Il gioco è vietato ai minori di 18 anni e può causare dipendenza patologica. Gioca responsabilmente. Questo sito pubblica solo risultati: non vendiamo giocate e non prevediamo numeri vincenti.",
        "game_desc": "Ultima estrazione {game}, concorso {no} del {date}: numeri vincenti {numbers}. Quote, prossima estrazione e storico.",
        "game_title": "Estrazioni {game} — Numeri vincenti",
        "game_h1": "Estrazioni {game}",
        "prize_breakdown": "Quote e vincite", "tier": "Categoria",
        "winners": "Vincite", "prize_each": "Quota unitaria",
        "acumulou": "Jackpot non assegnato!",
    },
    "en": {
        "it_title": "Italy Lottery Results — SuperEnalotto, Lotto, 10eLotto, MillionDay",
        "it_desc": "Latest official Italian lottery results: SuperEnalotto winning numbers (Jolly and SuperStar), Lotto wheels, evening 10eLotto, MillionDay and Eurojackpot. Prize breakdowns, jackpots and history.",
        "it_h1": "Italy Lottery Results",
        "it_lede": "Winning numbers for SuperEnalotto, Lotto, 10eLotto, MillionDay and Eurojackpot, published fast after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "draw_no": "Draw", "next_draw": "Next draw",
        "next_estimate": "Next draw jackpot",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: Sisal / Lottomatica (official)",
        "official_prevails": "Results are reproduced from the official ADM concessionaires' channels (sisal.it, superenalotto.it, lotto-italia.it). In case of any discrepancy the official results prevail: always check your ticket through official channels before claiming a prize.",
        "responsible": "Gambling is prohibited for under-18s and can cause addiction. Play responsibly. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results, draw {no} on {date}: winning numbers {numbers}. Prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners", "prize_each": "Prize per winner",
        "acumulou": "Jackpot rolled over!",
    },
    "es": {
        "it_title": "Resultados de la lotería de Italia — SuperEnalotto, Lotto, 10eLotto, MillionDay",
        "it_desc": "Últimos resultados oficiales de Italia: números ganadores del SuperEnalotto (Jolly y SuperStar), Lotto en todas las ruedas, 10eLotto nocturno, MillionDay y Eurojackpot. Premios, botes e historial.",
        "it_h1": "Resultados de la lotería de Italia",
        "it_lede": "Números ganadores de SuperEnalotto, Lotto, 10eLotto, MillionDay y Eurojackpot, publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "draw_no": "Concurso", "next_draw": "Próximo sorteo",
        "next_estimate": "Bote del próximo sorteo",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: Sisal / Lottomatica (oficial)",
        "official_prevails": "Los resultados se reproducen desde los canales oficiales de los concesionarios ADM (sisal.it, superenalotto.it, lotto-italia.it). En caso de discrepancia prevalecen los resultados oficiales: comprueba siempre tu boleto por los canales oficiales antes de cobrar un premio.",
        "responsible": "El juego está prohibido a menores de 18 años y puede causar adicción. Juega con responsabilidad. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game}, concurso {no} del {date}: números ganadores {numbers}. Reparto de premios, próximo sorteo e historial.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "prize_each": "Premio por ganador",
        "acumulou": "¡Bote no asignado!",
    },
    "pt": {
        "it_title": "Resultados da loteria da Itália — SuperEnalotto, Lotto, 10eLotto, MillionDay",
        "it_desc": "Últimos resultados oficiais da Itália: números vencedores do SuperEnalotto (Jolly e SuperStar), Lotto em todas as rodas, 10eLotto noturno, MillionDay e Eurojackpot. Prêmios, jackpots e histórico.",
        "it_h1": "Resultados da loteria da Itália",
        "it_lede": "Números vencedores de SuperEnalotto, Lotto, 10eLotto, MillionDay e Eurojackpot, publicados rapidamente após cada sorteio.",
        "results_word": "Resultados", "latest_draw": "Último sorteio",
        "draw_no": "Concurso", "next_draw": "Próximo sorteio",
        "next_estimate": "Jackpot do próximo sorteio",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Números vencedores",
        "view_results": "Ver resultados",
        "source": "Fonte: Sisal / Lottomatica (oficial)",
        "official_prevails": "Os resultados são reproduzidos dos canais oficiais dos concessionários ADM (sisal.it, superenalotto.it, lotto-italia.it). Em caso de divergência prevalecem os resultados oficiais: confira sempre seu bilhete nos canais oficiais antes de resgatar um prêmio.",
        "responsible": "O jogo é proibido para menores de 18 anos e pode causar dependência. Jogue com responsabilidade. Este site apenas publica resultados: não vendemos apostas nem prevemos números vencedores.",
        "game_desc": "Últimos resultados de {game}, concurso {no} de {date}: números vencedores {numbers}. Rateio, próximo sorteio e histórico.",
        "game_title": "Resultados {game} — Últimos números vencedores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Rateio do prêmio", "tier": "Faixa",
        "winners": "Ganhadores", "prize_each": "Prêmio por ganhador",
        "acumulou": "Jackpot não saiu!",
    },
    "fr": {
        "it_title": "Résultats de la loterie italienne — SuperEnalotto, Lotto, 10eLotto, MillionDay",
        "it_desc": "Derniers résultats officiels d'Italie : numéros gagnants du SuperEnalotto (Jolly et SuperStar), Lotto sur toutes les roues, 10eLotto du soir, MillionDay et Eurojackpot. Gains, jackpots et historique.",
        "it_h1": "Résultats de la loterie italienne",
        "it_lede": "Numéros gagnants de SuperEnalotto, Lotto, 10eLotto, MillionDay et Eurojackpot, publiés rapidement après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "draw_no": "Concours", "next_draw": "Prochain tirage",
        "next_estimate": "Jackpot du prochain tirage",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : Sisal / Lottomatica (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis les canaux officiels des concessionnaires ADM (sisal.it, superenalotto.it, lotto-italia.it). En cas de divergence, les résultats officiels prévalent : vérifiez toujours votre ticket via les canaux officiels avant de réclamer un gain.",
        "responsible": "Les jeux d'argent sont interdits aux moins de 18 ans et peuvent entraîner une addiction. Jouez de manière responsable. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game}, concours {no} du {date} : numéros gagnants {numbers}. Répartition des gains, prochain tirage et historique.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Répartition des gains", "tier": "Rang",
        "winners": "Gagnants", "prize_each": "Gain par gagnant",
        "acumulou": "Jackpot reporté !",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_int(n, lang):
    s = f"{n:,}"
    return s if lang == "en" else s.replace(",", "." if lang != "fr" else " ")


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang in ("it", "pt"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} "
                f"{MONTHS[lang][d.month - 1]} {d.year}")
    if lang == "es":
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        nd = date.fromisoformat(latest["next_draw_date"])
        if nd >= datetime.now(_ROME).date():
            return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_ROME).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "it" else f"{lang}/"


def page_path(lang, game=None):
    base = f"it/{lang_prefix(lang)}"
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
        balls = "".join(f'<span class="ball">{n:02d}</span>'
                        for n in rnd["main"])
        labels = rnd.get("extra_labels") or []
        seen = set()
        for i, n in enumerate(rnd.get("extra") or []):
            label = labels[i] if i < len(labels) else ""
            balls += f'<span class="ball extra">{n:02d}</span>'
            if label and label not in seen:
                balls += f'<span class="ball-label">{esc(label)}</span>'
                seen.add(label)
        out.append(f'<div class="balls">{balls}</div>')
    if draw.get("extra_text"):
        out.append(f'<p class="meta"><strong>{esc(draw["extra_text"])}</strong></p>')
    if draw.get("acumulou"):
        out.append(f'<p class="meta"><strong>{esc(t["acumulou"])}</strong></p>')
    return "\n".join(out)


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        s = " ".join(f"{n:02d}" for n in rnd["main"])
        labels = rnd.get("extra_labels") or []
        for i, n in enumerate(rnd.get("extra") or []):
            label = labels[i] if i < len(labels) else "extra"
            s += f" + {label} {n:02d}"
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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('it', game)}">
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
    'it': 'Numeri dell’estrazione in diretta TV, in attesa di conferma ufficiale',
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
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
{estimate}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_it_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["it_title"], t["it_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["it_h1"])}</h1><p class="lede">{esc(t["it_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://www.lotto-italia.it/"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_IT[game] if lang == "it" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"], no=latest["draw_no"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest)
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    estimate = (f'<p class="jackpot">{esc(t["next_estimate"])}: '
                f'{esc(latest["next_jackpot"])}</p>'
                if latest.get("next_jackpot") else "")
    note = (f'<p class="meta">{esc(GAME_NOTES_IT[game])}</p>'
            if lang == "it" and game in GAME_NOTES_IT else "")
    prize_html = ""
    if latest.get("prize_breakdown"):
        show_winners = any(r.get("winners") is not None
                           for r in latest["prize_breakdown"])
        rows = ""
        for r in latest["prize_breakdown"]:
            win = (f'<td class="num">{fmt_int(r["winners"], lang)}</td>'
                   if show_winners and r.get("winners") is not None
                   else '<td class="num">—</td>' if show_winners else "")
            rows += (f'<tr><td>{esc(r["tier"])}</td>{win}'
                     f'<td class="num">{esc(r["prize_per_winner"])}</td></tr>')
        win_head = (f'<th class="num">{esc(t["winners"])}</th>'
                    if show_winners else "")
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2>'
                      f'<div class="table-wrap"><table><thead><tr>'
                      f'<th>{esc(t["tier"])}</th>{win_head}'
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
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["it_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{estimate}{note}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(DRAW_TIMES[game])} '
        f'(ora di Roma)</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_it_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_it_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "it", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "it", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /it/ pages only (homepage + sitemap: coordinator)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_it_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Italy pages")


if __name__ == "__main__":
    main()
