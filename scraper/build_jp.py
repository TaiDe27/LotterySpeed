#!/usr/bin/env python3
"""Generate static Japan pages for lotteryspeed.com (site CLI).

build_jp_files(data) returns {repo-relative path: content} for /jp/;
homepage + sitemap assembled by coordinator/build_uk.py. Site copy at
site/scraper/build_jp.py adds a local CLI (JP pages only).
Languages (TD's rule): ja-JP first at /jp/...; permanent second-choice
en /jp/en/..., es /jp/es/..., pt /jp/pt/..., fr /jp/fr/...
Every number rendered comes from scraper JSON — nothing invented.
Legal age in Japan is 20 — footer badge is 20+ in every language.
"""
import html
import os
import re
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _TYO = ZoneInfo("Asia/Tokyo")
except Exception:
    _TYO = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["loto7", "loto6", "miniloto", "bingo5", "numbers3", "numbers4"]
DRAW_DAYS = {"loto7": [4], "loto6": [0, 3], "miniloto": [1],
             "bingo5": [2], "numbers3": [0, 1, 2, 3, 4],
             "numbers4": [0, 1, 2, 3, 4]}
DRAW_TIME = "18:45"  # JST, all games (Numbers first)
LANGS = ["ja", "en", "es", "pt", "fr"]
HREFLANG = {"ja": "ja-JP", "en": "en", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"ja": "日本語", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
MONTHS = {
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
    "ja": ["月曜日", "火曜日", "水曜日", "木曜日", "金曜日", "土曜日", "日曜日"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
WEEKDAYS_JA_SHORT = ["月", "火", "水", "木", "金", "土", "日"]
GAME_NAMES = {
    "ja": {"loto7": "ロト7", "loto6": "ロト6", "miniloto": "ミニロト",
           "bingo5": "ビンゴ5", "numbers3": "ナンバーズ3",
           "numbers4": "ナンバーズ4"},
    "en": {"loto7": "Loto 7", "loto6": "Loto 6", "miniloto": "Mini Loto",
           "bingo5": "Bingo 5", "numbers3": "Numbers 3",
           "numbers4": "Numbers 4"},
}
GAME_NAMES["es"] = GAME_NAMES["pt"] = GAME_NAMES["fr"] = GAME_NAMES["en"]
GAME_TITLES_JA = {
    "loto7": "ロト7 当選番号・抽せん結果｜最新の本数字・ボーナス数字",
    "loto6": "ロト6 当選番号・抽せん結果｜最新の本数字・ボーナス数字",
    "miniloto": "ミニロト 当選番号・抽せん結果｜最新の本数字・ボーナス数字",
    "bingo5": "ビンゴ5 当選番号・抽せん結果｜最新の抽せん数字",
    "numbers3": "ナンバーズ3 当選番号・抽せん結果｜ストレート・ボックス・ミニ",
    "numbers4": "ナンバーズ4 当選番号・抽せん結果｜ストレート・ボックス",
}
# Prize tier labels are stored in Japanese (official); translate for
# second-choice languages, keep Japanese on ja pages.
TIER_I18N = {
    "en": {"1等": "1st prize", "2等": "2nd prize", "3等": "3rd prize",
           "4等": "4th prize", "5等": "5th prize", "6等": "6th prize",
           "7等": "7th prize", "ストレート": "Straight",
           "ボックス": "Box", "セット（ストレート）": "Set (Straight)",
           "セット（ボックス）": "Set (Box)", "ミニ": "Mini",
           "該当なし": "No winner"},
    "es": {"1等": "1.er premio", "2等": "2.º premio", "3等": "3.er premio",
           "4等": "4.º premio", "5等": "5.º premio", "6等": "6.º premio",
           "7等": "7.º premio", "ストレート": "Straight (exacto)",
           "ボックス": "Box", "セット（ストレート）": "Set (Straight)",
           "セット（ボックス）": "Set (Box)", "ミニ": "Mini",
           "該当なし": "Sin ganador"},
    "pt": {"1等": "1.º prêmio", "2等": "2.º prêmio", "3等": "3.º prêmio",
           "4等": "4.º prêmio", "5等": "5.º prêmio", "6等": "6.º prêmio",
           "7等": "7.º prêmio", "ストレート": "Straight (ordem exata)",
           "ボックス": "Box", "セット（ストレート）": "Set (Straight)",
           "セット（ボックス）": "Set (Box)", "ミニ": "Mini",
           "該当なし": "Sem ganhador"},
    "fr": {"1等": "1er prix", "2等": "2e prix", "3等": "3e prix",
           "4等": "4e prix", "5等": "5e prix", "6等": "6e prix",
           "7等": "7e prix", "ストレート": "Straight (ordre exact)",
           "ボックス": "Box", "セット（ストレート）": "Set (Straight)",
           "セット（ボックス）": "Set (Box)", "ミニ": "Mini",
           "該当なし": "Aucun gagnant"},
}
T = {
    "ja": {
        "jp_title": "宝くじ当選番号｜ロト6・ロト7・ミニロト・ナンバーズ・ビンゴ5 最新抽せん結果",
        "jp_desc": "ロト7・ロト6・ミニロト・ビンゴ5・ナンバーズ3・ナンバーズ4の最新当選番号（当せん番号）と抽せん結果。本数字・ボーナス数字、当せん金と口数、キャリーオーバー、次回抽せん日、過去の当選番号一覧。",
        "jp_h1": "宝くじ当選番号・抽せん結果",
        "jp_lede": "数字選択式宝くじの当選番号を、抽せん後できるだけ早く掲載します。",
        "results_word": "当選番号", "latest_draw": "最新の抽せん",
        "draw_no": "第{no}回", "next_draw": "次回抽せん日",
        "carryover": "キャリーオーバー（次回1等へ繰越）",
        "draw_days": "抽せん日", "history": "過去の当選番号",
        "date": "抽せん日", "numbers": "当選番号",
        "view_results": "当選番号を見る",
        "source": "出典：みずほ銀行 当せん番号案内（公式）",
        "official_prevails": "当選番号は、みずほ銀行の当せん番号案内および宝くじ公式サイト（takarakuji-official.jp）の公式発表に基づきます。内容に相違がある場合は公式発表が優先します。当せん金の受け取り前に、必ず公式の当せん番号でご確認ください。",
        "responsible": "宝くじは20歳未満の方は購入できません。無理のない範囲でお楽しみください。当サイトは当選番号の掲載のみを行い、宝くじの販売や当選番号の予想は行いません。",
        "game_desc": "{game} 第{no}回（{date}抽せん）の当選番号は {numbers} です。当せん金・当選口数、次回抽せん日、過去の当選番号一覧。",
        "game_title": "{game} 当選番号｜最新の抽せん結果",
        "game_h1": "{game} 当選番号",
        "prize_breakdown": "当せん金・当選口数", "tier": "等級",
        "winners": "当選口数", "prize_each": "当せん金（1口あたり）",
        "bonus": "ボーナス数字", "tz": "日本時間",
    },
    "en": {
        "jp_title": "Japan Lottery Results — Loto 7, Loto 6, Mini Loto, Numbers & Bingo 5",
        "jp_desc": "Latest official Japanese takarakuji results: Loto 7, Loto 6, Mini Loto, Bingo 5, Numbers 3 and Numbers 4 winning numbers, bonus numbers, prize breakdowns, carryovers and history.",
        "jp_h1": "Japan Lottery Results",
        "jp_lede": "Winning numbers for Japan's number-selection takarakuji games, published fast after every draw.",
        "results_word": "Results", "latest_draw": "Latest draw",
        "draw_no": "Draw {no}", "next_draw": "Next draw",
        "carryover": "Carryover to next draw's 1st prize",
        "draw_days": "Draw days", "history": "Previous results",
        "date": "Date", "numbers": "Winning numbers",
        "view_results": "View results",
        "source": "Source: Mizuho Bank winning-number guide (official)",
        "official_prevails": "Results are based on the official Mizuho Bank winning-number guide and the official takarakuji site (takarakuji-official.jp). In case of any discrepancy, the official results prevail. Always check your ticket against the official numbers before claiming a prize.",
        "responsible": "Play responsibly. In Japan, lottery tickets may not be sold to anyone under 20. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_desc": "Latest {game} results, draw {no} on {date}: winning numbers {numbers}. Prize breakdown, next draw and previous results.",
        "game_title": "{game} Results — Latest Winning Numbers (Japan)",
        "game_h1": "{game} Results",
        "prize_breakdown": "Prize breakdown", "tier": "Tier",
        "winners": "Winners", "prize_each": "Prize per ticket",
        "bonus": "Bonus", "tz": "JST",
    },
    "es": {
        "jp_title": "Resultados de la lotería de Japón — Loto 7, Loto 6, Mini Loto, Numbers y Bingo 5",
        "jp_desc": "Últimos resultados oficiales del takarakuji japonés: Loto 7, Loto 6, Mini Loto, Bingo 5, Numbers 3 y Numbers 4. Números ganadores, número bonus, premios, botes acumulados e historial.",
        "jp_h1": "Resultados de la lotería de Japón",
        "jp_lede": "Números ganadores de los juegos takarakuji de selección numérica de Japón, publicados rápidamente tras cada sorteo.",
        "results_word": "Resultados", "latest_draw": "Último sorteo",
        "draw_no": "Sorteo {no}", "next_draw": "Próximo sorteo",
        "carryover": "Bote acumulado para el 1.er premio del próximo sorteo",
        "draw_days": "Días de sorteo", "history": "Resultados anteriores",
        "date": "Fecha", "numbers": "Números ganadores",
        "view_results": "Ver resultados",
        "source": "Fuente: guía oficial de números ganadores de Mizuho Bank",
        "official_prevails": "Los resultados se basan en la guía oficial de números ganadores de Mizuho Bank y en el sitio oficial del takarakuji (takarakuji-official.jp). En caso de discrepancia, prevalecen los resultados oficiales. Comprueba siempre tu billete con los números oficiales antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. En Japón está prohibida la venta de lotería a menores de 20 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_desc": "Últimos resultados de {game}, sorteo {no} del {date}: números ganadores {numbers}. Reparto de premios, próximo sorteo y resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números ganadores (Japón)",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Reparto de premios", "tier": "Categoría",
        "winners": "Ganadores", "prize_each": "Premio por billete",
        "bonus": "Bonus", "tz": "hora de Japón",
    },
    "pt": {
        "jp_title": "Resultados da loteria do Japão — Loto 7, Loto 6, Mini Loto, Numbers e Bingo 5",
        "jp_desc": "Últimos resultados oficiais do takarakuji japonês: Loto 7, Loto 6, Mini Loto, Bingo 5, Numbers 3 e Numbers 4. Números sorteados, número bônus, premiação, acumulados e histórico.",
        "jp_h1": "Resultados da loteria do Japão",
        "jp_lede": "Números sorteados dos jogos takarakuji de escolha numérica do Japão, publicados rapidamente após cada sorteio.",
        "results_word": "Resultados", "latest_draw": "Último sorteio",
        "draw_no": "Sorteio {no}", "next_draw": "Próximo sorteio",
        "carryover": "Acumulado para o 1.º prêmio do próximo sorteio",
        "draw_days": "Dias de sorteio", "history": "Resultados anteriores",
        "date": "Data", "numbers": "Números sorteados",
        "view_results": "Ver resultados",
        "source": "Fonte: guia oficial de números premiados do Mizuho Bank",
        "official_prevails": "Os resultados baseiam-se no guia oficial de números premiados do Mizuho Bank e no site oficial do takarakuji (takarakuji-official.jp). Em caso de divergência, prevalecem os resultados oficiais. Confira sempre o seu bilhete com os números oficiais antes de resgatar um prêmio.",
        "responsible": "Jogue com responsabilidade. No Japão, é proibida a venda de loteria a menores de 20 anos. Este site apenas publica resultados: não vendemos bilhetes nem prevemos números sorteados.",
        "game_desc": "Últimos resultados do {game}, sorteio {no} de {date}: números sorteados {numbers}. Premiação, próximo sorteio e resultados anteriores.",
        "game_title": "Resultados {game} — Últimos números sorteados (Japão)",
        "game_h1": "Resultados {game}",
        "prize_breakdown": "Premiação", "tier": "Faixa",
        "winners": "Ganhadores", "prize_each": "Prêmio por bilhete",
        "bonus": "Bônus", "tz": "horário do Japão",
    },
    "fr": {
        "jp_title": "Résultats de la loterie japonaise — Loto 7, Loto 6, Mini Loto, Numbers et Bingo 5",
        "jp_desc": "Derniers résultats officiels du takarakuji japonais : Loto 7, Loto 6, Mini Loto, Bingo 5, Numbers 3 et Numbers 4. Numéros gagnants, numéro bonus, gains, reports et historique.",
        "jp_h1": "Résultats de la loterie japonaise",
        "jp_lede": "Numéros gagnants des jeux takarakuji à choix de numéros du Japon, publiés rapidement après chaque tirage.",
        "results_word": "Résultats", "latest_draw": "Dernier tirage",
        "draw_no": "Tirage {no}", "next_draw": "Prochain tirage",
        "carryover": "Report sur le 1er prix du prochain tirage",
        "draw_days": "Jours de tirage", "history": "Résultats précédents",
        "date": "Date", "numbers": "Numéros gagnants",
        "view_results": "Voir les résultats",
        "source": "Source : guide officiel des numéros gagnants de Mizuho Bank",
        "official_prevails": "Les résultats reposent sur le guide officiel des numéros gagnants de Mizuho Bank et sur le site officiel du takarakuji (takarakuji-official.jp). En cas de divergence, les résultats officiels prévalent. Vérifiez toujours votre ticket avec les numéros officiels avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Au Japon, la vente de loterie aux moins de 20 ans est interdite. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_desc": "Derniers résultats {game}, tirage {no} du {date} : numéros gagnants {numbers}. Répartition des gains, prochain tirage et résultats précédents.",
        "game_title": "Résultats {game} — Derniers numéros gagnants (Japon)",
        "game_h1": "Résultats {game}",
        "prize_breakdown": "Répartition des gains", "tier": "Rang",
        "winners": "Gagnants", "prize_each": "Gain par ticket",
        "bonus": "Bonus", "tz": "heure du Japon",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "ja":
        return f"{d.year}年{d.month}月{d.day}日（{WEEKDAYS_JA_SHORT[d.weekday()]}）"
    if lang in ("es", "pt"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return f"{WEEKDAYS[lang][d.weekday()]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def fmt_yen(stored, lang):
    """Stored as 5,815,000円; second-choice languages show ¥5,815,000."""
    if not stored:
        return stored
    if lang == "ja":
        return stored
    if stored == "該当なし":
        return TIER_I18N[lang]["該当なし"]
    m = re.fullmatch(r"([\d,]+)円", stored)
    return f"¥{m.group(1)}" if m else stored


def tier_label(tier, lang):
    if lang == "ja":
        return tier
    return TIER_I18N[lang].get(tier, tier)


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_TYO).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() not in DRAW_DAYS[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "ja" else f"{lang}/"


def page_path(lang, game=None):
    base = f"jp/{lang_prefix(lang)}"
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
        if rnd.get("digits"):
            balls = "".join(f'<span class="ball">{c}</span>'
                            for c in rnd["digits"])
        elif draw["game"] == "bingo5":
            cells = [f'<span class="ball">{n:02d}</span>' for n in rnd["main"]]
            cells.insert(4, '<span class="ball extra">FREE</span>')
            balls = "".join(cells)
        else:
            balls = "".join(f'<span class="ball">{n:02d}</span>'
                            for n in rnd["main"])
            for n in rnd.get("extra") or []:
                balls += (f'<span class="ball extra">{n:02d}</span>')
            if rnd.get("extra"):
                balls += f'<span class="ball-label">{esc(t["bonus"])}</span>'
        out.append(f'<div class="balls">{balls}</div>')
    return "\n".join(out)


def numbers_text(draw, lang="ja"):
    parts = []
    for rnd in draw["rounds"]:
        if rnd.get("digits"):
            s = rnd["digits"]
        else:
            s = " ".join(f"{n:02d}" for n in rnd["main"])
            if rnd.get("extra"):
                label = T[lang]["bonus"]
                s += f' + {label} ' + " ".join(f"{n:02d}" for n in rnd["extra"])
        parts.append(s)
    return " · ".join(parts)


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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('ja', game)}">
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
<p><span class="age">20+</span>{esc(t["responsible"])}</p>
<p>{esc(t["official_prevails"])}</p>
{src}
<p>© LotterySpeed</p>
</footer>
</body>
</html>"""


PROVISIONAL_NOTE = {
    'ja': 'テレビ生中継で発表された番号です。公式確認待ちです',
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
    carry = (f'<p class="jackpot">{esc(t["carryover"])}: '
             f'{esc(fmt_yen(latest["carryover"], lang))}</p>'
             if latest.get("carryover") else "")
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">{esc(t["view_results"])}</a>'
           if link else "")
    return f"""<section class="card">
<h3>{esc(GAME_NAMES[lang][game])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"].format(no=latest["draw_no"]))}</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
{carry}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))}</p>
{btn}
</section>"""


def build_jp_home(lang, data):
    t = T[lang]
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["jp_title"], t["jp_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["jp_h1"])}</h1><p class="lede">{esc(t["jp_lede"])}</p>',
        cards, "</main>",
        footer_html(lang, "https://www.takarakuji-official.jp/check/"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    name = GAME_NAMES[lang][game]
    title = GAME_TITLES_JA[game] if lang == "ja" else \
        t["game_title"].format(game=name)
    desc = t["game_desc"].format(game=name, no=latest["draw_no"],
                                 date=fmt_date(latest["date"], lang),
                                 numbers=numbers_text(latest, lang))
    nd = next_draw_date(game, latest)
    draw_days = "・".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game]) \
        if lang == "ja" else ", ".join(WEEKDAYS[lang][d] for d in DRAW_DAYS[game])
    carry = (f'<p class="jackpot">{esc(t["carryover"])}: '
             f'{esc(fmt_yen(latest["carryover"], lang))}</p>'
             if latest.get("carryover") else "")
    prize_html = ""
    if latest.get("prize_breakdown"):
        rows = "".join(
            f'<tr><td>{esc(tier_label(r["tier"], lang))}</td>'
            f'<td class="num">{r["winners"]:,}</td>'
            f'<td class="num">{esc(fmt_yen(r["prize_per_winner"], lang))}</td></tr>'
            for r in latest["prize_breakdown"])
        prize_html = (f'<h2>{esc(t["prize_breakdown"])}</h2>'
                      f'<div class="table-wrap"><table><thead><tr>'
                      f'<th>{esc(t["tier"])}</th>'
                      f'<th class="num">{esc(t["winners"])}</th>'
                      f'<th class="num">{esc(t["prize_each"])}</th></tr></thead>'
                      f'<tbody>{rows}</tbody></table></div>')
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td class="num">{esc(t["draw_no"].format(no=h["draw_no"]))}</td>'
        f'<td>{esc(numbers_text({**h, "game": game}, lang))}</td></tr>'
        for h in history)
    draw_no_header = t["draw_no"].format(no="").strip()  # 第回 / Draw / …
    history_html = (f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
                    f'<thead><tr><th>{esc(t["date"])}</th>'
                    f'<th class="num">{esc(draw_no_header)}</th>'
                    f'<th>{esc(t["numbers"])}</th></tr></thead>'
                    f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["jp_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=name))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(t["draw_no"].format(no=latest["draw_no"]))}</p>',
        f'<section class="card">{balls_html(latest, lang)}{provisional_html(lang, latest)}{carry}'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'{esc(t["draw_days"])}: {esc(draw_days)} · {DRAW_TIME} '
        f'({esc(t["tz"])})</p></section>',
        prize_html, history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_jp_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_jp_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files


def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "jp", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "jp", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /jp/ pages only. Homepage + sitemap are shared files
    integrated by the coordinator (unlike build_br, no build_uk call)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_jp_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Japan pages")


if __name__ == "__main__":
    main()
