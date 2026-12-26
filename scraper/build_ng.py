#!/usr/bin/env python3
"""Generate static Nigeria pages for lotteryspeed.com (site CLI).

build_ng_files(data) returns {repo-relative path: content} for /ng/;
homepage + sitemap assembled elsewhere (NOT by this CLI — shared files
are integrated by the parent, so main() writes /ng/ pages only).
Languages (TD's rule): Hausa first at /ng/..., Yoruba /ng/yo/... and
Igbo /ng/ig/... as further first-choice versions; permanent
second-choice en /ng/en/..., es /ng/es/..., pt /ng/pt/..., fr
/ng/fr/...
Every number rendered comes from scraper JSON — nothing invented.
Staleness: when the newest operator-published result is >3 days old
(the operator blog was ~1 month stale at build time, 2026-12-26), a
prominent notice says so in every language and points to the
operator's site/app/agent for same-day results. Never present these
numbers as today's.
"""
import html
import os
from datetime import date, datetime, time, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _LAGOS = ZoneInfo("Africa/Lagos")
except Exception:  # pragma: no cover
    _LAGOS = timezone(timedelta(hours=1))

SITE = "https://lotteryspeed.com"
GAMES = ["diamond", "peoples", "bingo", "gold", "06", "jackpot"]
# (weekday Mon=0, "HH:MM" Africa/Lagos) — keep in sync with ng_scrape.py
SCHEDULE = {
    "diamond": [(0, "09:45"), (3, "15:45")],
    "peoples": [(0, "12:45"), (3, "09:45")],
    "bingo": [(0, "15:45"), (3, "22:45")],
    "gold": [(1, "09:45"), (4, "15:45")],
    "06": [(1, "12:45"), (5, "20:15")],
    "jackpot": [(1, "15:45"), (4, "20:15")],
}
LANGS = ["ha", "yo", "ig", "en", "es", "pt", "fr"]
HREFLANG = {"ha": "ha-NG", "yo": "yo-NG", "ig": "ig-NG", "en": "en",
            "es": "es", "pt": "pt", "fr": "fr"}
LANG_NAMES = {"ha": "Hausa", "yo": "Yorùbá", "ig": "Igbo",
              "en": "English", "es": "Español", "pt": "Português",
              "fr": "Français"}
