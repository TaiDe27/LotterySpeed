#!/usr/bin/env python3
"""Generate static France pages for lotteryspeed.com (site CLI).

build_fr_files(data) returns {repo-relative path: content} for /fr/;
homepage + sitemap assembled by the coordinator (build_uk.py).
Site copy at site/scraper/build_fr.py adds a local CLI that writes
only /fr/ pages.
Languages (TD's rule): fr-FR first at /fr/...; permanent second-choice
en /fr/en/..., es /fr/es/..., pt /fr/pt/... (no duplicate French).
Every number rendered comes from scraper JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _PARIS = ZoneInfo("Europe/Paris")
except Exception:
    _PARIS = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["loto", "euromillions", "eurodreams", "keno"]
DRAW_DAYS = {"loto": [0, 2, 5], "euromillions": [1, 4],
             "eurodreams": [0, 3], "keno": [0, 1, 2, 3, 4, 5, 6]}
# FDJ draw timestamps Europe/Paris (see fr_scrape.py). Display only.
DRAW_TIMES = {"loto": "20h55", "euromillions": "21h45",
              "eurodreams": "21h00", "keno": "20h35"}
LANGS = ["fr", "en", "es", "pt"]
HREFLANG = {"fr": "fr-FR", "en": "en", "es": "es", "pt": "pt"}
LANG_NAMES = {"fr": "Français", "en": "English",
              "es": "Español", "pt": "Português"}
MONTHS = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
}
WEEKDAYS = {
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
}
GAME_TITLES_FR = {
    "loto": "Résultats Loto — Numéros gagnants du dernier tirage FDJ",
    "euromillions": "Résultats EuroMillions — Numéros et étoiles du dernier tirage",
    "eurodreams": "Résultats EuroDreams — Numéros gagnants et numéro Dream",
    "keno": "Résultats Keno — Numéros gagnants du tirage de ce soir",
}
EXTRA_LABELS = {
    "fr": {"loto": "Numéro Chance", "euromillions": "Étoiles",
           "eurodreams": "Numéro Dream"},
    "en": {"loto": "Chance number", "euromillions": "Lucky Stars",
           "eurodreams": "Dream number"},
    "es": {"loto": "Número Chance", "euromillions": "Estrellas",
           "eurodreams": "Número Dream"},
    "pt": {"loto": "Número Chance", "euromillions": "Estrelas",
           "eurodreams": "Número Dream"},
}
T = {
    "fr": {
        "fr_title": "Résultats des jeux FDJ — Loto, EuroMillions, EuroDreams et Keno",
        "fr_desc": "Derniers résultats officiels FDJ : résultats Loto, EuroMillions - My Million, EuroDreams et Keno. Numéros gagnants, numéro Chance, étoiles, répartition des gains et historique des tirages.",
        "fr_h1": "Résultats des loteries en France (FDJ)",
        "fr_lede": "Numéros gagnants des tirages FDJ, publiés rapidement après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "next_draw": "Prochain tirage",
        "jackpot": "Jackpot du tirage",
        "next_jackpot": "Jackpot annoncé pour le prochain tirage",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : FDJ (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le site officiel de la Française des Jeux (fdj.fr). En cas de divergence, seuls les résultats officiels FDJ font foi. Vérifiez toujours votre reçu de jeu avant de réclamer un gain.",
        "responsible": "Jeux d'argent et de hasard : interdits aux moins de 18 ans. Jouer comporte des risques : endettement, isolement, dépendance. Pour être aidé, appelez le Joueurs Info Service au 09 74 75 13 13 (appel non surtaxé) ou rendez-vous sur joueurs-info-service.fr. Ce site publie uniquement des résultats : nous ne vendons pas de grilles et ne prédisons pas les numéros gagnants.",
        "game_desc": "Résultats {game} du {date} : numéros gagnants {numbers}. Répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Répartition des gains", "tier": "Rang",
        "winners": "Gagnants", "winners_eu": "Gagnants (Europe)",
        "winners_fr": "dont France", "prize_each": "Gain par grille",
        "paris_time": "heure de Paris",
    },
    "en": {
        "fr_title": "France Lottery Results (FDJ) — Loto, EuroMillions, EuroDreams, Keno",
        "fr_desc": "Latest official FDJ results from France: Loto, EuroMillions - My Million, EuroDreams and Keno winning numbers, prize breakdowns and draw history.",
        "fr_h1": "France Lottery Results (FDJ)",
        "fr_lede": "Winning numbers from FDJ draws, published fast after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "next_draw": "Next draw",
        "jackpot": "Draw jackpot",
        "next_jackpot": "Announced jackpot for the next draw",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: FDJ (official)",
        "official_prevails": "Results are reproduced from the official Française des Jeux website (fdj.fr). In case of any discrepancy, the official FDJ results prevail. Always check your ticket before claiming a prize.",
        "responsible": "Gambling is prohibited for under-18s. Playing involves risks: debt, isolation, addiction. For help in France, call Joueurs Info Service on 09 74 75 13 13 or visit joueurs-info-service.fr. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results for {date}: winning numbers {numbers}. Prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners", "winners_eu": "Winners (Europe)",
        "winners_fr": "of which France", "prize_each": "Prize per grid",
        "paris_time": "Paris time",
    },
    "es": {
        "fr_title": "Resultados de la lotería de Francia (FDJ) — Loto, EuroMillions, EuroDreams y Keno",
        "fr_desc": "Últimos resultados oficiales de la FDJ de Francia: Loto, EuroMillions - My Million, EuroDreams y Keno. Números ganadores, reparto de premios e historial de sorteos.",
        "fr_h1": "Resultados de la lotería de Francia (FDJ)",
        "fr_lede": "Números ganadores de los sorteos de la FDJ, publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "next_draw": "Próximo sorteo",
        "jackpot": "Bote del sorteo",
        "next_jackpot": "Bote anunciado para el próximo sorteo",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: FDJ (oficial)",
        "official_prevails": "Los resultados se reproducen desde el sitio oficial de la Française des Jeux (fdj.fr). En caso de discrepancia, prevalecen los resultados oficiales de la FDJ. Comprueba siempre tu boleto antes de cobrar un premio.",
        "responsible": "El juego está prohibido a los menores de 18 años. Jugar conlleva riesgos: endeudamiento, aislamiento, dependencia. En Francia, ayuda en Joueurs Info Service (09 74 75 13 13, joueurs-info-service.fr). Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game} del {date}: números ganadores {numbers}. Reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "winners_eu": "Ganadores (Europa)",
        "winners_fr": "de ellos Francia", "prize_each": "Premio por apuesta",
        "paris_time": "hora de París",
    },
    "pt": {
        "fr_title": "Resultados da loteria da França (FDJ) — Loto, EuroMillions, EuroDreams e Keno",
        "fr_desc": "Últimos resultados oficiais da FDJ da França: Loto, EuroMillions - My Million, EuroDreams e Keno. Números ganhadores, rateio de prêmios e histórico de sorteios.",
        "fr_h1": "Resultados da loteria da França (FDJ)",
        "fr_lede": "Números ganhadores dos sorteios da FDJ, publicados rapidamente após cada sorteio.",
        "results_word": "Resultados", "latest_draw": "Último sorteio",
        "next_draw": "Próximo sorteio",
        "jackpot": "Jackpot do sorteio",
        "next_jackpot": "Jackpot anunciado para o próximo sorteio",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Números ganhadores",
        "view_results": "Ver resultado",
        "source": "Fonte: FDJ (oficial)",
        "official_prevails": "Os resultados são reproduzidos do site oficial da Française des Jeux (fdj.fr). Em caso de divergência, prevalecem os resultados oficiais da FDJ. Confira sempre o seu bilhete antes de resgatar um prêmio.",
        "responsible": "Jogos de azar são proibidos para menores de 18 anos. Jogar envolve riscos: endividamento, isolamento, dependência. Na França, ajuda no Joueurs Info Service (09 74 75 13 13, joueurs-info-service.fr). Este site apenas publica resultados: não vendemos apostas nem prevemos números ganhadores.",
        "game_desc": "Últimos resultados do {game} de {date}: números ganhadores {numbers}. Rateio, próximo sorteio e resultados anteriores.",
        "game_title": "Resultado {game} — Últimos números ganhadores",
        "game_h1": "Resultado {game}",
        "prize_breakdown": "Rateio do prêmio", "tier": "Faixa",
        "winners": "Ganhadores", "winners_eu": "Ganhadores (Europa)",
        "winners_fr": "dos quais França", "prize_each": "Prêmio por aposta",
        "paris_time": "horário de Paris",
    },
}


def C(lang):
    return " :" if lang == "fr" else ":"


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
    if lang == "fr" and d.day == 1:
        return f"{WEEKDAYS[lang][d.weekday()]} 1er {MONTHS[lang][d.month - 1]} {d.year}"
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def fmt_int(n, lang):
    s = f"{int(n):,}"
    if lang == "fr":
        return s.replace(",", " ")
    if lang in ("es", "pt"):
        return s.replace(",", ".")
    return s


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_PARIS).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "fr" else f"{lang}/"


def page_path(lang, game=None):
    base = f"fr/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def page_paths():
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for game in GAMES:
            paths.append(page_path(lang, game))
    return paths


def variant_label(draw):
    return {"grandloto": "Grand Loto",
            "superloto": "Super Loto"}.get(draw.get("fdj_game_name"))


def balls_html(draw, lang):
    out = []
    for rnd in draw["rounds"]:
        if rnd.get("label"):
            out.append(f'<div class="round-label">{esc(rnd["label"])}</div>')
        balls = "".join(f'<span class="ball">{n}</span>' for n in rnd["main"])
        label = EXTRA_LABELS[lang].get(draw["game"], "")
        for n in rnd.get("extra") or []:
            balls += f'<span class="ball extra">{n}</span>'
        if rnd.get("extra"):
            balls += f'<span class="ball-label">{esc(label)}</span>'
        out.append(f'<div class="balls">{balls}</div>')
    if draw.get("extra_text"):
        out.append(f'<p class="meta"><strong>{esc(draw["extra_text"])}</strong></p>')
    return "\n".join(out)


def numbers_text(draw, lang="fr"):
    parts = []
    for rnd in draw["rounds"]:
        s = " ".join(str(n) for n in rnd["main"])
        if rnd.get("extra"):
            label = EXTRA_LABELS[lang].get(draw["game"], "")
            s += f' + {label} ' + " ".join(str(n) for n in rnd["extra"])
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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('fr', game)}">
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
<p><a href="https://www.joueurs-info-service.fr/" rel="nofollow noopener">Joueurs Info Service — 09 74 75 13 13</a></p>
<p>© LotterySpeed</p>
</footer>
</body>
</html>"""


