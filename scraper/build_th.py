#!/usr/bin/env python3
"""Generate static Thailand pages for lotteryspeed.com (site CLI).

build_th_files(data) returns {repo-relative path: content} for /th/;
homepage + sitemap assembled by build_uk.py (coordinator integrates;
this CLI deliberately does NOT call build_uk.main()).
Languages (TD's rule): th-TH first at /th/...; permanent second-choice
en /th/en/..., es /th/es/..., pt /th/pt/..., fr /th/fr/....
One game: Government Lottery (สลากกินแบ่งรัฐบาล, GLO), draws 1st + 16th
monthly from 14:30 Asia/Bangkok, shifted for major holidays. Dates show
Buddhist Era (พ.ศ. = CE + 543) alongside CE. Fixed baht prizes, no
jackpot. Every number rendered comes from scraper JSON — nothing invented.
"""
import html
import os
from datetime import date, timedelta

SITE = "https://lotteryspeed.com"
GAMES = ["government-lottery"]
LANGS = ["th", "en", "es", "pt", "fr"]
HREFLANG = {"th": "th-TH", "en": "en", "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"th": "ภาษาไทย", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français"}
# Announced holiday shifts (nominal -> actual); mirror th.py.
NEXT_DRAW_OVERRIDES = {"2027-01-01": "2027-01-02",
                       "2027-01-16": "2027-01-17"}
MONTHS = {
    "th": ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม",
           "มิถุนายน", "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม",
           "พฤศจิกายน", "ธันวาคม"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
}
MONTHS_TH_SHORT = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
                   "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]
