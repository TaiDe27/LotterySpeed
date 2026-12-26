#!/usr/bin/env python3
"""Generate static Turkey pages for lotteryspeed.com (site CLI).

build_tr_files(data) returns {repo-relative path: content} for /tr/;
homepage + sitemap assembled by build_uk.py. Site copy at
site/scraper/build_tr.py adds a local CLI (TR pages only — shared
homepage/sitemap are wired by the parent, not here).
Languages (TD's rule): tr-TR first at /tr/...; permanent second-choice
en /tr/en/..., es /tr/es/..., pt /tr/pt/..., fr /tr/fr/....
Every number rendered comes from scraper JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _IST = ZoneInfo("Europe/Istanbul")
except Exception:
    _IST = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["cilgin-sayisal-loto", "super-loto", "sans-topu", "on-numara"]
DRAW_DAYS = {"cilgin-sayisal-loto": [0, 2, 5], "super-loto": [1, 3, 6],
             "sans-topu": [2, 6], "on-numara": [0, 4]}
DRAW_TIMES = {"cilgin-sayisal-loto": "21.30", "super-loto": "21.30",
              "sans-topu": "20.00", "on-numara": "20.00"}
LANGS = ["tr", "en", "es", "pt", "fr"]
HREFLANG = {"tr": "tr-TR", "en": "en", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"tr": "Türkçe", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
MONTHS = {
    "tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
           "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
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
    "tr": ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma",
           "Cumartesi", "Pazar"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
# Turkish search-term titles (sayısal loto sonuçları etc.)
GAME_TITLES_TR = {
    "cilgin-sayisal-loto": "Sayısal Loto Sonuçları — Çılgın Sayısal Loto kazanan numaralar, Joker ve SüperStar",
    "super-loto": "Süper Loto Sonuçları — Kazanan numaralar ve ikramiye dağılımı",
    "sans-topu": "Şans Topu Sonuçları — Kazanan numaralar ve artı numara",
    "on-numara": "On Numara Sonuçları — Kazandıran 22 numara ve ikramiye dağılımı",
}
T = {
    "tr": {
        "tr_title": "Milli Piyango Sonuçları — Sayısal Loto, Süper Loto, Şans Topu, On Numara",
        "tr_desc": "Son resmi Milli Piyango çekiliş sonuçları: Çılgın Sayısal Loto, Süper Loto, Şans Topu ve On Numara kazanan numaraları, ikramiye dağılımı, devreden büyük ikramiye ve geçmiş çekilişler.",
        "tr_h1": "Türkiye şans oyunları sonuçları",
        "tr_lede": "Milli Piyango (Sisal Şans) çekiliş sonuçları, her çekilişten sonra hızla yayımlanır.",
        "results_word": "Sonuçları", "latest_draw": "Son çekiliş",
        "draw_no": "Çekiliş No", "next_draw": "Bir sonraki çekiliş",
        "jackpot": "Büyük ikramiye", "rolled": "Devretti!",
        "rolled_amount": "Devreden büyük ikramiye",
        "draw_days": "Çekiliş günleri", "history": "Geçmiş çekiliş sonuçları",
        "date": "Tarih", "numbers": "Kazanan numaralar",
        "view_results": "Sonuçları gör",
        "source": "Kaynak: Milli Piyango Online (resmi)",
        "official_prevails": "Sonuçlar resmi Milli Piyango Online sitesinden (millipiyangoonline.com) alınmıştır. Herhangi bir uyuşmazlıkta resmi sonuçlar geçerlidir. İkramiye almadan önce biletinizi her zaman resmi kanallardan kontrol edin.",
        "responsible": "Sorumlu oynayın. Şans oyunları 18 yaşından küçükler için yasaktır. Bu site yalnızca sonuçları yayımlar: bilet satmıyoruz ve kazanan numaraları tahmin etmiyoruz.",
        "game_desc": "{game} sonuçları, {date} tarihli {no}. çekiliş: kazanan numaralar {numbers}. İkramiye dağılımı, bir sonraki çekiliş ve geçmiş sonuçlar.",
        "game_title": "{game} Sonuçları — Son kazanan numaralar",
        "game_h1": "{game} Sonuçları",
        "prize_breakdown": "İkramiye dağılımı", "tier": "Kategori",
        "winners": "Kazanan kişi sayısı", "prize_each": "Kişi başına ikramiye",
        "tz": "Türkiye saati",
    },
    "en": {
        "tr_title": "Turkey Lottery Results — Sayısal Loto, Süper Loto, Şans Topu, On Numara",
        "tr_desc": "Latest official Milli Piyango results from Turkey: Çılgın Sayısal Loto, Süper Loto, Şans Topu and On Numara winning numbers, prize breakdowns, rollovers and draw history.",
        "tr_h1": "Turkey Lottery Results",
        "tr_lede": "Milli Piyango (Sisal Şans) winning numbers, published fast after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "draw_no": "Draw", "next_draw": "Next draw",
        "jackpot": "Jackpot", "rolled": "Rolled over!",
        "rolled_amount": "Rollover jackpot",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: Milli Piyango Online (official)",
        "official_prevails": "Results are reproduced from the official Milli Piyango Online site (millipiyangoonline.com). In case of any discrepancy, the official results prevail. Always check your ticket through official channels before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results, draw {no} on {date}: winning numbers {numbers}. Prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners", "prize_each": "Prize per winner",
        "tz": "Turkey time",
    },
    "es": {
        "tr_title": "Resultados de la lotería de Turquía — Sayısal Loto, Süper Loto, Şans Topu, On Numara",
        "tr_desc": "Últimos resultados oficiales de Milli Piyango (Turquía): números ganadores de Çılgın Sayısal Loto, Süper Loto, Şans Topu y On Numara, reparto de premios, botes acumulados e historial.",
        "tr_h1": "Resultados de la lotería de Turquía",
        "tr_lede": "Números ganadores de Milli Piyango (Sisal Şans), publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "draw_no": "Sorteo", "next_draw": "Próximo sorteo",
        "jackpot": "Premio mayor", "rolled": "¡Bote acumulado!",
        "rolled_amount": "Bote acumulado",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: Milli Piyango Online (oficial)",
        "official_prevails": "Los resultados se reproducen desde el sitio oficial de Milli Piyango Online (millipiyangoonline.com). En caso de discrepancia, prevalecen los resultados oficiales. Comprueba siempre tu boleto por los canales oficiales antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game}, sorteo {no} del {date}: números ganadores {numbers}. Reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "prize_each": "Premio por ganador",
        "tz": "hora de Turquía",
    },
    "pt": {
        "tr_title": "Resultados da loteria da Turquia — Sayısal Loto, Süper Loto, Şans Topu, On Numara",
        "tr_desc": "Últimos resultados oficiais da Milli Piyango (Turquia): dezenas sorteadas da Çılgın Sayısal Loto, Süper Loto, Şans Topu e On Numara, rateio, prêmios acumulados e histórico.",
        "tr_h1": "Resultados da loteria da Turquia",
        "tr_lede": "Dezenas sorteadas da Milli Piyango (Sisal Şans), publicadas rapidamente após cada sorteio.",
        "results_word": "Resultados", "latest_draw": "Último sorteio",
        "draw_no": "Sorteio", "next_draw": "Próximo sorteio",
        "jackpot": "Prêmio principal", "rolled": "Acumulou!",
        "rolled_amount": "Prêmio acumulado",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Dezenas sorteadas",
        "view_results": "Ver resultados",
        "source": "Fonte: Milli Piyango Online (oficial)",
        "official_prevails": "Os resultados são reproduzidos do site oficial da Milli Piyango Online (millipiyangoonline.com). Em caso de divergência, prevalecem os resultados oficiais. Confira sempre o seu bilhete pelos canais oficiais antes de resgatar um prêmio.",
        "responsible": "Jogue com responsabilidade. Loterias são proibidas para menores de 18 anos. Este site apenas publica resultados: não vendemos apostas nem prevemos dezenas vencedoras.",
        "game_desc": "Últimos resultados da {game}, sorteio {no} de {date}: dezenas {numbers}. Rateio, próximo sorteio e resultados anteriores.",
        "game_title": "Resultado {game} — Últimas dezenas sorteadas",
        "game_h1": "Resultado {game}",
        "prize_breakdown": "Rateio do prêmio", "tier": "Faixa",
        "winners": "Ganhadores", "prize_each": "Prêmio por ganhador",
        "tz": "horário da Turquia",
    },
    "fr": {
        "tr_title": "Résultats de la loterie turque — Sayısal Loto, Süper Loto, Şans Topu, On Numara",
        "tr_desc": "Derniers résultats officiels de Milli Piyango (Turquie) : numéros gagnants de Çılgın Sayısal Loto, Süper Loto, Şans Topu et On Numara, répartition des gains, jackpots reportés et historique.",
        "tr_h1": "Résultats de la loterie turque",
        "tr_lede": "Numéros gagnants de Milli Piyango (Sisal Şans), publiés rapidement après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "draw_no": "Tirage", "next_draw": "Prochain tirage",
        "jackpot": "Jackpot", "rolled": "Jackpot reporté !",
        "rolled_amount": "Jackpot reporté",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : Milli Piyango Online (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le site officiel de Milli Piyango Online (millipiyangoonline.com). En cas de divergence, les résultats officiels prévalent. Vérifiez toujours votre ticket par les canaux officiels avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game}, tirage {no} du {date} : numéros gagnants {numbers}. Répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Répartition des gains", "tier": "Rang",
        "winners": "Gagnants", "prize_each": "Gain par gagnant",
        "tz": "heure de Turquie",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "tr":
        return f"{d.day} {MONTHS[lang][d.month - 1]} {d.year} {WEEKDAYS[lang][d.weekday()]}"
    if lang in ("es", "pt"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def fmt_int(n, lang):
    s = f"{int(n):,}"
    return s if lang == "en" else s.replace(",", ".")


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_IST).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "tr" else f"{lang}/"


def page_path(lang, game=None):
    base = f"tr/{lang_prefix(lang)}"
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
        balls = "".join(f'<span class="ball">{n}</span>' for n in rnd["main"])
        labels = rnd.get("extra_labels") or []
        for i, n in enumerate(rnd.get("extra") or []):
            label = labels[i] if i < len(labels) else ""
            balls += (f'<span class="ball extra">{n}</span>'
                      f'<span class="ball-label">{esc(label)}</span>')
        out.append(f'<div class="balls">{balls}</div>')
    if draw.get("devretti"):
        out.append(f'<p class="meta"><strong>{esc(t["rolled"])}</strong></p>')
    return "\n".join(out)


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        s = " - ".join(str(n) for n in rnd["main"])
        labels = rnd.get("extra_labels") or []
        for i, n in enumerate(rnd.get("extra") or []):
            label = labels[i] if i < len(labels) else "+"
            s += f" · {label}: {n}"
        parts.append(s)
    return " · ".join(parts)


def jackpot_html(lang, latest):
    t = T[lang]
    amount = latest.get("next_jackpot") or latest.get("jackpot")
    if not amount:
        return ""
    label = t["rolled_amount"] if latest.get("devretti") else t["jackpot"]
    return f'<p class="jackpot">{esc(label)}: {esc(amount)}</p>'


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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('tr', game)}">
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
    'tr': 'Televizyon canlı çekilişinden alınan sayılar, resmi onay bekleniyor',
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
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
{jackpot_html(lang, latest)}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} {esc(DRAW_TIMES[game])} ({esc(t["tz"])})</p>
{btn}
</section>"""


def build_tr_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["tr_title"], t["tr_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["tr_h1"])}</h1><p class="lede">{esc(t["tr_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://www.millipiyangoonline.com/cekilis-sonuclari"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_TR[game] if lang == "tr" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"], no=latest["draw_no"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest)
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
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
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["tr_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"])} {latest["draw_no"]}</p>',
        f'<section class="card">{balls_html(latest, lang)}'
        f'{provisional_html(lang, latest)}{jackpot_html(lang, latest)}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} {esc(DRAW_TIMES[game])} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} ({esc(t["tz"])})</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_tr_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_tr_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files


def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "tr", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "tr", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /tr/ pages only. Homepage + sitemap wiring is done
    by the parent via build_uk (shared files are not touched here)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_tr_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Turkey pages")


if __name__ == "__main__":
    main()