STALE_NOTICE_DAYS = 3
MONTHS = {
    "ha": ["Janairu", "Fabrairu", "Maris", "Afrilu", "Mayu", "Yuni",
           "Yuli", "Agusta", "Satumba", "Oktoba", "Nuwamba", "Disamba"],
    "yo": ["Jánúárì", "Fẹ́búárì", "Máàṣì", "Épírì", "Méè", "Júùnù",
           "Júláì", "Ọ́gọ́sìtì", "Sẹ̀tẹ́mbà", "Ọ̀tọ́bà", "Nòfẹ́mbà",
           "Dìsẹ́mbà"],
    "ig": ["Jenụwarị", "Febụwarị", "Maachị", "Eprel", "Mee", "Juun",
           "Julaị", "Ọgọst", "Septemba", "Ọktoba", "Nọvemba", "Disemba"],
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November",
           "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio",
           "julio", "agosto", "septiembre", "octubre", "noviembre",
           "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro",
           "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre",
           "décembre"],
}
WEEKDAYS = {
    "ha": ["Litinin", "Talata", "Laraba", "Alhamis", "Juma'a",
           "Asabar", "Lahadi"],
    "yo": ["Ọjọ́ Ajé", "Ọjọ́ Ìṣẹ́gun", "Ọjọ́rú", "Ọjọ́bọ", "Ọjọ́ Ẹtì",
           "Ọjọ́ Àbámẹ́ta", "Ọjọ́ Àìkú"],
    "ig": ["Mọnde", "Tuzde", "Wenezde", "Tọzde", "Fraide", "Satọde",
           "Sọnde"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes",
           "sábado", "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira",
           "quinta-feira", "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi",
           "samedi", "dimanche"],
}
T = {
    "ha": {
        "ng_title": "Sakamakon Baba Ijebu — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Sakamakon Baba Ijebu (Premier Lotto) na Najeriya: lambobin Winning da Machine na Diamond, Peoples, Bingo, Gold, 06 da Jackpot, tare da ranakun caca da tarihin sakamako.",
        "ng_h1": "Sakamakon Baba Ijebu na Najeriya",
        "ng_lede": "Lambobin Winning da Machine daga Premier Lotto (Baba Ijebu), kamar yadda mai gudanarwa ya wallafa.",
        "results_word": "Sakamako",
        "latest_draw": "Sakamakon baya-bayan nan da mai gudanarwa ya wallafa",
        "next_draw": "Caca na gaba da aka tsara",
        "draw_days": "Ranaku da lokutan caca",
        "history": "Sakamako na baya", "date": "Rana",
        "winning": "Lambobin Winning", "machine": "Lambobin Machine",
        "view_results": "Duba sakamako",
        "source": "Tushe: shafin Premier Lotto (Baba Ijebu) na hukuma",
        "official_prevails": "An kwafi sakamakon daga shafin hukuma na Premier Lotto (Baba Ijebu). Idan akwai bambanci, sakamakon hukuma ne yake da rinjaye. Koyaushe ka tabbatar da tikitinka a wurin mai gudanarwa ko wakili kafin ka karɓi kyauta.",
        "responsible": "Yi caca cikin hankali. Caca ta haramta ga masu ƙasa da shekara 18. Wannan shafi yana wallafa sakamako ne kawai: ba mu sayar da tikiti, ba mu hasashen lambobin nasara.",
        "stale": "Lura: sakamakon baya-bayan nan da mai gudanarwa ya wallafa a shafinsa na hukuma shi ne na {date}. Mai gudanarwa bai wallafa sabon sakamako a can ba tun daga lokacin, don haka sakamakon da ke wannan shafi na iya zama ba na yau ba ne. Don sakamakon yau, duba shafin hukuma na Baba Ijebu, manhajarsa, ko wakili mai lasisi.",
        "how_title": "Yadda ake karanta sakamakon",
        "how_text": "Kowane caca na Baba Ijebu yana fitar da lambobi 5 na Winning da lambobi 5 na Machine daga 1 zuwa 90. Ana nuna su a nan a jerin da mai gudanarwa ya wallafa.",
        "game_title": "Sakamakon Baba Ijebu {game} — Lambobin Winning da Machine",
        "game_h1": "Sakamakon Baba Ijebu {game}",
        "game_desc": "Sakamakon {game} na {date}: Winning {winning}, Machine {machine}. Ranaku da lokutan caca da sakamako na baya.",
    },
    "yo": {
        "ng_title": "Àbájáde Baba Ijebu — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Àbájáde Baba Ijebu (Premier Lotto) ní Nàìjíríà: nọ́mbà Winning àti Machine fún Diamond, Peoples, Bingo, Gold, 06 àti Jackpot, pẹ̀lú ọjọ́ ìfà àti àbájáde àtijọ́.",
        "ng_h1": "Àbájáde Baba Ijebu ní Nàìjíríà",
        "ng_lede": "Nọ́mbà Winning àti Machine láti Premier Lotto (Baba Ijebu), bí olùṣiṣẹ́ ṣe tẹ̀ ẹ́ jáde.",
        "results_word": "Àbájáde",
        "latest_draw": "Àbájáde tuntun jùlọ tí olùṣiṣẹ́ tẹ̀ jáde",
        "next_draw": "Ìfà tó kàn tí a ṣètò",
        "draw_days": "Ọjọ́ àti àkókò ìfà",
        "history": "Àbájáde àtijọ́", "date": "Ọjọ́",
        "winning": "Nọ́mbà Winning", "machine": "Nọ́mbà Machine",
        "view_results": "Wo àbájáde",
        "source": "Orísun: búlọ́ọ̀gù Premier Lotto (Baba Ijebu) ti olùṣiṣẹ́",
        "official_prevails": "A ti da àbájáde wọ̀nyí kọ láti búlọ́ọ̀gù olùṣiṣẹ́ Premier Lotto (Baba Ijebu). Bí ìyàtọ̀ bá wà, àbájáde olùṣiṣẹ́ ni ó ṣe pàtàkì jùlọ. Máa ṣàyẹ̀wò tíkẹ́ẹ̀tì rẹ lọ́dọ̀ olùṣiṣẹ́ tàbí aṣojú kí o tó gba èrè.",
        "responsible": "Ṣeré pẹ̀lú ìfọkànbalẹ̀. Ìfà jẹ́ fún àwọn tó ti pé ọmọ ọdún 18 lọ. Ojú ìwé yìí ń tẹ àbájáde jáde nìkan: a kì í ta tíkẹ́ẹ̀tì, a kì í sọ nọ́mbà tó máa borí tẹ́lẹ̀.",
        "stale": "Àkíyèsí: àbájáde tuntun jùlọ tí olùṣiṣẹ́ tẹ̀ jáde sí búlọ́ọ̀gù rẹ̀ jẹ́ ti {date}. Olùṣiṣẹ́ kò tíì tẹ àbájáde tuntun jáde níbẹ̀ láti ìgbà náà, nítorí náà àbájáde ojú ìwé yìí lè má jẹ́ ti òní. Fún àbájáde òní, wo ojú ìwé Baba Ijebu ti olùṣiṣẹ́, àpù rẹ̀, tàbí aṣojú tó ní ìwé-àṣẹ.",
        "how_title": "Bí a ṣe ń ka àbájáde",
        "how_text": "Ìfà Baba Ijebu kọ̀ọ̀kan ń fa nọ́mbà Winning márùn-ún àti nọ́mbà Machine márùn-ún láti 1 sí 90. A ń fi wọ́n hàn níbí ní ìtòlẹ́sẹẹsẹ tí olùṣiṣẹ́ tẹ̀ jáde.",
        "game_title": "Àbájáde Baba Ijebu {game} — Nọ́mbà Winning àti Machine",
        "game_h1": "Àbájáde Baba Ijebu {game}",
        "game_desc": "Àbájáde {game} ti {date}: Winning {winning}, Machine {machine}. Ọjọ́ àti àkókò ìfà àti àbájáde àtijọ́.",
    },
    "ig": {
        "ng_title": "Nsonaazụ Baba Ijebu — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Nsonaazụ Baba Ijebu (Premier Lotto) na Naịjirịa: ọnụọgụ Winning na Machine nke Diamond, Peoples, Bingo, Gold, 06 na Jackpot, yana ụbọchị ịdọrọ na nsonaazụ gara aga.",
        "ng_h1": "Nsonaazụ Baba Ijebu na Naịjirịa",
        "ng_lede": "Ọnụọgụ Winning na Machine sitere na Premier Lotto (Baba Ijebu), dị ka onye na-arụ ọrụ bipụtara.",
        "results_word": "Nsonaazụ",
        "latest_draw": "Nsonaazụ kachasị ọhụrụ onye na-arụ ọrụ bipụtara",
        "next_draw": "Ịdọrọ na-esote e debere",
        "draw_days": "Ụbọchị na oge ịdọrọ",
        "history": "Nsonaazụ gara aga", "date": "Ụbọchị",
        "winning": "Ọnụọgụ Winning", "machine": "Ọnụọgụ Machine",
        "view_results": "Lee nsonaazụ",
        "source": "Isi mmalite: blọọgụ Premier Lotto (Baba Ijebu) nke onye na-arụ ọrụ",
        "official_prevails": "E depụtaghachiri nsonaazụ ndị a site na blọọgụ onye na-arụ ọrụ Premier Lotto (Baba Ijebu). Ọ bụrụ na e nwere ọdịiche, nsonaazụ onye na-arụ ọrụ ka dị mkpa. Na-enyocha tiketi gị n'aka onye na-arụ ọrụ ma ọ bụ onye nnọchite anya tupu ịnata onyinye.",
        "responsible": "Gwuo egwu n'ụzọ kwesịrị ekwesị. Ịdọrọ bụ maka ndị gbara afọ 18 gbagoro. Peeji a na-ebipụta nsonaazụ naanị: anyị anaghị ere tiketi, anyị anaghị ebu amụma ọnụọgụ mmeri.",
        "stale": "Rịba ama: nsonaazụ kachasị ọhụrụ onye na-arụ ọrụ bipụtara na blọọgụ ya bụ nke {date}. Onye na-arụ ọrụ ebipụtabeghị nsonaazụ ọhụrụ ebe ahụ kemgbe ahụ, ya mere nsonaazụ dị na peeji a nwere ike ọ bụghị nke taa. Maka nsonaazụ taa, lee ebe nrụọrụ weebụ Baba Ijebu nke onye na-arụ ọrụ, ngwa ya, ma ọ bụ onye nnọchite anya nwere ikike.",
        "how_title": "Otu esi agụ nsonaazụ",
        "how_text": "Ịdọrọ Baba Ijebu ọ bụla na-adọrọ ọnụọgụ Winning ise na ọnụọgụ Machine ise site na 1 ruo 90. A na-egosi ha ebe a n'usoro onye na-arụ ọrụ bipụtara.",
        "game_title": "Nsonaazụ Baba Ijebu {game} — Ọnụọgụ Winning na Machine",
        "game_h1": "Nsonaazụ Baba Ijebu {game}",
        "game_desc": "Nsonaazụ {game} nke {date}: Winning {winning}, Machine {machine}. Ụbọchị na oge ịdọrọ na nsonaazụ gara aga.",
    },
    "en": {
        "ng_title": "Baba Ijebu Results — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Baba Ijebu (Premier Lotto) results for Nigeria: Diamond, Peoples, Bingo, Gold, 06 and Jackpot winning and machine numbers, draw days and times, and previous results.",
        "ng_h1": "Nigeria Baba Ijebu Results",
        "ng_lede": "Winning and machine numbers from Premier Lotto (Baba Ijebu), as published by the operator.",
        "results_word": "Results",
        "latest_draw": "Latest result published by the operator",
        "next_draw": "Next scheduled draw",
        "draw_days": "Draw days and times",
        "history": "Previous results", "date": "Date",
        "winning": "Winning numbers", "machine": "Machine numbers",
        "view_results": "View results",
        "source": "Source: Premier Lotto (Baba Ijebu) operator blog",
        "official_prevails": "Results are reproduced from the Premier Lotto (Baba Ijebu) operator blog. In case of any discrepancy, the operator's results prevail. Always check your ticket with the operator or a licensed agent before claiming a prize.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "stale": "Please note: the latest result the operator has published on its blog is dated {date}. The operator has not published newer results there since then, so the results on this page may not be today's. For today's results, check the official Baba Ijebu website, its app, or a licensed agent.",
        "how_title": "How to read the results",
        "how_text": "Each Baba Ijebu draw produces 5 winning numbers and 5 machine numbers from 1 to 90. They are shown here in the order the operator published them.",
        "game_title": "Baba Ijebu {game} Results — Winning and Machine Numbers",
        "game_h1": "Baba Ijebu {game} Results",
        "game_desc": "Latest operator-published {game} result, {date}: winning {winning}, machine {machine}. Draw days and times and previous results.",
    },
    "es": {
        "ng_title": "Resultados Baba Ijebu — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Resultados de Baba Ijebu (Premier Lotto) en Nigeria: números ganadores y de máquina de Diamond, Peoples, Bingo, Gold, 06 y Jackpot, días y horas de sorteo e historial.",
        "ng_h1": "Resultados Baba Ijebu de Nigeria",
        "ng_lede": "Números ganadores y de máquina de Premier Lotto (Baba Ijebu), tal como los publica el operador.",
        "results_word": "Resultados",
        "latest_draw": "Último resultado publicado por el operador",
        "next_draw": "Próximo sorteo programado",
        "draw_days": "Días y horas de sorteo",
        "history": "Resultados anteriores", "date": "Fecha",
        "winning": "Números ganadores", "machine": "Números de máquina",
        "view_results": "Ver resultados",
        "source": "Fuente: blog del operador Premier Lotto (Baba Ijebu)",
        "official_prevails": "Los resultados se reproducen desde el blog del operador Premier Lotto (Baba Ijebu). En caso de discrepancia, prevalecen los resultados del operador. Comprueba siempre tu billete con el operador o un agente autorizado antes de cobrar un premio.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "stale": "Nota: el último resultado que el operador ha publicado en su blog es del {date}. El operador no ha publicado resultados más recientes allí desde entonces, por lo que los resultados de esta página pueden no ser los de hoy. Para los resultados de hoy, consulta el sitio oficial de Baba Ijebu, su aplicación o un agente autorizado.",
        "how_title": "Cómo leer los resultados",
        "how_text": "Cada sorteo de Baba Ijebu produce 5 números ganadores y 5 números de máquina del 1 al 90. Se muestran aquí en el orden publicado por el operador.",
        "game_title": "Resultados Baba Ijebu {game} — Números ganadores y de máquina",
        "game_h1": "Resultados Baba Ijebu {game}",
        "game_desc": "Último resultado de {game} publicado por el operador, {date}: ganadores {winning}, máquina {machine}. Días y horas de sorteo y resultados anteriores.",
    },
    "pt": {
        "ng_title": "Resultados Baba Ijebu — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Resultados Baba Ijebu (Premier Lotto) da Nigéria: números vencedores e de máquina de Diamond, Peoples, Bingo, Gold, 06 e Jackpot, dias e horários de sorteio e histórico.",
        "ng_h1": "Resultados Baba Ijebu da Nigéria",
        "ng_lede": "Números vencedores e de máquina da Premier Lotto (Baba Ijebu), conforme publicados pelo operador.",
        "results_word": "Resultados",
        "latest_draw": "Último resultado publicado pelo operador",
        "next_draw": "Próximo sorteio programado",
        "draw_days": "Dias e horários de sorteio",
        "history": "Resultados anteriores", "date": "Data",
        "winning": "Números vencedores", "machine": "Números de máquina",
        "view_results": "Ver resultados",
        "source": "Fonte: blog do operador Premier Lotto (Baba Ijebu)",
        "official_prevails": "Os resultados são reproduzidos do blog do operador Premier Lotto (Baba Ijebu). Em caso de divergência, prevalecem os resultados do operador. Confira sempre o seu bilhete junto ao operador ou a um agente autorizado antes de resgatar um prêmio.",
        "responsible": "Jogue com responsabilidade. Loterias são proibidas para menores de 18 anos. Este site apenas publica resultados: não vendemos apostas nem prevemos números vencedores.",
        "stale": "Nota: o último resultado que o operador publicou em seu blog é de {date}. O operador não publicou resultados mais recentes lá desde então, portanto os resultados desta página podem não ser os de hoje. Para os resultados de hoje, consulte o site oficial do Baba Ijebu, seu aplicativo ou um agente autorizado.",
        "how_title": "Como ler os resultados",
        "how_text": "Cada sorteio Baba Ijebu produz 5 números vencedores e 5 números de máquina de 1 a 90. Eles são mostrados aqui na ordem publicada pelo operador.",
        "game_title": "Resultados Baba Ijebu {game} — Números vencedores e de máquina",
        "game_h1": "Resultados Baba Ijebu {game}",
        "game_desc": "Último resultado de {game} publicado pelo operador, {date}: vencedores {winning}, máquina {machine}. Dias e horários de sorteio e resultados anteriores.",
    },
    "fr": {
        "ng_title": "Résultats Baba Ijebu — Diamond, Peoples, Bingo, Gold, 06, Jackpot",
        "ng_desc": "Résultats Baba Ijebu (Premier Lotto) du Nigeria : numéros gagnants et de machine de Diamond, Peoples, Bingo, Gold, 06 et Jackpot, jours et heures de tirage et historique.",
        "ng_h1": "Résultats Baba Ijebu du Nigeria",
        "ng_lede": "Numéros gagnants et de machine de Premier Lotto (Baba Ijebu), tels que publiés par l'opérateur.",
        "results_word": "Résultats",
        "latest_draw": "Dernier résultat publié par l'opérateur",
        "next_draw": "Prochain tirage programmé",
        "draw_days": "Jours et heures de tirage",
        "history": "Résultats précédents", "date": "Date",
        "winning": "Numéros gagnants", "machine": "Numéros de machine",
        "view_results": "Voir les résultats",
        "source": "Source : blog de l'opérateur Premier Lotto (Baba Ijebu)",
        "official_prevails": "Les résultats sont reproduits depuis le blog de l'opérateur Premier Lotto (Baba Ijebu). En cas de divergence, les résultats de l'opérateur prévalent. Vérifiez toujours votre ticket auprès de l'opérateur ou d'un agent agréé avant de réclamer un gain.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "stale": "Remarque : le dernier résultat publié par l'opérateur sur son blog date du {date}. L'opérateur n'y a pas publié de résultats plus récents depuis, les résultats de cette page peuvent donc ne pas être ceux d'aujourd'hui. Pour les résultats du jour, consultez le site officiel Baba Ijebu, son application ou un agent agréé.",
        "how_title": "Comment lire les résultats",
        "how_text": "Chaque tirage Baba Ijebu produit 5 numéros gagnants et 5 numéros de machine de 1 à 90. Ils sont affichés ici dans l'ordre publié par l'opérateur.",
        "game_title": "Résultats Baba Ijebu {game} — Numéros gagnants et de machine",
        "game_h1": "Résultats Baba Ijebu {game}",
        "game_desc": "Dernier résultat {game} publié par l'opérateur, {date} : gagnants {winning}, machine {machine}. Jours et heures de tirage et résultats précédents.",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang in ("es", "pt"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} "
            f"{MONTHS[lang][d.month - 1]} {d.year}")


def next_draw(game, now=None):
    """Next scheduled (date, 'HH:MM') in Africa/Lagos."""
    now = now or datetime.now(_LAGOS)
    for add in range(8):
        d = now.date() + timedelta(days=add)
        for weekday, hhmm in sorted(SCHEDULE[game]):
            if d.weekday() != weekday:
                continue
            hh, mm = (int(x) for x in hhmm.split(":"))
            if datetime.combine(d, time(hh, mm), _LAGOS) > now:
                return d.isoformat(), hhmm
    raise AssertionError("no draw in 8 days")  # pragma: no cover


def stale_notice(lang, latest_iso):
    age = (datetime.now(_LAGOS).date()
           - date.fromisoformat(latest_iso)).days
    if age <= STALE_NOTICE_DAYS:
        return ""
    return (f'<p class="meta"><strong>'
            f'{esc(T[lang]["stale"].format(date=fmt_date(latest_iso, lang)))}'
            f'</strong></p>')


def lang_prefix(lang):
    return "" if lang == "ha" else f"{lang}/"


def page_path(lang, game=None):
    base = f"ng/{lang_prefix(lang)}"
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
    win = "".join(f'<span class="ball">{n:02d}</span>'
                  for n in draw["winning"])
    mach = "".join(f'<span class="ball extra">{n:02d}</span>'
                   for n in draw["machine"])
    return (f'<div class="round-label">{esc(t["winning"])}</div>'
            f'<div class="balls">{win}</div>'
            f'<div class="round-label">{esc(t["machine"])}</div>'
            f'<div class="balls">{mach}</div>')


def numbers_text(nums):
    return " ".join(f"{n:02d}" for n in nums)


def head_html(lang, title, desc, path, game=None):
    alternates = "\n".join(
        f'<link rel="alternate" hreflang="{HREFLANG[l]}" '
        f'href="{SITE}/{page_path(l, game)}">'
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
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('ha', game)}">
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>"""


def header_html(lang, game=None):
    links = "".join(
        f'<a href="/{page_path(l, game)}" hreflang="{HREFLANG[l]}"'
        f'{" aria-current=\"true\"" if l == lang else ""}>'
        f'{LANG_NAMES[l]}</a>'
        for l in LANGS)
    return (f'<header class="site"><a class="logo" href="/">'
            f'Lottery<span>Speed</span></a>'
            f'<nav class="lang">{links}</nav></header>')


def footer_html(lang, source_url=None):
    t = T[lang]
    src = (f'<p><a href="{esc(source_url)}" rel="nofollow noopener">'
           f'{esc(t["source"])}</a></p>' if source_url else "")
    return f"""<footer class="site">
<p><span class="age">18+</span>{esc(t["responsible"])}</p>
<p>{esc(t["official_prevails"])}</p>
{src}
<p>© LotterySpeed</p>
</footer>
</body>
</html>"""


def schedule_text(game, lang):
    return ", ".join(f"{WEEKDAYS[lang][wd]} {hhmm}"
                     for wd, hhmm in SCHEDULE[game])


PROVISIONAL_NOTE = {
    'ha': 'Lambobin caca daga watsa shiryen talabijin kai tsaye, ana jiran tabbaci na hukuma',
    'yo': 'Àwọn nọ́mbà láti inú ìfàwọ́rán tẹlifíṣọ̀n lọ́wọ́lọ́wọ́, a ń dúró de ìjẹ́rìí ìjọba',
    'ig': 'Nọmba ndị sitere na nlele telivishọn dị ndụ, na-echere nkwenye gọọmentị',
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
    nd, nt = next_draw(game)
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">'
           f'{esc(t["view_results"])}</a>' if link else "")
    return f"""<section class="card">
<h3>Baba Ijebu {esc(latest["game_name"])} {esc(t["results_word"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · {esc(latest["draw_time"])} (Africa/Lagos)</p>
{balls_html(latest, lang)}{provisional_html(lang, latest)}
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · {nt} (Africa/Lagos)</p>
{btn}
</section>"""


def build_ng_home(lang, data):
    t = T[lang]
    newest = max(data[g][0]["date"] for g in GAMES)
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["ng_title"], t["ng_desc"], page_path(lang)),
        header_html(lang),
        f'<main><h1>{esc(t["ng_h1"])}</h1>'
        f'<p class="lede">{esc(t["ng_lede"])}</p>',
        stale_notice(lang, newest),
        cards,
        f'<h2>{esc(t["how_title"])}</h2><p>{esc(t["how_text"])}</p>',
        "</main>",
        footer_html(lang, "https://blog.babaijebu.ng/category/archived-rs/"),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    title = t["game_title"].format(game=latest["game_name"])
    desc = t["game_desc"].format(
        game=latest["game_name"], date=fmt_date(latest["date"], lang),
        winning=numbers_text(latest["winning"]),
        machine=numbers_text(latest["machine"]))
    nd, nt = next_draw(game)
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td class="num">{esc(h["draw_time"])}</td>'
        f'<td>{esc(numbers_text(h["winning"]))}</td>'
        f'<td>{esc(numbers_text(h["machine"]))}</td></tr>'
        for h in history)
    history_html = (
        f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
        f'<thead><tr><th>{esc(t["date"])}</th><th class="num">'
        f'Africa/Lagos</th><th>{esc(t["winning"])}</th>'
        f'<th>{esc(t["machine"])}</th></tr></thead>'
        f'<tbody>{hist_rows}</tbody></table></div>')
    return "\n".join([
        head_html(lang, title, desc, page_path(lang, game), game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">'
        f'{esc(t["ng_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(t["latest_draw"])}: '
        f'{esc(fmt_date(latest["date"], lang))} · '
        f'{esc(latest["draw_time"])} (Africa/Lagos)</p>',
        stale_notice(lang, latest["date"]),
        f'<section class="card">{balls_html(latest, lang)}'
        f'{provisional_html(lang, latest)}'
        f'<p class="meta">{esc(t["next_draw"])}: '
        f'{esc(fmt_date(nd, lang))} · {nt} (Africa/Lagos) · '
        f'{esc(t["draw_days"])}: {esc(schedule_text(game, lang))} '
        f'(Africa/Lagos)</p></section>',
        f'<h2>{esc(t["how_title"])}</h2><p>{esc(t["how_text"])}</p>',
        history_html, "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_ng_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_ng_home(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files

def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "ng", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "ng", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /ng/ pages only. Homepage + sitemap are shared files
    integrated by the parent — deliberately not touched here."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_ng_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} Nigeria pages "
          "(homepage/sitemap untouched)")


if __name__ == "__main__":
    main()