def jackpot_lines(lang, latest):
    t = T[lang]
    out = ""
    if latest.get("jackpot"):
        out += (f'<p class="jackpot">{esc(t["jackpot"])}{C(lang)} '
                f'{esc(latest["jackpot"])}</p>')
    if latest.get("next_jackpot"):
        out += (f'<p class="jackpot">{esc(t["next_jackpot"])}{C(lang)} '
                f'{esc(latest["next_jackpot"])}</p>')
    return out


PROVISIONAL_NOTE = {
    'fr': 'Numéros du tirage en direct à la télévision, en attente de confirmation officielle',
    'en': 'Numbers from the live TV draw, pending official confirmation',
    'es': 'Números del sorteo en directo por televisión, pendiente de confirmación oficial',
    'pt': 'Números do sorteio ao vivo na televisão, aguardando confirmação oficial',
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
    variant = variant_label(latest)
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}{C(lang)} {esc(fmt_date(latest["date"], lang))}{f' · {esc(variant)}' if variant else ''}</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
{jackpot_lines(lang, latest)}
<p class="meta">{esc(t["next_draw"])}{C(lang)} {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_fr_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["fr_title"], t["fr_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["fr_h1"])}</h1><p class="lede">{esc(t["fr_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://www.fdj.fr/jeux-de-tirage"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_FR[game] if lang == "fr" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest, lang))
    nd = next_draw_date(game, latest)
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    variant = variant_label(latest)
    prize_html = ""
    if latest.get("prize_breakdown"):
        has_fr = any("france_winners" in r for r in latest["prize_breakdown"])
        rows = ""
        for r in latest["prize_breakdown"]:
            fr_cell = (f'<td class="num">{fmt_int(r.get("france_winners", 0), lang)}</td>'
                       if has_fr else "")
            rows += (f'<tr><td>{esc(r["tier"])}</td>'
                     f'<td class="num">{fmt_int(r["winners"], lang)}</td>'
                     f'{fr_cell}'
                     f'<td class="num">{esc(r["prize_per_winner"])}</td></tr>')
        fr_head = f'<th class="num">{esc(t["winners_fr"])}</th>' if has_fr else ""
        winners_head = t["winners_eu"] if has_fr else t["winners"]
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2>'
                      f'<div class="table-wrap"><table><thead><tr>'
                      f'<th>{esc(t["tier"])}</th>'
                      f'<th class="num">{esc(winners_head)}</th>{fr_head}'
                      f'<th class="num">{esc(t["prize_each"])}</th></tr></thead>'
                      f'<tbody>{rows}</tbody></table></div>')
    has_jackpot = any(h.get("jackpot") for h in history)
    hist_rows = ""
    for h in history:
        hv = variant_label(h)
        jackpot_cell = (f'<td class="num">{esc(h.get("jackpot") or "—")}</td>'
                        if has_jackpot else "")
        hist_rows += (f'<tr><td>{esc(fmt_date(h["date"], lang))}'
                      f'{f" · {esc(hv)}" if hv else ""}</td>'
                      f'<td>{esc(numbers_text({**h, "game": game}, lang))}</td>'
                      f'{jackpot_cell}</tr>')
    jackpot_head = (f'<th class="num">{esc(t["jackpot"])}</th>'
                    if has_jackpot else "")
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th>{esc(t["numbers"])}</th>{jackpot_head}</tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["fr_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}{C(lang)} {esc(fmt_date(latest["date"], lang))}'
        f'{f" · {esc(variant)}" if variant else ""}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}'
        f'{jackpot_lines(lang, latest)}'
        f'<p class="meta">{esc(t["next_draw"])}{C(lang)} {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(DRAW_TIMES[game])} '
        f'({esc(t["paris_time"])})</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_fr_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_fr_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files


def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "fr", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "fr", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /fr/ pages only. Homepage + sitemap are shared
    files integrated by the coordinator — deliberately NOT touched
    here (unlike build_br.main, which calls build_uk.main)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_fr_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} France pages")


if __name__ == "__main__":
    main()
