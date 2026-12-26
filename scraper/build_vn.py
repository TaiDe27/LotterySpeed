#!/usr/bin/env python3
"""Generate static Vietnam pages for lotteryspeed.com (site CLI).

build_vn_files(data) returns {repo-relative path: content} for /vn/;
homepage + sitemap assembled by build_uk.py (coordinator integrates;
this CLI deliberately does NOT call build_uk.main()).
Languages (TD's rule): vi-VN first at /vn/...; permanent second-choice
en /vn/en/..., es /vn/es/..., pt /vn/pt/..., fr /vn/fr/....
Every number rendered comes from scraper JSON — nothing invented.
Vietlott only; provincial xổ số kiến thiết is not covered.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _ICT = ZoneInfo("Asia/Ho_Chi_Minh")
except Exception:
    _ICT = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["mega-6-45", "power-6-55", "lotto-5-35",
         "max-3d", "max-3d-pro", "keno"]
DRAW_DAYS = {"mega-6-45": [2, 4, 6], "power-6-55": [1, 3, 5],
             "lotto-5-35": [0, 1, 2, 3, 4, 5, 6], "max-3d": [0, 2, 4],
             "max-3d-pro": [1, 3, 5], "keno": [0, 1, 2, 3, 4, 5, 6]}
# Asia/Ho_Chi_Minh. Display string only.
DRAW_TIMES = {"mega-6-45": "18:00", "power-6-55": "18:00",
              "lotto-5-35": "13:00 & 21:00", "max-3d": "18:00",
              "max-3d-pro": "18:00", "keno": "06:08–21:52 / 8′"}
LANGS = ["vi", "en", "es", "pt", "fr"]
HREFLANG = {"vi": "vi-VN", "en": "en", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"vi": "Tiếng Việt", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
MONTHS = {
    "vi": [f"tháng {i}" for i in range(1, 13)],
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
    "vi": ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu",
           "thứ Bảy", "Chủ nhật"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
GAME_TITLES_VI = {
    "mega-6-45": "Kết quả Mega 6/45 hôm nay — Kết quả Vietlott kỳ mới nhất",
    "power-6-55": "Kết quả Power 6/55 hôm nay — Kết quả Vietlott kỳ mới nhất",
    "lotto-5-35": "Kết quả Lotto 5/35 hôm nay — Kết quả Vietlott kỳ mới nhất",
    "max-3d": "Kết quả Max 3D hôm nay — Kết quả Vietlott kỳ mới nhất",
    "max-3d-pro": "Kết quả Max 3D Pro hôm nay — Kết quả Vietlott kỳ mới nhất",
    "keno": "Kết quả Keno Vietlott hôm nay — 20 số kỳ mới nhất",
}
T = {
    "vi": {
        "vn_title": "Kết quả Vietlott hôm nay — Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Keno",
        "vn_desc": "Kết quả Vietlott mới nhất: Mega 6/45 hôm nay, Power 6/55, Lotto 5/35, Max 3D, Max 3D Pro và Keno. Bộ số trúng thưởng, giá trị Jackpot (tỷ đồng), cơ cấu giải và kết quả các kỳ trước.",
        "vn_h1": "Kết quả xổ số Vietlott",
        "vn_lede": "Kết quả quay số mở thưởng Vietlott, cập nhật nhanh sau mỗi kỳ quay.",
        "results_word": "", "latest_draw": "Kỳ quay mới nhất",
        "draw_no": "Kỳ", "next_draw": "Kỳ quay tiếp theo",
        "jackpot_label": "Jackpot kỳ này",
        "draw_days": "Lịch quay thưởng", "history": "Kết quả các kỳ trước",
        "date": "Ngày quay", "numbers": "Bộ số trúng thưởng",
        "view_results": "Xem kết quả",
        "source": "Nguồn: Vietlott (chính thức)",
        "official_prevails": "Kết quả được đăng lại từ thông tin công bố chính thức của Công ty Xổ số Điện toán Việt Nam (vietlott.vn). Nếu có sai lệch, kết quả chính thức của Vietlott là căn cứ duy nhất. Hãy đối chiếu vé với Vietlott trước khi lĩnh thưởng.",
        "responsible": "Chơi có trách nhiệm. Xổ số chỉ dành cho người từ 18 tuổi trở lên. Trang này chỉ đăng kết quả quay thưởng: chúng tôi không bán vé và không dự đoán bộ số trúng thưởng.",
        "game_desc": "Kết quả Vietlott {game} kỳ {no} ngày {date}: bộ số {numbers}. Giá trị Jackpot, cơ cấu giải thưởng, lịch quay và kết quả các kỳ trước.",
        "game_title": "Kết quả {game} hôm nay — Kỳ quay mới nhất",
        "game_h1": "Kết quả {game}",
        "prize_breakdown": "Cơ cấu giải thưởng kỳ này", "tier": "Giải thưởng",
        "winners": "Số lượng giải", "prize_each": "Giá trị giải",
        "extra_label": "Số đặc biệt", "tz": "giờ Việt Nam",
    },
    "en": {
        "vn_title": "Vietnam Vietlott Results — Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Keno",
        "vn_desc": "Latest official Vietlott results from Vietnam: Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Max 3D Pro and Keno winning numbers, jackpot values in VND (tỷ đồng), prize breakdowns and history.",
        "vn_h1": "Vietnam Vietlott Results",
        "vn_lede": "Winning numbers from Vietlott, published fast after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "draw_no": "Draw", "next_draw": "Next draw",
        "jackpot_label": "Jackpot this draw",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: Vietlott (official)",
        "official_prevails": "Results are reproduced from the official Vietlott announcements (vietlott.vn). In case of any discrepancy, the official Vietlott results prevail. Always check your ticket with Vietlott before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest Vietlott {game} results, draw {no} on {date}: winning numbers {numbers}. Jackpot value, prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners", "prize_each": "Prize value",
        "extra_label": "Special number", "tz": "Vietnam time",
    },
    "es": {
        "vn_title": "Resultados Vietlott de Vietnam — Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Keno",
        "vn_desc": "Últimos resultados oficiales de Vietlott (Vietnam): Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Max 3D Pro y Keno. Números ganadores, bote en VND (tỷ đồng), reparto de premios e historial.",
        "vn_h1": "Resultados Vietlott de Vietnam",
        "vn_lede": "Números ganadores de Vietlott, publicados rápidamente después de cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "draw_no": "Sorteo", "next_draw": "Próximo sorteo",
        "jackpot_label": "Bote de este sorteo",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: Vietlott (oficial)",
        "official_prevails": "Los resultados se reproducen desde los anuncios oficiales de Vietlott (vietlott.vn). En caso de discrepancia, prevalecen los resultados oficiales de Vietlott. Comprueba siempre tu billete con Vietlott antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de Vietlott {game}, sorteo {no} del {date}: números ganadores {numbers}. Valor del bote, reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "prize_each": "Valor del premio",
        "extra_label": "Número especial", "tz": "hora de Vietnam",
    },
    "pt": {
        "vn_title": "Resultados Vietlott do Vietnã — Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Keno",
        "vn_desc": "Últimos resultados oficiais da Vietlott (Vietnã): Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Max 3D Pro e Keno. Números sorteados, jackpot em VND (tỷ đồng), rateio e histórico.",
        "vn_h1": "Resultados Vietlott do Vietnã",
        "vn_lede": "Números sorteados da Vietlott, publicados rapidamente após cada sorteio.",
        "results_word": "Resultado", "latest_draw": "Último sorteio",
        "draw_no": "Concurso", "next_draw": "Próximo sorteio",
        "jackpot_label": "Jackpot deste concurso",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Números sorteados",
        "view_results": "Ver resultado",
        "source": "Fonte: Vietlott (oficial)",
        "official_prevails": "Os resultados são reproduzidos dos anúncios oficiais da Vietlott (vietlott.vn). Em caso de divergência, prevalecem os resultados oficiais da Vietlott. Confira sempre o seu bilhete junto à Vietlott antes de resgatar um prêmio.",
        "responsible": "Jogue com responsabilidade. Loterias são proibidas para menores de 18 anos. Este site apenas publica resultados: não vendemos apostas nem prevemos números vencedores.",
        "game_desc": "Resultado Vietlott {game}, concurso {no} de {date}: números {numbers}. Valor do jackpot, rateio, próximo sorteio e resultados anteriores.",
        "game_title": "Resultado {game} — Últimos números sorteados",
        "game_h1": "Resultado {game}",
        "prize_breakdown": "Rateio do prêmio", "tier": "Faixa",
        "winners": "Ganhadores", "prize_each": "Valor do prêmio",
        "extra_label": "Número especial", "tz": "horário do Vietnã",
    },
    "fr": {
        "vn_title": "Résultats Vietlott du Vietnam — Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Keno",
        "vn_desc": "Derniers résultats officiels Vietlott (Vietnam) : Mega 6/45, Power 6/55, Lotto 5/35, Max 3D, Max 3D Pro et Keno. Numéros gagnants, jackpot en VND (tỷ đồng), répartition des gains et historique.",
        "vn_h1": "Résultats Vietlott du Vietnam",
        "vn_lede": "Numéros gagnants Vietlott, publiés rapidement après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "draw_no": "Tirage", "next_draw": "Prochain tirage",
        "jackpot_label": "Jackpot de ce tirage",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : Vietlott (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis les annonces officielles de Vietlott (vietlott.vn). En cas de divergence, les résultats officiels de Vietlott prévalent. Vérifiez toujours votre ticket auprès de Vietlott avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats Vietlott {game}, tirage {no} du {date} : numéros gagnants {numbers}. Valeur du jackpot, répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Répartition des gains", "tier": "Rang",
        "winners": "Gagnants", "prize_each": "Valeur du gain",
        "extra_label": "Numéro spécial", "tz": "heure du Vietnam",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "vi":
        return (f"{WEEKDAYS[lang][d.weekday()]}, ngày {d.day} "
                f"{MONTHS[lang][d.month - 1]} năm {d.year}")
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
    today = datetime.now(_ICT).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "vi" else f"{lang}/"


def page_path(lang, game=None):
    base = f"vn/{lang_prefix(lang)}"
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
        if rnd.get("sets"):
            balls = "".join(f'<span class="ball">{esc(s)}</span>'
                            for s in rnd["sets"])
        else:
            balls = "".join(f'<span class="ball">{n:02d}</span>'
                            for n in rnd["main"])
            for n in rnd.get("extra") or []:
                balls += (f'<span class="ball extra">{n:02d}</span>'
                          f'<span class="ball-label">{esc(t["extra_label"])}</span>')
        out.append(f'<div class="balls">{balls}</div>')
    return "\n".join(out)


def numbers_text(draw):
    parts = []
    for rnd in draw["rounds"]:
        if rnd.get("sets"):
            s = " ".join(rnd["sets"])
        else:
            s = " ".join(f"{n:02d}" for n in rnd["main"])
            if rnd.get("extra"):
                s += " + " + " ".join(f"{n:02d}" for n in rnd["extra"])
        if rnd.get("label"):
            s = f'{rnd["label"]}: {s}'
        parts.append(s)
    return " · ".join(parts)


def jackpot_html(lang, latest):
    if not latest.get("jackpot"):
        return ""
    ty = f' ({esc(latest["jackpot_ty"])})' if latest.get("jackpot_ty") else ""
    return (f'<p class="jackpot">{esc(T[lang]["jackpot_label"])}: '
            f'{esc(latest["jackpot"])}{ty}</p>')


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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('vi', game)}">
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


def draw_meta(lang, latest):
    t = T[lang]
    when = fmt_date(latest["date"], lang)
    if latest.get("draw_time"):
        when += f' · {latest["draw_time"]}'
    return (f'{esc(t["latest_draw"])}: {esc(when)} · '
            f'{esc(t["draw_no"])} {latest["draw_no"]:05d}')


PROVISIONAL_NOTE = {
    'vi': 'Số từ buổi quay trực tiếp trên truyền hình, đang chờ xác nhận chính thức',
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
    nt = f' · {latest["next_draw_time"]}' if latest.get("next_draw_time") else ""
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    heading = latest["game_name"] + (f' {t["results_word"]}' if t["results_word"] else "")
    return f"""<section class="card">