WEEKDAYS = {
    "th": ["วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัสบดี", "วันศุกร์",
           "วันเสาร์", "วันอาทิตย์"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
}
TIER_NAMES = {
    "th": {"first": "รางวัลที่ 1", "near1": "รางวัลข้างเคียงรางวัลที่ 1",
           "second": "รางวัลที่ 2", "third": "รางวัลที่ 3",
           "fourth": "รางวัลที่ 4", "fifth": "รางวัลที่ 5",
           "last3f": "เลขหน้า 3 ตัว", "last3b": "เลขท้าย 3 ตัว",
           "last2": "เลขท้าย 2 ตัว"},
    "en": {"first": "First prize", "near1": "Next to first prize",
           "second": "Second prize", "third": "Third prize",
           "fourth": "Fourth prize", "fifth": "Fifth prize",
           "last3f": "Front 3 digits", "last3b": "Last 3 digits",
           "last2": "Last 2 digits"},
    "es": {"first": "Primer premio",
           "near1": "Números vecinos del primer premio",
           "second": "Segundo premio", "third": "Tercer premio",
           "fourth": "Cuarto premio", "fifth": "Quinto premio",
           "last3f": "Tres primeras cifras", "last3b": "Tres últimas cifras",
           "last2": "Dos últimas cifras"},
    "pt": {"first": "Primeiro prêmio",
           "near1": "Números vizinhos do primeiro prêmio",
           "second": "Segundo prêmio", "third": "Terceiro prêmio",
           "fourth": "Quarto prêmio", "fifth": "Quinto prêmio",
           "last3f": "Três primeiros dígitos",
           "last3b": "Três últimos dígitos", "last2": "Dois últimos dígitos"},
    "fr": {"first": "Premier prix",
           "near1": "Numéros voisins du premier prix",
           "second": "Deuxième prix", "third": "Troisième prix",
           "fourth": "Quatrième prix", "fifth": "Cinquième prix",
           "last3f": "Trois premiers chiffres",
           "last3b": "Trois derniers chiffres",
           "last2": "Deux derniers chiffres"},
}
T = {
    "th": {
        "th_title": "ผลสลากกินแบ่งรัฐบาล งวดล่าสุด — ตรวจหวย รางวัลที่ 1 เลขหน้า 3 ตัว เลขท้าย 2 ตัว",
        "th_desc": "ผลสลากกินแบ่งรัฐบาลงวดล่าสุดจากสำนักงานสลากกินแบ่งรัฐบาล (GLO): รางวัลที่ 1 รางวัลข้างเคียง เลขหน้า 3 ตัว เลขท้าย 3 ตัว เลขท้าย 2 ตัว และรางวัลที่ 2–5 ครบทุกรางวัล พร้อมผลย้อนหลัง ตรวจหวยได้ทันที",
        "th_h1": "ผลสลากกินแบ่งรัฐบาล",
        "th_lede": "ตรวจหวยงวดล่าสุด ผลรางวัลครบทุกรางวัลจากสำนักงานสลากกินแบ่งรัฐบาล ออกรางวัลทุกวันที่ 1 และ 16 ของเดือน เวลา 14:30 น.",
        "game_title": "ตรวจหวยสลากกินแบ่งรัฐบาล งวดล่าสุด — ผลรางวัลครบทุกรางวัล",
        "game_h1": "ตรวจหวย สลากกินแบ่งรัฐบาล",
        "game_desc": "ผลสลากกินแบ่งรัฐบาลงวดวันที่ {date}: รางวัลที่ 1 {first} เลขหน้า 3 ตัว {front3} เลขท้าย 3 ตัว {last3} เลขท้าย 2 ตัว {last2} ครบทุกรางวัลที่ 1–5 พร้อมผลย้อนหลัง",
        "latest_draw": "งวดล่าสุด", "next_draw": "งวดถัดไป",
        "schedule": "ออกรางวัลทุกวันที่ 1 และ 16 ของเดือน เริ่มถ่ายทอดสดเวลา 14:30 น. (เวลาไทย) อาจเลื่อนเมื่อตรงกับวันหยุดสำคัญ โปรดยึดประกาศของสำนักงานสลากฯ เป็นหลัก",
        "moved": "งวดนี้เลื่อนจากกำหนดปกติวันที่ 1 หรือ 16 เนื่องจากตรงกับวันสำคัญ",
        "be_note": "วันที่ในประเทศไทยใช้ปีพุทธศักราช (พ.ศ.) ซึ่งมากกว่าปีคริสต์ศักราช (ค.ศ.) อยู่ 543 ปี เช่น พ.ศ. 2569 คือ ค.ศ. 2026",
        "all_prizes": "ผลรางวัลครบทุกรางวัล", "tier": "รางวัล",
        "numbers": "หมายเลขที่ออก", "prize_each": "เงินรางวัลต่อใบ",
        "history": "ผลสลากย้อนหลัง", "date": "งวดวันที่",
        "how": "วิธีตรวจสลาก",
        "how_text": "เทียบเลข 6 หลักบนสลากกับรางวัลที่ 1 และรางวัลที่ 2–5 ให้ตรงทุกหลัก ตรวจเลขหน้า 3 ตัว เลขท้าย 3 ตัว และเลขท้าย 2 ตัวแยกต่างหาก สลากหนึ่งใบอาจถูกรางวัลได้มากกว่าหนึ่งรางวัล เงินรางวัลเป็นอัตราคงที่ ไม่มีการสะสมยอดรางวัลใหญ่ ราคาสลากใบละ 80 บาท ขึ้นเงินรางวัลได้ภายใน 2 ปีนับจากวันออกรางวัล",
        "view_results": "ตรวจผลรางวัลครบทุกรางวัล",
        "source": "แหล่งข้อมูล: สำนักงานสลากกินแบ่งรัฐบาล (ทางการ)",
        "official_prevails": "ผลรางวัลนำมาจากสำนักงานสลากกินแบ่งรัฐบาล (glo.or.th) หากข้อมูลไม่ตรงกัน ให้ยึดผลรางวัลทางการของสำนักงานสลากฯ เป็นสำคัญ โปรดตรวจสลากกับช่องทางทางการอีกครั้งก่อนขึ้นเงินรางวัล",
        "responsible": "สำหรับผู้มีอายุ 18 ปีขึ้นไปเท่านั้น โปรดเล่นอย่างมีความรับผิดชอบ เว็บไซต์นี้เผยแพร่ผลรางวัลเท่านั้น ไม่จำหน่ายสลากและไม่ทำนายเลขที่จะออก",
    },
    "en": {
        "th_title": "Thailand Government Lottery Results — Latest Draw, First Prize, Front 3 & Last 2 Digits",
        "th_desc": "Latest official Thailand Government Lottery (สลากกินแบ่งรัฐบาล) results from the Government Lottery Office (GLO): first prize, adjacent numbers, front 3 digits, last 3 digits, last 2 digits and all 2nd–5th prizes, plus previous draws.",
        "th_h1": "Thailand Government Lottery Results",
        "th_lede": "Winning numbers from the Government Lottery Office (GLO), drawn on the 1st and 16th of each month from 14:30 Bangkok time.",
        "game_title": "Thailand Government Lottery — All Prize Numbers, Latest Draw",
        "game_h1": "Thailand Government Lottery Results",
        "game_desc": "Thailand Government Lottery results for {date}: first prize {first}, front 3 digits {front3}, last 3 digits {last3}, last 2 digits {last2}, plus all 2nd–5th prize numbers and previous draws.",
        "latest_draw": "Latest draw", "next_draw": "Next draw",
        "schedule": "Drawn on the 1st and 16th of each month, broadcast from 14:30 Thailand time (Asia/Bangkok). Draws move when they fall on major holidays — always follow GLO announcements.",
        "moved": "This draw was moved from the usual 1st/16th because of a major holiday.",
        "be_note": "Thai dates use the Buddhist Era year (B.E.), 543 years ahead of the Common Era: B.E. 2569 is 2026 CE.",
        "all_prizes": "All prize numbers", "tier": "Prize",
        "numbers": "Winning numbers", "prize_each": "Prize per ticket",
        "history": "Previous results", "date": "Draw date",
        "how": "How to check your ticket",
        "how_text": "Match all six digits against the first prize and the 2nd–5th prizes, then check the front 3 digits, last 3 digits and last 2 digits separately. One ticket can win more than one prize. Prizes are fixed amounts in baht — there is no growing jackpot. Tickets cost THB 80 and prizes must be claimed within 2 years of the draw.",
        "view_results": "View all prize numbers",
        "source": "Source: Government Lottery Office (official)",
        "official_prevails": "Results are reproduced from the Government Lottery Office (glo.or.th). In case of any discrepancy, the official GLO results prevail. Always confirm your ticket through official channels before claiming a prize.",
        "responsible": "Players aged 18 and over only. Play responsibly. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
    },
    "es": {
        "th_title": "Resultados de la lotería gubernamental de Tailandia — Último sorteo",
        "th_desc": "Últimos resultados oficiales de la lotería gubernamental de Tailandia (สลากกินแบ่งรัฐบาล) de la Government Lottery Office (GLO): primer premio, números vecinos, tres primeras cifras, tres últimas cifras, dos últimas cifras y premios 2.º–5.º, con historial.",
        "th_h1": "Resultados de la lotería de Tailandia",
        "th_lede": "Números ganadores de la Government Lottery Office (GLO), sorteados los días 1 y 16 de cada mes desde las 14:30, hora de Bangkok.",
        "game_title": "Lotería gubernamental de Tailandia — Todos los premios del último sorteo",
        "game_h1": "Lotería gubernamental de Tailandia",
        "game_desc": "Resultados de la lotería gubernamental de Tailandia del {date}: primer premio {first}, tres primeras cifras {front3}, tres últimas cifras {last3}, dos últimas cifras {last2}, con todos los premios e historial.",
        "latest_draw": "Último sorteo", "next_draw": "Próximo sorteo",
        "schedule": "Sorteos los días 1 y 16 de cada mes, desde las 14:30 hora de Tailandia (Asia/Bangkok). Se trasladan si caen en festivos importantes; sigue siempre los anuncios de la GLO.",
        "moved": "Este sorteo se trasladó desde el día 1/16 habitual por un festivo importante.",
        "be_note": "Las fechas tailandesas usan el año budista, 543 años por delante del calendario gregoriano: el año budista 2569 es 2026.",
        "all_prizes": "Todos los números premiados", "tier": "Premio",
        "numbers": "Números ganadores", "prize_each": "Premio por billete",
        "history": "Resultados anteriores", "date": "Fecha del sorteo",
        "how": "Cómo comprobar tu billete",
        "how_text": "Compara las seis cifras con el primer premio y los premios 2.º–5.º, y revisa por separado las tres primeras cifras, las tres últimas y las dos últimas. Un billete puede ganar más de un premio. Los premios son cantidades fijas en bahts, sin bote acumulado. El billete cuesta 80 THB y los premios se reclaman en un plazo de 2 años.",
        "view_results": "Ver todos los premios",
        "source": "Fuente: Government Lottery Office (oficial)",
        "official_prevails": "Los resultados se reproducen desde la Government Lottery Office (glo.or.th). En caso de discrepancia, prevalecen los resultados oficiales de la GLO. Confirma siempre tu billete por los canales oficiales antes de cobrar.",
        "responsible": "Solo para mayores de 18 años. Juega con responsabilidad. Este sitio solo publica resultados: no vendemos billetes ni predecimos números ganadores.",
    },
    "pt": {
        "th_title": "Resultados da loteria governamental da Tailândia — Último sorteio",
        "th_desc": "Últimos resultados oficiais da loteria governamental da Tailândia (สลากกินแบ่งรัฐบาล) do Government Lottery Office (GLO): primeiro prêmio, números vizinhos, três primeiros dígitos, três últimos dígitos, dois últimos dígitos e prêmios do 2.º ao 5.º, com histórico.",
        "th_h1": "Resultados da loteria da Tailândia",
        "th_lede": "Números sorteados pelo Government Lottery Office (GLO), nos dias 1 e 16 de cada mês a partir das 14:30, horário de Bangkok.",
        "game_title": "Loteria governamental da Tailândia — Todos os prêmios do último sorteio",
        "game_h1": "Loteria governamental da Tailândia",
        "game_desc": "Resultados da loteria governamental da Tailândia de {date}: primeiro prêmio {first}, três primeiros dígitos {front3}, três últimos dígitos {last3}, dois últimos dígitos {last2}, com todos os prêmios e histórico.",
        "latest_draw": "Último sorteio", "next_draw": "Próximo sorteio",
        "schedule": "Sorteios nos dias 1 e 16 de cada mês, a partir das 14:30 no horário da Tailândia (Asia/Bangkok). São adiados quando caem em feriados importantes; siga sempre os anúncios do GLO.",
        "moved": "Este sorteio foi transferido do dia 1/16 habitual devido a um feriado importante.",
        "be_note": "As datas tailandesas usam o ano budista, 543 anos à frente do calendário gregoriano: o ano budista 2569 é 2026.",
        "all_prizes": "Todos os números premiados", "tier": "Prêmio",
        "numbers": "Números sorteados", "prize_each": "Prêmio por bilhete",
        "history": "Resultados anteriores", "date": "Data do sorteio",
        "how": "Como conferir seu bilhete",
        "how_text": "Compare os seis dígitos com o primeiro prêmio e os prêmios do 2.º ao 5.º, e confira separadamente os três primeiros dígitos, os três últimos e os dois últimos. Um bilhete pode ganhar mais de um prêmio. Os prêmios são valores fixos em baht, sem jackpot acumulado. O bilhete custa 80 THB e os prêmios devem ser reclamados em até 2 anos.",
        "view_results": "Ver todos os prêmios",
        "source": "Fonte: Government Lottery Office (oficial)",
        "official_prevails": "Os resultados são reproduzidos do Government Lottery Office (glo.or.th). Em caso de divergência, prevalecem os resultados oficiais do GLO. Confirme sempre seu bilhete pelos canais oficiais antes de resgatar um prêmio.",
        "responsible": "Somente para maiores de 18 anos. Jogue com responsabilidade. Este site publica apenas resultados: não vendemos bilhetes nem prevemos números vencedores.",
    },
    "fr": {
        "th_title": "Résultats de la loterie gouvernementale de Thaïlande — Dernier tirage",
        "th_desc": "Derniers résultats officiels de la loterie gouvernementale de Thaïlande (สลากกินแบ่งรัฐบาล) du Government Lottery Office (GLO) : premier prix, numéros voisins, trois premiers chiffres, trois derniers chiffres, deux derniers chiffres et prix du 2e au 5e, avec historique.",
        "th_h1": "Résultats de la loterie thaïlandaise",
        "th_lede": "Numéros gagnants du Government Lottery Office (GLO), tirés les 1er et 16 de chaque mois à partir de 14 h 30, heure de Bangkok.",
        "game_title": "Loterie gouvernementale de Thaïlande — Tous les prix du dernier tirage",
        "game_h1": "Loterie gouvernementale de Thaïlande",
        "game_desc": "Résultats de la loterie gouvernementale de Thaïlande du {date} : premier prix {first}, trois premiers chiffres {front3}, trois derniers chiffres {last3}, deux derniers chiffres {last2}, avec tous les prix et l'historique.",
        "latest_draw": "Dernier tirage", "next_draw": "Prochain tirage",
        "schedule": "Tirages les 1er et 16 de chaque mois, à partir de 14 h 30 heure de Thaïlande (Asia/Bangkok). Ils sont déplacés lors des grands jours fériés ; suivez toujours les annonces du GLO.",
        "moved": "Ce tirage a été déplacé du 1er/16 habituel en raison d'un jour férié important.",
        "be_note": "Les dates thaïlandaises utilisent l'année bouddhique, 543 ans devant le calendrier grégorien : l'année bouddhique 2569 correspond à 2026.",
        "all_prizes": "Tous les numéros gagnants", "tier": "Prix",
        "numbers": "Numéros gagnants", "prize_each": "Gain par ticket",
        "history": "Résultats précédents", "date": "Date du tirage",
        "how": "Comment vérifier votre ticket",
        "how_text": "Comparez les six chiffres au premier prix et aux prix du 2e au 5e, puis vérifiez séparément les trois premiers chiffres, les trois derniers et les deux derniers. Un ticket peut gagner plusieurs prix. Les gains sont des montants fixes en bahts, sans jackpot croissant. Le ticket coûte 80 THB et les gains doivent être réclamés sous 2 ans.",
        "view_results": "Voir tous les prix",
        "source": "Source : Government Lottery Office (officiel)",
        "official_prevails": "Les résultats sont reproduits depuis le Government Lottery Office (glo.or.th). En cas de divergence, les résultats officiels du GLO prévalent. Vérifiez toujours votre ticket par les canaux officiels avant de réclamer un gain.",
        "responsible": "Réservé aux personnes de 18 ans et plus. Jouez de manière responsable. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    be = d.year + 543
    if lang == "th":
        return (f"{WEEKDAYS[lang][d.weekday()]}ที่ {d.day} "
                f"{MONTHS[lang][d.month - 1]} พ.ศ. {be} (ค.ศ. {d.year})")
    if lang == "es":
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year} (año budista {be})")
    if lang == "pt":
        return (f"{WEEKDAYS[lang][d.weekday()]}, {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year} (ano budista {be})")
    if lang == "fr":
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} "
                f"{MONTHS[lang][d.month - 1]} {d.year} (année bouddhique {be})")
    return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} "
            f"{MONTHS[lang][d.month - 1]} {d.year} (B.E. {be})")


def fmt_date_short(iso, lang):
    d = date.fromisoformat(iso)
    if lang == "th":
        return f"{d.day} {MONTHS_TH_SHORT[d.month - 1]} {d.year + 543}"
    return f"{d.day} {MONTHS[lang][d.month - 1][:3]} {d.year}"


def fmt_baht(amount, lang):
    if lang == "th":
        return f"{amount:,} บาท"
    if lang == "en":
        return f"THB {amount:,}"
    grouped = f"{amount:,}".replace(",", "." if lang in ("es", "pt") else " ")
    return f"{grouped} THB"


def next_draw_date(latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    d = date.fromisoformat(latest["date"])
    cand = [date(d.year, d.month, 1), date(d.year, d.month, 16)]
    nxt = d.replace(day=28) + timedelta(days=4)
    cand += [date(nxt.year, nxt.month, 1), date(nxt.year, nxt.month, 16)]
    nominal = min(c for c in cand if c > d).isoformat()
    return NEXT_DRAW_OVERRIDES.get(nominal, nominal)


def lang_prefix(lang):
    return "" if lang == "th" else f"{lang}/"


def page_path(lang, game=None):
    base = f"th/{lang_prefix(lang)}"
    return base + (f"{game}/" if game else "")


def page_paths():
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for game in GAMES:
            paths.append(page_path(lang, game))
    return paths


def prize_map(draw):
    return {p["key"]: p for p in draw["prizes"]}


def summary_html(draw, lang):
    """First-prize balls + headline tiers (home card / game header)."""
    t, pm = T[lang], prize_map(draw)
    balls = "".join(f'<span class="ball">{c}</span>'
                    for c in pm["first"]["numbers"][0])
    rows = "".join(
        f'<p class="meta">{esc(TIER_NAMES[lang][k])}: '
        f'<strong>{esc(" ".join(pm[k]["numbers"]))}</strong> · '
        f'{esc(fmt_baht(pm[k]["prize_baht"], lang))}</p>'
        for k in ("near1", "last3f", "last3b", "last2"))
    return (f'<div class="round-label">{esc(TIER_NAMES[lang]["first"])}: '
            f'<strong>{esc(pm["first"]["numbers"][0])}</strong> · '
            f'{esc(fmt_baht(pm["first"]["prize_baht"], lang))}</div>'
            f'<div class="balls">{balls}</div>{rows}')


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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('th', game)}">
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