<h3>{esc(heading)}</h3>
<p class="meta">{draw_meta(lang, latest)}</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
{jackpot_html(lang, latest)}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}{esc(nt)}</p>
{btn}
</section>"""


def build_vn_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["vn_title"], t["vn_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["vn_h1"])}</h1><p class="lede">{esc(t["vn_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://vietlott.vn/"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = GAME_TITLES_VI[game] if lang == "vi" else \
        t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(game=latest["game_name"],
                                 no=f'{latest["draw_no"]:05d}',
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest))
    nd = next_draw_date(game, latest)
    nt = f' · {latest["next_draw_time"]}' if latest.get("next_draw_time") else ""
    draw_days = ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    prize_html = ""
    if latest.get("prize_breakdown"):
        rows = "".join(
            f'<tr><td>{esc(r["tier"])}</td>'
            f'<td class="num">{"—" if r.get("winners") is None else f"{r["winners"]:,}".replace(",", ".")}</td>'
            f'<td class="num">{esc(r["prize_per_winner"])}</td></tr>'
            for r in latest["prize_breakdown"])
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2>'
                      f'<div class="table-wrap"><table><thead><tr>'
                      f'<th>{esc(t["tier"])}</th>'
                      f'<th class="num">{esc(t["winners"])}</th>'
                      f'<th class="num">{esc(t["prize_each"])}</th></tr></thead>'
                      f'<tbody>{rows}</tbody></table></div>')
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}'
        f'{" · " + esc(h["draw_time"]) if h.get("draw_time") else ""}</td>'
        f'<td class="num">{h["draw_no"]:05d}</td>'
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
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["vn_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{draw_meta(lang, latest)}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{jackpot_html(lang, latest)}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}{esc(nt)} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {esc(DRAW_TIMES[game])} '
        f'({esc(t["tz"])})</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_vn_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_vn_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "vn", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "vn", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /vn/ pages only (homepage + sitemap: coordinator)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_vn_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Vietnam pages")


if __name__ == "__main__":
    main()