def draw_meta_html(lang, latest):
    t = T[lang]
    moved = (f'<p class="meta">{esc(t["moved"])}</p>'
             if date.fromisoformat(latest["date"]).day not in (1, 16) else "")
    return (f'<p class="meta">{esc(t["next_draw"])}: '
            f'{esc(fmt_date(next_draw_date(latest), lang))} · 14:30 '
            f'(Asia/Bangkok)</p>{moved}'
            f'<p class="meta">{esc(t["schedule"])}</p>'
            f'<p class="meta">{esc(t["be_note"])}</p>')


PROVISIONAL_NOTE = {
    'th': 'ตัวเลขจากการถ่ายทอดสดทางโทรทัศน์ รอการยืนยันอย่างเป็นทางการ',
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
    """Homepage/coordinator card (same content as the /th/ home card)."""
    t = T[lang]
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">'
           f'{esc(t["view_results"])}</a>' if link else "")
    name = latest["game_name"] if lang == "th" else latest["game_name_en"]
    return f"""<section class="card">
<h3>{esc(name)}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))}</p>
{summary_html(latest, lang)}{provisional_html(lang, latest)}
{draw_meta_html(lang, latest)}
{btn}
</section>"""


def build_th_home(lang, data):
    t = T[lang]
    latest, _history = data[GAMES[0]]
    card = f"""<section class="card">
<h2>{esc(latest["game_name"] if lang == "th" else latest["game_name_en"])}</h2>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))}</p>
{summary_html(latest, lang)}{provisional_html(lang, latest)}
{draw_meta_html(lang, latest)}
<a class="btn" href="/{page_path(lang, GAMES[0])}">{esc(t["view_results"])}</a>
</section>"""
    return "\n".join([
        head_html(lang, t["th_title"], t["th_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["th_h1"])}</h1><p class="lede">{esc(t["th_lede"])}</p>',
        card, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_game_page(lang, game, latest, history):
    t, pm = T[lang], prize_map(latest)
    desc = t["game_desc"].format(
        date=fmt_date(latest["date"], lang),
        first=pm["first"]["numbers"][0],
        front3=" ".join(pm["last3f"]["numbers"]),
        last3=" ".join(pm["last3b"]["numbers"]),
        last2=pm["last2"]["numbers"][0])
    prize_rows = "".join(
        f'<tr><td>{esc(TIER_NAMES[lang][p["key"]])}</td>'
        f'<td>{esc(" ".join(p["numbers"]))}</td>'
        f'<td class="num">{esc(fmt_baht(p["prize_baht"], lang))}</td></tr>'
        for p in latest["prizes"])
    prize_html = (f'<h2>{esc(t["all_prizes"])}</h2><div class="table-wrap"><table>'
                  f'<thead><tr><th>{esc(t["tier"])}</th>'
                  f'<th>{esc(t["numbers"])}</th>'
                  f'<th class="num">{esc(t["prize_each"])}</th></tr></thead>'
                  f'<tbody>{prize_rows}</tbody></table></div>')
    hist_rows = ""
    for h in history:
        hm = prize_map(h)
        hist_rows += (
            f'<tr><td>{esc(fmt_date_short(h["date"], lang))}</td>'
            f'<td><strong>{esc(hm["first"]["numbers"][0])}</strong></td>'
            f'<td>{esc(" ".join(hm["last3f"]["numbers"]))}</td>'
            f'<td>{esc(" ".join(hm["last3b"]["numbers"]))}</td>'
            f'<td>{esc(hm["last2"]["numbers"][0])}</td></tr>')
    history_html = (
        f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table><thead><tr>'
        f'<th>{esc(t["date"])}</th>'
        f'<th>{esc(TIER_NAMES[lang]["first"])}</th>'
        f'<th>{esc(TIER_NAMES[lang]["last3f"])}</th>'
        f'<th>{esc(TIER_NAMES[lang]["last3b"])}</th>'
        f'<th>{esc(TIER_NAMES[lang]["last2"])}</th></tr></thead>'
        f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, t["game_title"], desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["th_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"])}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))}</p>',
        f'<section class="card">{summary_html(latest, lang)}'
        f'{provisional_html(lang, latest)}'
        f'{draw_meta_html(lang, latest)}</section>',
        prize_html,
        f'<h2>{esc(t["how"])}</h2><p>{esc(t["how_text"])}</p>',
        history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_th_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_th_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "th", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "th", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /th/ pages only (coordinator: homepage + sitemap)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_th_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Thailand pages")


if __name__ == "__main__":
    main()
