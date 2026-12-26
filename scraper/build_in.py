#!/usr/bin/env python3
"""Generate static India pages for lotteryspeed.com (site CLI).

CLI: python3 build_in.py - writes only /in/ pages from data/in/.
Homepage + sitemap are NOT touched here (parent build wires IN in).
Lambda copy at lambda/build_in.py; keep in sync.

build_in_files(data) returns {repo-relative path: content} for /in/;
homepage + sitemap are assembled by the parent build (not here).
Site copy at site/scraper/build_in.py adds a local CLI that writes
only /in/ pages.

Languages (TD's rule): Hindi hi-IN first at /in/...; permanent
second-choice en /in/en/..., es /in/es/..., pt /in/pt/...,
fr /in/fr/...; plus Malayalam /in/ml/... (Kerala's own language,
added because Kerala pages are the core content). x-default = Hindi.

Content: seven Kerala weekly lotteries (one per weekday, 15:00 IST,
fixed prizes, ticket-number results from official LOTIS PDFs), a
Kerala hub page (latest draw overall + this week's results), and a
Nagaland Dear info page (no numbers: official gazette source not yet
verifiable as text — see in_scrape.py docstring; the page links to
the official Nagaland results). Every number rendered comes from
scraper JSON — nothing invented.
"""
import html
import os
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _IST = ZoneInfo("Asia/Kolkata")
except Exception:
    _IST = timezone.utc

SITE = "https://lotteryspeed.com"
GAMES = ["bhagyathara", "sthree-sakthi", "dhanalekshmi", "karunya-plus",
         "suvarna-keralam", "karunya", "samrudhi"]  # Mon..Sun
EXTRA_PAGES = ["kerala-lottery", "nagaland-dear-lottery"]
WEEKDAY = {"bhagyathara": 0, "sthree-sakthi": 1, "dhanalekshmi": 2,
           "karunya-plus": 3, "suvarna-keralam": 4, "karunya": 5,
           "samrudhi": 6}
GAME_CODE = {"bhagyathara": "BT", "sthree-sakthi": "SS",
             "dhanalekshmi": "DL", "karunya-plus": "KN",
             "suvarna-keralam": "SK", "karunya": "KR", "samrudhi": "SM"}
# Local-script game names (Hindi / Malayalam); other languages use the
# official English name from the scraper JSON.
GAME_LOCAL = {
    "hi": {"bhagyathara": "भाग्यतारा", "sthree-sakthi": "स्त्री शक्ति",
           "dhanalekshmi": "धनलक्ष्मी", "karunya-plus": "करुणा प्लस",
           "suvarna-keralam": "सुवर्ण केरलम्", "karunya": "करुणा",
           "samrudhi": "समृद्धि"},
    "ml": {"bhagyathara": "ഭാഗ്യതാര", "sthree-sakthi": "സ്ത്രീശക്തി",
           "dhanalekshmi": "ധനലക്ഷ്മി", "karunya-plus": "കാരുണ്യ പ്ലസ്",
           "suvarna-keralam": "സുവർണ്ണ കേരളം", "karunya": "കാരുണ്യ",
           "samrudhi": "സമൃദ്ധി"},
}
LANGS = ["hi", "en", "es", "pt", "fr", "ml"]
HREFLANG = {"hi": "hi-IN", "en": "en", "es": "es", "pt": "pt",
            "fr": "fr", "ml": "ml-IN"}
LANG_NAMES = {"hi": "हिन्दी", "en": "English", "es": "Español",
              "pt": "Português", "fr": "Français", "ml": "മലയാളം"}
MONTHS = {
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई",
           "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
           "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
    "ml": ["ജനുവരി", "ഫെബ്രുവരി", "മാർച്ച്", "ഏപ്രിൽ", "മേയ്", "ജൂൺ",
           "ജൂലൈ", "ഓഗസ്റ്റ്", "സെപ്റ്റംബർ", "ഒക്ടോബർ", "നവംബർ", "ഡിസംബർ"],
}
WEEKDAYS = {
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
           "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
           "dimanche"],
    "ml": ["തിങ്കളാഴ്ച", "ചൊവ്വാഴ്ച", "ബുധനാഴ്ച", "വ്യാഴാഴ്ച",
           "വെള്ളിയാഴ്ച", "ശനിയാഴ്ച", "ഞായറാഴ്ച"],
}
CRORE_LAKH = {"hi": ("करोड़", "लाख"), "en": ("crore", "lakh"),
              "es": ("crore", "lakh"), "pt": ("crore", "lakh"),
              "fr": ("crore", "lakh"), "ml": ("കോടി", "ലക്ഷം")}

T = {
    "hi": {
        "in_title": "केरल लॉटरी परिणाम आज — Kerala Lottery Result Today, सभी साप्ताहिक ड्रॉ",
        "in_desc": "केरल लॉटरी परिणाम (kerala lottery result today): करुणा, सुवर्ण केरलम्, भाग्यतारा, स्त्री शक्ति, धनलक्ष्मी, करुणा प्लस और समृद्धि के आधिकारिक विजेता टिकट नंबर, पहला इनाम ₹1 करोड़, रोज़ दोपहर 3 बजे का ड्रॉ।",
        "in_h1": "भारत लॉटरी परिणाम — केरल लॉटरी",
        "in_lede": "केरल राज्य लॉटरी के आधिकारिक परिणाम, हर ड्रॉ के बाद तेज़ी से प्रकाशित। रोज़ दोपहर 3:00 बजे (IST) एक साप्ताहिक लॉटरी का ड्रॉ होता है, पहला इनाम ₹1 करोड़।",
        "kerala_title": "केरल लॉटरी परिणाम आज — Kerala Lottery Result Today 3 PM",
        "kerala_desc": "आज का केरल लॉटरी परिणाम: पहला इनाम विजेता टिकट नंबर, सांत्वना इनाम, दूसरा व तीसरा इनाम और अंतिम अंकों वाले इनाम। आधिकारिक LOTIS परिणाम पत्र से।",
        "kerala_h1": "केरल लॉटरी परिणाम आज",
        "nagaland_title": "नागालैंड डियर लॉटरी परिणाम — Dear Lottery 1 PM और 8 PM",
        "nagaland_desc": "नागालैंड डियर लॉटरी (Lottery Sambad) के ड्रॉ दोपहर 1:00 और रात 8:00 बजे होते हैं; शाम 6:00 बजे का ड्रॉ सिक्किम का है। आधिकारिक परिणाम नागालैंड राज्य लॉटरी निदेशालय की वेबसाइट पर देखें।",
        "nagaland_h1": "नागालैंड डियर लॉटरी परिणाम",
        "nagaland_body": "नागालैंड राज्य लॉटरी के डियर ड्रॉ रोज़ दोपहर 1:00 बजे और रात 8:00 बजे (IST) होते हैं। शाम 6:00 बजे का डियर ड्रॉ नागालैंड का नहीं, सिक्किम राज्य लॉटरी का है। हम अभी यहाँ डियर लॉटरी के नंबर प्रकाशित नहीं कर रहे हैं, क्योंकि आधिकारिक परिणाम गज़ट स्कैन किए हुए PDF में आता है और गलत टिकट नंबर छापने का जोखिम हम नहीं लेते। आधिकारिक परिणाम नीचे दिए लिंक पर नागालैंड राज्य लॉटरी निदेशालय की वेबसाइट पर देखें और इनाम का दावा करने से पहले सरकारी गज़ट से मिलान करें।",
        "official_nagaland": "आधिकारिक नागालैंड परिणाम (nagalandlotteries.com)",
        "latest_draw": "ताज़ा ड्रॉ", "draw": "ड्रॉ", "next_draw": "अगला ड्रॉ",
        "first_prize": "पहला इनाम", "consolation": "सांत्वना इनाम",
        "second_prize": "दूसरा इनाम", "third_prize": "तीसरा इनाम",
        "ending_tiers": "अंतिम अंकों वाले इनाम",
        "ending_note": "चौथे से नौवें इनाम में टिकट के अंतिम 4 अंक मिलाए जाते हैं — सीरीज़ कोई भी हो।",
        "consolation_note": "पहले इनाम का वही 6-अंकों का नंबर बाकी 11 सीरीज़ में सांत्वना इनाम जीतता है।",
        "history": "पिछले परिणाम", "date": "तारीख़", "ticket": "विजेता टिकट",
        "place": "बिका स्थान", "prize": "इनाम", "view_results": "परिणाम देखें",
        "schedule": "साप्ताहिक ड्रॉ कार्यक्रम (रोज़ दोपहर 3:00 बजे IST)",
        "week_results": "इस हफ़्ते के केरल लॉटरी परिणाम",
        "how_check": "अपना टिकट कैसे जाँचें",
        "how_check_body": "पहले, दूसरे और तीसरे इनाम में पूरी सीरीज़ और 6-अंकों का नंबर दोनों मिलना चाहिए (जैसे KS 322697)। सांत्वना इनाम में वही 6 अंक बाकी सीरीज़ में जीतते हैं। चौथे से नौवें इनाम में केवल अंतिम 4 अंक मिलाए जाते हैं। इनाम का दावा करने से पहले विजेता नंबरों का मिलान केरल सरकार गज़ट में प्रकाशित आधिकारिक परिणाम से करें और टिकट 90 दिनों के भीतर जमा करें।",
        "malayalam_terms": "मलयालम में: കേരള ഭാഗ്യക്കുറി ഫലം (केरल लॉटरी परिणाम), ഒന്നാം സമ്മാനം (पहला इनाम), സാന്ത്വന സമ്മാനം (सांत्वना इनाम)।",
        "source": "स्रोत: केरल राज्य लॉटरी निदेशालय — LOTIS (आधिकारिक)",
        "official_doc": "आधिकारिक परिणाम PDF देखें",
        "official_prevails": "परिणाम केरल राज्य लॉटरी निदेशालय के आधिकारिक LOTIS पोर्टल (lotteryagent.kerala.gov.in) से लिए गए हैं। किसी अंतर की स्थिति में केरल सरकार गज़ट में प्रकाशित आधिकारिक परिणाम ही मान्य होगा। इनाम का दावा करने से पहले हमेशा अपना टिकट आधिकारिक परिणाम से जाँचें। लॉटरी की उपलब्धता राज्य के नियमों पर निर्भर करती है — अपने राज्य के नियम देखें।",
        "responsible": "ज़िम्मेदारी से खेलें। लॉटरी केवल 18 वर्ष या उससे अधिक आयु के वयस्कों के लिए है। यह साइट केवल परिणाम प्रकाशित करती है — हम टिकट नहीं बेचते और विजेता नंबरों की भविष्यवाणी नहीं करते।",
        "game_title": "{local} लॉटरी परिणाम ({game}) — विजेता टिकट नंबर",
        "game_desc": "{game} ({code}) का ताज़ा केरल लॉटरी परिणाम, {date}: पहला इनाम {ticket} ({amount})। सांत्वना, दूसरा व तीसरा इनाम, अंतिम अंकों वाले इनाम और पिछले परिणाम।",
        "game_h1": "{local} लॉटरी परिणाम",
        "draw_day": "ड्रॉ का दिन", "ist": "भारतीय समय (IST)",
    },
    "en": {
        "in_title": "Kerala Lottery Result Today — India Lottery Results, All Weekly Draws",
        "in_desc": "Kerala lottery result today: official winning ticket numbers for Karunya, Suvarna Keralam, Bhagyathara, Sthree Sakthi, Dhanalekshmi, Karunya Plus and Samrudhi. ₹1 crore first prize, drawn daily at 3:00 PM IST.",
        "in_h1": "India Lottery Results — Kerala Lottery",
        "in_lede": "Official Kerala State Lotteries results, published fast after every draw. One weekly lottery is drawn daily at 3:00 PM IST, with a ₹1 crore first prize.",
        "kerala_title": "Kerala Lottery Result Today — 3 PM Winning Ticket Numbers",
        "kerala_desc": "Today's Kerala lottery result: first prize winning ticket, consolation prize, 2nd and 3rd prizes and ending-number prizes, from the official LOTIS result sheet.",
        "kerala_h1": "Kerala Lottery Result Today",
        "nagaland_title": "Nagaland Dear Lottery Results — 1 PM and 8 PM Draws",
        "nagaland_desc": "Nagaland Dear Lottery (Lottery Sambad) draws at 1:00 PM and 8:00 PM IST; the 6:00 PM draw is Sikkim's. See official results on the Directorate of Nagaland State Lotteries website.",
        "nagaland_h1": "Nagaland Dear Lottery Results",
        "nagaland_body": "The Nagaland State Lotteries Dear draws are held daily at 1:00 PM and 8:00 PM IST. The 6:00 PM Dear draw belongs to Sikkim State Lotteries, not Nagaland. We do not publish Dear lottery numbers here yet, because the official result gazette is a scanned PDF and we will not risk printing a wrong ticket number. Check the official results at the Directorate of Nagaland State Lotteries link below, and verify against the government gazette before claiming a prize.",
        "official_nagaland": "Official Nagaland results (nagalandlotteries.com)",
        "latest_draw": "Latest draw", "draw": "Draw", "next_draw": "Next draw",
        "first_prize": "1st Prize", "consolation": "Consolation Prize",
        "second_prize": "2nd Prize", "third_prize": "3rd Prize",
        "ending_tiers": "Ending-number prizes",
        "ending_note": "4th to 9th prizes match the last 4 digits of the ticket, in any series.",
        "consolation_note": "The same 6-digit number as the 1st prize, in the other 11 series, wins the consolation prize.",
        "history": "Previous results", "date": "Date", "ticket": "Winning ticket",
        "place": "Sold in", "prize": "Prize", "view_results": "View results",
        "schedule": "Weekly draw schedule (daily 3:00 PM IST)",
        "week_results": "This week's Kerala lottery results",
        "how_check": "How to check your ticket",
        "how_check_body": "For the 1st, 2nd and 3rd prizes the full series and 6-digit number must match (for example KS 322697). The consolation prize pays the same 6 digits in the other series. The 4th to 9th prizes match only the last 4 digits. Before claiming, verify the winning numbers with the results published in the Kerala Government Gazette and surrender the winning ticket within 90 days.",
        "malayalam_terms": "In Malayalam: കേരള ഭാഗ്യക്കുറി ഫലം (Kerala lottery result), ഒന്നാം സമ്മാനം (first prize), സാന്ത്വന സമ്മാനം (consolation prize).",
        "source": "Source: Directorate of Kerala State Lotteries — LOTIS (official)",
        "official_doc": "View the official result PDF",
        "official_prevails": "Results are reproduced from the official LOTIS portal of the Directorate of Kerala State Lotteries (lotteryagent.kerala.gov.in). In case of any discrepancy, the results published in the Kerala Government Gazette prevail. Always check your ticket against the official result before claiming a prize. Lottery availability depends on state rules — check the rules in your state.",
        "responsible": "Play responsibly. Lottery games are for players aged 18 and over. This site publishes results only — we do not sell tickets and we do not predict winning numbers.",
        "game_title": "{game} Lottery Results — Winning Ticket Numbers",
        "game_desc": "Latest {game} ({code}) Kerala lottery result, {date}: 1st prize {ticket} ({amount}). Consolation, 2nd and 3rd prizes, ending-number prizes and previous results.",
        "game_h1": "{game} Lottery Results",
        "draw_day": "Draw day", "ist": "India time (IST)",
    },
    "es": {
        "in_title": "Resultados de la lotería de Kerala hoy — Lotería de la India",
        "in_desc": "Resultado de hoy de la lotería de Kerala: números de billete ganadores oficiales de Karunya, Suvarna Keralam, Bhagyathara, Sthree Sakthi, Dhanalekshmi, Karunya Plus y Samrudhi. Primer premio de ₹1 crore, sorteo diario a las 15:00 IST.",
        "in_h1": "Resultados de la lotería de la India — Kerala",
        "in_lede": "Resultados oficiales de Kerala State Lotteries, publicados rápidamente tras cada sorteo. Cada día a las 15:00 IST se sortea una lotería semanal, con un primer premio de ₹1 crore.",
        "kerala_title": "Resultado de la lotería de Kerala hoy — Billetes ganadores 15:00",
        "kerala_desc": "Resultado de hoy de la lotería de Kerala: billete del primer premio, premio de consolación, 2.º y 3.er premios y premios por terminación, desde la hoja oficial LOTIS.",
        "kerala_h1": "Resultado de la lotería de Kerala hoy",
        "nagaland_title": "Resultados Dear Lottery de Nagaland — Sorteos 13:00 y 20:00",
        "nagaland_desc": "Los sorteos Dear de Nagaland (Lottery Sambad) son a las 13:00 y 20:00 IST; el de las 18:00 es de Sikkim. Consulta los resultados oficiales en la web de la Dirección de Loterías de Nagaland.",
        "nagaland_h1": "Resultados Dear Lottery de Nagaland",
        "nagaland_body": "Los sorteos Dear de Nagaland State Lotteries se celebran a diario a las 13:00 y 20:00 IST. El sorteo Dear de las 18:00 pertenece a Sikkim State Lotteries, no a Nagaland. Aún no publicamos aquí los números Dear, porque la gaceta oficial de resultados es un PDF escaneado y no queremos arriesgar un número de billete erróneo. Consulta los resultados oficiales en el enlace de la Dirección de Loterías de Nagaland y verifica con la gaceta del gobierno antes de cobrar un premio.",
        "official_nagaland": "Resultados oficiales de Nagaland (nagalandlotteries.com)",
        "latest_draw": "Último sorteo", "draw": "Sorteo", "next_draw": "Próximo sorteo",
        "first_prize": "1.er premio", "consolation": "Premio de consolación",
        "second_prize": "2.º premio", "third_prize": "3.er premio",
        "ending_tiers": "Premios por terminación",
        "ending_note": "Del 4.º al 9.º premio coinciden las últimas 4 cifras del billete, en cualquier serie.",
        "consolation_note": "El mismo número de 6 cifras del 1.er premio, en las otras 11 series, gana el premio de consolación.",
        "history": "Resultados anteriores", "date": "Fecha", "ticket": "Billete ganador",
        "place": "Vendido en", "prize": "Premio", "view_results": "Ver resultados",
        "schedule": "Calendario semanal (diario 15:00 IST)",
        "week_results": "Resultados de Kerala de esta semana",
        "how_check": "Cómo comprobar tu billete",
        "how_check_body": "Para el 1.er, 2.º y 3.er premios deben coincidir la serie completa y el número de 6 cifras (por ejemplo KS 322697). El premio de consolación paga las mismas 6 cifras en las demás series. Del 4.º al 9.º premio solo coinciden las últimas 4 cifras. Antes de cobrar, verifica los números con los resultados publicados en la Gaceta del Gobierno de Kerala y entrega el billete ganador en 90 días.",
        "malayalam_terms": "En malayalam: കേരള ഭാഗ്യക്കുറി ഫലം (resultado de la lotería de Kerala), ഒന്നാം സമ്മാനം (primer premio), സാന്ത്വന സമ്മാനം (premio de consolación).",
        "source": "Fuente: Dirección de Kerala State Lotteries — LOTIS (oficial)",
        "official_doc": "Ver el PDF oficial de resultados",
        "official_prevails": "Los resultados se reproducen desde el portal oficial LOTIS de la Dirección de Kerala State Lotteries (lotteryagent.kerala.gov.in). En caso de discrepancia, prevalecen los resultados publicados en la Gaceta del Gobierno de Kerala. Comprueba siempre tu billete con el resultado oficial antes de cobrar. La disponibilidad de la lotería depende de las normas de cada estado.",
        "responsible": "Juega con responsabilidad. Los sorteos son para mayores de 18 años. Este sitio solo publica resultados: no vendemos boletos ni predecimos números ganadores.",
        "game_title": "Resultados {game} — Billetes ganadores de Kerala",
        "game_desc": "Último resultado {game} ({code}) de la lotería de Kerala, {date}: 1.er premio {ticket} ({amount}). Consolación, 2.º y 3.er premios, premios por terminación y resultados anteriores.",
        "game_h1": "Resultados {game}",
        "draw_day": "Día de sorteo", "ist": "hora de la India (IST)",
    },
    "pt": {
        "in_title": "Resultado da loteria de Kerala hoje — Loteria da Índia",
        "in_desc": "Resultado de hoje da loteria de Kerala: bilhetes vencedores oficiais de Karunya, Suvarna Keralam, Bhagyathara, Sthree Sakthi, Dhanalekshmi, Karunya Plus e Samrudhi. Primeiro prémio de ₹1 crore, sorteio diário às 15:00 IST.",
        "in_h1": "Resultados da loteria da Índia — Kerala",
        "in_lede": "Resultados oficiais da Kerala State Lotteries, publicados rapidamente após cada sorteio. Todos os dias às 15:00 IST é sorteada uma loteria semanal, com primeiro prémio de ₹1 crore.",
        "kerala_title": "Resultado da loteria de Kerala hoje — Bilhetes vencedores 15:00",
        "kerala_desc": "Resultado de hoje da loteria de Kerala: bilhete do primeiro prémio, prémio de consolação, 2.º e 3.º prémios e prémios por terminação, da folha oficial LOTIS.",
        "kerala_h1": "Resultado da loteria de Kerala hoje",
        "nagaland_title": "Resultados Dear Lottery de Nagaland — Sorteios 13:00 e 20:00",
        "nagaland_desc": "Os sorteios Dear de Nagaland (Lottery Sambad) são às 13:00 e 20:00 IST; o das 18:00 é de Sikkim. Veja os resultados oficiais no site da Direção de Loterias de Nagaland.",
        "nagaland_h1": "Resultados Dear Lottery de Nagaland",
        "nagaland_body": "Os sorteios Dear da Nagaland State Lotteries realizam-se diariamente às 13:00 e 20:00 IST. O sorteio Dear das 18:00 pertence à Sikkim State Lotteries, não a Nagaland. Ainda não publicamos aqui os números Dear, porque a gazeta oficial de resultados é um PDF digitalizado e não queremos arriscar um número de bilhete errado. Consulte os resultados oficiais no link da Direção de Loterias de Nagaland e confirme na gazeta do governo antes de reclamar um prémio.",
        "official_nagaland": "Resultados oficiais de Nagaland (nagalandlotteries.com)",
        "latest_draw": "Último sorteio", "draw": "Sorteio", "next_draw": "Próximo sorteio",
        "first_prize": "1.º prémio", "consolation": "Prémio de consolação",
        "second_prize": "2.º prémio", "third_prize": "3.º prémio",
        "ending_tiers": "Prémios por terminação",
        "ending_note": "Do 4.º ao 9.º prémio coincidem os últimos 4 dígitos do bilhete, em qualquer série.",
        "consolation_note": "O mesmo número de 6 dígitos do 1.º prémio, nas outras 11 séries, ganha o prémio de consolação.",
        "history": "Resultados anteriores", "date": "Data", "ticket": "Bilhete vencedor",
        "place": "Vendido em", "prize": "Prémio", "view_results": "Ver resultados",
        "schedule": "Calendário semanal (diário 15:00 IST)",
        "week_results": "Resultados de Kerala desta semana",
        "how_check": "Como verificar o seu bilhete",
        "how_check_body": "Para o 1.º, 2.º e 3.º prémios, a série completa e o número de 6 dígitos têm de coincidir (por exemplo KS 322697). O prémio de consolação paga os mesmos 6 dígitos nas outras séries. Do 4.º ao 9.º prémio coincidem apenas os últimos 4 dígitos. Antes de reclamar, confirme os números com os resultados publicados na Gazeta do Governo de Kerala e entregue o bilhete vencedor em 90 dias.",
        "malayalam_terms": "Em malaiala: കേരള ഭാഗ്യക്കുറി ഫലം (resultado da loteria de Kerala), ഒന്നാം സമ്മാനം (primeiro prémio), സാന്ത്വന സമ്മാനം (prémio de consolação).",
        "source": "Fonte: Direção da Kerala State Lotteries — LOTIS (oficial)",
        "official_doc": "Ver o PDF oficial de resultados",
        "official_prevails": "Os resultados são reproduzidos do portal oficial LOTIS da Direção da Kerala State Lotteries (lotteryagent.kerala.gov.in). Em caso de divergência, prevalecem os resultados publicados na Gazeta do Governo de Kerala. Verifique sempre o seu bilhete com o resultado oficial antes de reclamar. A disponibilidade da loteria depende das regras de cada estado.",
        "responsible": "Jogue com responsabilidade. Os sorteios são para maiores de 18 anos. Este site apenas publica resultados: não vendemos bilhetes nem prevemos números vencedores.",
        "game_title": "Resultados {game} — Bilhetes vencedores de Kerala",
        "game_desc": "Último resultado {game} ({code}) da loteria de Kerala, {date}: 1.º prémio {ticket} ({amount}). Consolação, 2.º e 3.º prémios, prémios por terminação e resultados anteriores.",
        "game_h1": "Resultados {game}",
        "draw_day": "Dia de sorteio", "ist": "hora da Índia (IST)",
    },
    "fr": {
        "in_title": "Résultats de la loterie du Kerala aujourd'hui — Loterie indienne",
        "in_desc": "Résultat du jour de la loterie du Kerala : billets gagnants officiels de Karunya, Suvarna Keralam, Bhagyathara, Sthree Sakthi, Dhanalekshmi, Karunya Plus et Samrudhi. Premier prix de ₹1 crore, tirage quotidien à 15h00 IST.",
        "in_h1": "Résultats de la loterie indienne — Kerala",
        "in_lede": "Résultats officiels de Kerala State Lotteries, publiés rapidement après chaque tirage. Chaque jour à 15h00 IST, une loterie hebdomadaire est tirée, avec un premier prix de ₹1 crore.",
        "kerala_title": "Résultat de la loterie du Kerala aujourd'hui — Billets gagnants 15h00",
        "kerala_desc": "Résultat du jour de la loterie du Kerala : billet du premier prix, prix de consolation, 2e et 3e prix et prix par terminaison, depuis la feuille officielle LOTIS.",
        "kerala_h1": "Résultat de la loterie du Kerala aujourd'hui",
        "nagaland_title": "Résultats Dear Lottery du Nagaland — Tirages 13h00 et 20h00",
        "nagaland_desc": "Les tirages Dear du Nagaland (Lottery Sambad) ont lieu à 13h00 et 20h00 IST ; celui de 18h00 est celui du Sikkim. Voir les résultats officiels sur le site de la Direction des loteries du Nagaland.",
        "nagaland_h1": "Résultats Dear Lottery du Nagaland",
        "nagaland_body": "Les tirages Dear de Nagaland State Lotteries ont lieu chaque jour à 13h00 et 20h00 IST. Le tirage Dear de 18h00 appartient à Sikkim State Lotteries, pas au Nagaland. Nous ne publions pas encore les numéros Dear ici, car la gazette officielle des résultats est un PDF scanné et nous ne voulons pas risquer un numéro de billet erroné. Consultez les résultats officiels via le lien de la Direction des loteries du Nagaland et vérifiez avec la gazette du gouvernement avant de réclamer un gain.",
        "official_nagaland": "Résultats officiels du Nagaland (nagalandlotteries.com)",
        "latest_draw": "Dernier tirage", "draw": "Tirage", "next_draw": "Prochain tirage",
        "first_prize": "1er prix", "consolation": "Prix de consolation",
        "second_prize": "2e prix", "third_prize": "3e prix",
        "ending_tiers": "Prix par terminaison",
        "ending_note": "Du 4e au 9e prix, les 4 derniers chiffres du billet doivent correspondre, dans n'importe quelle série.",
        "consolation_note": "Le même numéro à 6 chiffres que le 1er prix, dans les 11 autres séries, gagne le prix de consolation.",
        "history": "Résultats précédents", "date": "Date", "ticket": "Billet gagnant",
        "place": "Vendu à", "prize": "Prix", "view_results": "Voir les résultats",
        "schedule": "Calendrier hebdomadaire (quotidien 15h00 IST)",
        "week_results": "Résultats du Kerala cette semaine",
        "how_check": "Comment vérifier votre billet",
        "how_check_body": "Pour les 1er, 2e et 3e prix, la série complète et le numéro à 6 chiffres doivent correspondre (par exemple KS 322697). Le prix de consolation paie les mêmes 6 chiffres dans les autres séries. Du 4e au 9e prix, seuls les 4 derniers chiffres comptent. Avant de réclamer, vérifiez les numéros avec les résultats publiés dans la Gazette du gouvernement du Kerala et remettez le billet gagnant sous 90 jours.",
        "malayalam_terms": "En malayalam : കേരള ഭാഗ്യക്കുറി ഫലം (résultat de la loterie du Kerala), ഒന്നാം സമ്മാനം (premier prix), സാന്ത്വന സമ്മാനം (prix de consolation).",
        "source": "Source : Direction de Kerala State Lotteries — LOTIS (officiel)",
        "official_doc": "Voir le PDF officiel des résultats",
        "official_prevails": "Les résultats sont reproduits depuis le portail officiel LOTIS de la Direction de Kerala State Lotteries (lotteryagent.kerala.gov.in). En cas de divergence, les résultats publiés dans la Gazette du gouvernement du Kerala prévalent. Vérifiez toujours votre billet avec le résultat officiel avant de réclamer un gain. La disponibilité de la loterie dépend des règles de chaque État.",
        "responsible": "Jouez de manière responsable. Les jeux de loterie sont réservés aux personnes de 18 ans et plus. Ce site publie uniquement des résultats — nous ne vendons pas de tickets et nous ne prédisons pas les numéros gagnants.",
        "game_title": "Résultats {game} — Billets gagnants du Kerala",
        "game_desc": "Dernier résultat {game} ({code}) de la loterie du Kerala, {date} : 1er prix {ticket} ({amount}). Consolation, 2e et 3e prix, prix par terminaison et résultats précédents.",
        "game_h1": "Résultats {game}",
        "draw_day": "Jour de tirage", "ist": "heure de l'Inde (IST)",
    },
    "ml": {
        "in_title": "കേരള ഭാഗ്യക്കുറി ഫലം ഇന്ന് — Kerala Lottery Result Today",
        "in_desc": "ഇന്നത്തെ കേരള ഭാഗ്യക്കുറി ഫലം: കാരുണ്യ, സുവർണ്ണ കേരളം, ഭാഗ്യതാര, സ്ത്രീശക്തി, ധനലക്ഷ്മി, കാരുണ്യ പ്ലസ്, സമൃദ്ധി എന്നിവയുടെ ഔദ്യോഗിക വിജയി ടിക്കറ്റ് നമ്പറുകൾ. ഒന്നാം സമ്മാനം ₹1 കോടി, എല്ലാ ദിവസവും ഉച്ചയ്ക്ക് 3:00 മണിക്ക് നറുക്കെടുപ്പ്.",
        "in_h1": "ഇന്ത്യ ഭാഗ്യക്കുറി ഫലം — കേരള ഭാഗ്യക്കുറി",
        "in_lede": "കേരള സംസ്ഥാന ഭാഗ്യക്കുറി വകുപ്പിന്റെ ഔദ്യോഗിക ഫലങ്ങൾ, ഓരോ നറുക്കെടുപ്പിനും ശേഷം വേഗത്തിൽ പ്രസിദ്ധീകരിക്കുന്നു. എല്ലാ ദിവസവും ഉച്ചയ്ക്ക് 3:00 മണിക്ക് (IST) ഒരു വാരാന്ത ഭാഗ്യക്കുറി നറുക്കെടുക്കുന്നു, ഒന്നാം സമ്മാനം ₹1 കോടി.",
        "kerala_title": "കേരള ഭാഗ്യക്കുറി ഫലം ഇന്ന് — Kerala Lottery Result Today 3 PM",
        "kerala_desc": "ഇന്നത്തെ കേരള ഭാഗ്യക്കുറി ഫലം: ഒന്നാം സമ്മാന ടിക്കറ്റ്, സാന്ത്വന സമ്മാനം, രണ്ടും മൂന്നും സമ്മാനങ്ങൾ, അവസാന അക്ക സമ്മാനങ്ങൾ — ഔദ്യോഗിക LOTIS ഫലപ്പട്ടികയിൽ നിന്ന്.",
        "kerala_h1": "കേരള ഭാഗ്യക്കുറി ഫലം ഇന്ന്",
        "nagaland_title": "നാഗാലാൻഡ് ഡിയർ ഭാഗ്യക്കുറി ഫലം — ഉച്ചയ്ക്ക് 1:00, രാത്രി 8:00",
        "nagaland_desc": "നാഗാലാൻഡ് ഡിയർ ഭാഗ്യക്കുറി (Lottery Sambad) നറുക്കെടുപ്പുകൾ ഉച്ചയ്ക്ക് 1:00-നും രാത്രി 8:00-നും (IST); വൈകുന്നേരം 6:00-ലേത് സിക്കിമിന്റേതാണ്. ഔദ്യോഗിക ഫലം നാഗാലാൻഡ് സംസ്ഥാന ഭാഗ്യക്കുറി ഡയറക്ടറേറ്റ് വെബ്സൈറ്റിൽ കാണുക.",
        "nagaland_h1": "നാഗാലാൻഡ് ഡിയർ ഭാഗ്യക്കുറി ഫലം",
        "nagaland_body": "നാഗാലാൻഡ് സംസ്ഥാന ഭാഗ്യക്കുറിയുടെ ഡിയർ നറുക്കെടുപ്പുകൾ എല്ലാ ദിവസവും ഉച്ചയ്ക്ക് 1:00-നും രാത്രി 8:00-നും (IST) നടക്കുന്നു. വൈകുന്നേരം 6:00-ലെ ഡിയർ നറുക്കെടുപ്പ് നാഗാലാൻഡിന്റേതല്ല, സിക്കിം സംസ്ഥാന ഭാഗ്യക്കുറിയുടേതാണ്. ഔദ്യോഗിക ഫല ഗസറ്റ് സ്കാൻ ചെയ്ത PDF ആയതിനാൽ തെറ്റായ ടിക്കറ്റ് നമ്പർ അച്ചടിക്കാനുള്ള സാധ്യത ഒഴിവാക്കാൻ ഡിയർ നമ്പറുകൾ ഇവിടെ ഇതുവരെ പ്രസിദ്ധീകരിക്കുന്നില്ല. താഴെയുള്ള ലിങ്കിൽ നാഗാലാൻഡ് ഡയറക്ടറേറ്റിന്റെ ഔദ്യോഗിക ഫലം കാണുക, സമ്മാനം അവകാശപ്പെടുന്നതിന് മുമ്പ് സർക്കാർ ഗസറ്റുമായി ഒത്തുനോക്കുക.",
        "official_nagaland": "ഔദ്യോഗിക നാഗാലാൻഡ് ഫലം (nagalandlotteries.com)",
        "latest_draw": "ഏറ്റവും പുതിയ നറുക്കെടുപ്പ്", "draw": "നറുക്കെടുപ്പ്",
        "next_draw": "അടുത്ത നറുക്കെടുപ്പ്",
        "first_prize": "ഒന്നാം സമ്മാനം", "consolation": "സാന്ത്വന സമ്മാനം",
        "second_prize": "രണ്ടാം സമ്മാനം", "third_prize": "മൂന്നാം സമ്മാനം",
        "ending_tiers": "അവസാന അക്ക സമ്മാനങ്ങൾ",
        "ending_note": "നാലാം സമ്മാനം മുതൽ ഒമ്പതാം സമ്മാനം വരെ ടിക്കറ്റിന്റെ അവസാന 4 അക്കങ്ങൾ ഒത്താൽ മതി — ഏത് സീരീസായാലും.",
        "consolation_note": "ഒന്നാം സമ്മാനത്തിന്റെ അതേ 6 അക്ക നമ്പർ ബാക്കി 11 സീരീസുകളിൽ സാന്ത്വന സമ്മാനം നേടുന്നു.",
        "history": "മുൻ ഫലങ്ങൾ", "date": "തീയതി", "ticket": "വിജയി ടിക്കറ്റ്",
        "place": "വിറ്റ സ്ഥലം", "prize": "സമ്മാനം", "view_results": "ഫലം കാണുക",
        "schedule": "വാരാന്ത നറുക്കെടുപ്പ് പട്ടിക (എല്ലാ ദിവസവും ഉച്ചയ്ക്ക് 3:00 IST)",
        "week_results": "ഈ ആഴ്ചയിലെ കേരള ഭാഗ്യക്കുറി ഫലങ്ങൾ",
        "how_check": "ടിക്കറ്റ് എങ്ങനെ പരിശോധിക്കാം",
        "how_check_body": "ഒന്നും രണ്ടും മൂന്നും സമ്മാനങ്ങൾക്ക് മുഴുവൻ സീരീസും 6 അക്ക നമ്പറും ഒത്തിരിക്കണം (ഉദാഹരണം KS 322697). സാന്ത്വന സമ്മാനത്തിന് അതേ 6 അക്കങ്ങൾ ബാക്കി സീരീസുകളിൽ മതി. നാലാം സമ്മാനം മുതൽ ഒമ്പതാം സമ്മാനം വരെ അവസാന 4 അക്കങ്ങൾ മാത്രം ഒത്താൽ മതി. സമ്മാനം അവകാശപ്പെടുന്നതിന് മുമ്പ് കേരള സർക്കാർ ഗസറ്റിൽ പ്രസിദ്ധീകരിച്ച ഔദ്യോഗിക ഫലവുമായി ഒത്തുനോക്കി 90 ദിവസത്തിനുള്ളിൽ ടിക്കറ്റ് സമർപ്പിക്കുക.",
        "malayalam_terms": "കേരള ഭാഗ്യക്കുറി ഫലം, ഒന്നാം സമ്മാനം, സാന്ത്വന സമ്മാനം.",
        "source": "ഉറവിടം: കേരള സംസ്ഥാന ഭാഗ്യക്കുറി ഡയറക്ടറേറ്റ് — LOTIS (ഔദ്യോഗികം)",
        "official_doc": "ഔദ്യോഗിക ഫല PDF കാണുക",
        "official_prevails": "ഫലങ്ങൾ കേരള സംസ്ഥാന ഭാഗ്യക്കുറി ഡയറക്ടറേറ്റിന്റെ ഔദ്യോഗിക LOTIS പോർട്ടലിൽ നിന്നാണ് (lotteryagent.kerala.gov.in). വ്യത്യാസമുണ്ടെങ്കിൽ കേരള സർക്കാർ ഗസറ്റിൽ പ്രസിദ്ധീകരിച്ച ഔദ്യോഗിക ഫലമാണ് ബാധകം. സമ്മാനം അവകാശപ്പെടുന്നതിന് മുമ്പ് ടിക്കറ്റ് ഔദ്യോഗിക ഫലവുമായി പരിശോധിക്കുക. ഭാഗ്യക്കുറിയുടെ ലഭ്യത സംസ്ഥാന നിയമങ്ങളെ ആശ്രയിച്ചിരിക്കുന്നു.",
        "responsible": "ഉത്തരവാദിത്തത്തോടെ കളിക്കുക. ഭാഗ്യക്കുറി 18 വയസ്സോ അതിൽ കൂടുതലോ ഉള്ളവർക്ക് മാത്രം. ഈ സൈറ്റ് ഫലങ്ങൾ മാത്രം പ്രസിദ്ധീകരിക്കുന്നു — ടിക്കറ്റ് വിൽക്കുകയോ വിജയി നമ്പറുകൾ പ്രവചിക്കുകയോ ചെയ്യുന്നില്ല.",
        "game_title": "{local} ഭാഗ്യക്കുറി ഫലം ({game}) — വിജയി ടിക്കറ്റ് നമ്പർ",
        "game_desc": "{game} ({code}) ഏറ്റവും പുതിയ കേരള ഭാഗ്യക്കുറി ഫലം, {date}: ഒന്നാം സമ്മാനം {ticket} ({amount}). സാന്ത്വന, രണ്ടും മൂന്നും സമ്മാനങ്ങൾ, അവസാന അക്ക സമ്മാനങ്ങൾ, മുൻ ഫലങ്ങൾ.",
        "game_h1": "{local} ഭാഗ്യക്കുറി ഫലം",
        "draw_day": "നറുക്കെടുപ്പ് ദിവസം", "ist": "ഇന്ത്യൻ സമയം (IST)",
    },
}


def esc(s):
    return html.escape(str(s), quote=True)


def indian_format(amount):
    """10000000 -> '1,00,00,000' (Indian digit grouping)."""
    s = str(int(amount))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def fmt_amount(amount_inr, lang):
    """₹1 crore / ₹30 lakh / ₹5,000 — lakh/crore where exact."""
    crore, lakh = CRORE_LAKH[lang]
    if amount_inr >= 10_000_000 and amount_inr % 1_000_000 == 0:
        text = f"₹{amount_inr / 10_000_000:g} {crore}"
    elif amount_inr >= 100_000 and amount_inr % 100_000 == 0:
        text = f"₹{amount_inr // 100_000} {lakh}"
    else:
        return "₹" + indian_format(amount_inr)
    if lang in ("es", "pt", "fr"):  # crore/lakh need the figure too
        text += f" (₹{indian_format(amount_inr)})"
    return text


def fmt_date(iso, lang):
    d = date.fromisoformat(iso)
    if lang in ("pt", "es"):
        return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} de "
                f"{MONTHS[lang][d.month - 1]} de {d.year}")
    if lang == "hi":
        return (f"{WEEKDAYS[lang][d.weekday()]}, {d.day} "
                f"{MONTHS[lang][d.month - 1]} {d.year}")
    return (f"{WEEKDAYS[lang][d.weekday()]} {d.day} "
            f"{MONTHS[lang][d.month - 1]} {d.year}")


def game_display(lang, game, latest):
    """Local-script name where we have one, else official English."""
    return GAME_LOCAL.get(lang, {}).get(game, latest["game_name"])


def next_draw_date(game, latest):
    if latest.get("next_draw_date"):
        return latest["next_draw_date"]
    latest_d = date.fromisoformat(latest["date"])
    today = datetime.now(_IST).date()
    d = max(today, latest_d + timedelta(days=1)) if latest_d >= today else today
    while d.weekday() != WEEKDAY[game]:
        d += timedelta(days=1)
    return d.isoformat()


def lang_prefix(lang):
    return "" if lang == "hi" else f"{lang}/"


def page_path(lang, slug=None):
    base = f"in/{lang_prefix(lang)}"
    return base + (f"{slug}/" if slug else "")


def page_paths():
    paths = []
    for lang in LANGS:
        paths.append(page_path(lang))
        for slug in EXTRA_PAGES + GAMES:
            paths.append(page_path(lang, slug))
    return paths


def head_html(lang, title, desc, slug=None):
    alternates = "\n".join(
        f'<link rel="alternate" hreflang="{HREFLANG[l]}" '
        f'href="{SITE}/{page_path(l, slug)}">' for l in LANGS)
    return f"""<!DOCTYPE html>
<html lang="{HREFLANG[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | LotterySpeed</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/{page_path(lang, slug)}">
{alternates}
<link rel="alternate" hreflang="x-default" href="{SITE}/{page_path('hi', slug)}">
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>"""


def header_html(lang, slug=None):
    links = "".join(
        f'<a href="/{page_path(l, slug)}" hreflang="{HREFLANG[l]}"'
        f'{" aria-current=\"true\"" if l == lang else ""}>{LANG_NAMES[l]}</a>'
        for l in LANGS)
    return (f'<header class="site"><a class="logo" href="/">Lottery<span>Speed</span></a>'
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


def ticket_html(ticket):
    series, digits = ticket.split(" ")
    balls = "".join(f'<span class="ball">{c}</span>' for c in digits)
    return (f'<div class="balls"><span class="ball extra">{esc(series)}</span>'
            f'{balls}</div>')


def top_prizes_html(lang, latest):
    t = T[lang]
    rows = []
    for key, label in (("first_prize", t["first_prize"]),
                       ("second_prize", t["second_prize"]),
                       ("third_prize", t["third_prize"])):
        p = latest[key]
        rows.append(
            f'<tr><td>{esc(label)}</td>'
            f'<td class="num">{esc(fmt_amount(p["amount_inr"], lang))}</td>'
            f'<td><strong>{esc(p["ticket"])}</strong></td>'
            f'<td>{esc(p.get("place") or "")}</td></tr>')
    cons = latest["consolation"]
    rows.insert(1,
                f'<tr><td>{esc(t["consolation"])}</td>'
                f'<td class="num">{esc(fmt_amount(cons["amount_inr"], lang))}</td>'
                f'<td colspan="2">{" · ".join(esc(x) for x in cons["tickets"])}</td></tr>')
    return (f'<div class="table-wrap"><table><thead><tr>'
            f'<th>{esc(t["prize"])}</th><th class="num">{esc(t["prize"])}</th>'
            f'<th>{esc(t["ticket"])}</th><th>{esc(t["place"])}</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            f'<p class="meta">{esc(t["consolation_note"])}</p>')


def ending_tiers_html(lang, latest):
    t = T[lang]
    ordinal = {4: "4th", 5: "5th", 6: "6th", 7: "7th", 8: "8th", 9: "9th"}
    parts = [f'<h2>{esc(t["ending_tiers"])}</h2>',
             f'<p class="meta">{esc(t["ending_note"])}</p>']
    for tier in latest["ending_tiers"]:
        endings = " · ".join(esc(e) for e in tier["endings"])
        parts.append(
            f'<section class="card"><h3>{ordinal[tier["tier"]]} — '
            f'{esc(fmt_amount(tier["amount_inr"], lang))} '
            f'({len(tier["endings"])})</h3><p>{endings}</p></section>')
    return "\n".join(parts)


PROVISIONAL_NOTE = {
    'hi': 'टीवी लाइव ड्रॉ के नंबर, आधिकारिक पुष्टि की प्रतीक्षा है',
    'en': 'Numbers from the live TV draw, pending official confirmation',
    'es': 'Números del sorteo en directo por televisión, pendiente de confirmación oficial',
    'pt': 'Números do sorteio ao vivo na televisão, aguardando confirmação oficial',
    'fr': 'Numéros du tirage en direct à la télévision, en attente de confirmation officielle',
    'ml': 'ടിവി ലൈവ് ഡ്രോയിലെ നമ്പറുകൾ, ഔദ്യോഗിക സ്ഥിരീകരണം കാത്തിരിക്കുന്നു',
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
    btn = (f'<a class="btn" href="/{page_path(lang, game)}">'
           f'{esc(t["view_results"])}</a>' if link else "")
    ml_name = GAME_LOCAL["ml"][game]
    local = game_display(lang, game, latest)
    sub = latest["game_name"] if local != latest["game_name"] else ml_name
    return f"""<section class="card">
<h3>{esc(local)} ({esc(sub)}) — {esc(latest["draw_code"])}</h3>
<p class="meta">{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · 15:00 {esc(t["ist"])}</p>
<p class="meta">{esc(t["first_prize"])}: {esc(fmt_amount(latest["first_prize"]["amount_inr"], lang))}</p>
{ticket_html(latest["first_prize"]["ticket"])}{provisional_html(lang, latest)}
<p class="meta">{esc(latest["first_prize"].get("place") or "")}</p>
<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · 15:00 {esc(t["ist"])}</p>
{btn}
</section>"""


def latest_overall(data):
    return max(GAMES, key=lambda g: data[g][0]["date"])


def schedule_html(lang, data):
    t = T[lang]
    rows = "".join(
        f'<tr><td>{esc(WEEKDAYS[lang][WEEKDAY[g]])}</td>'
        f'<td><a href="/{page_path(lang, g)}">'
        f'{esc(game_display(lang, g, data[g][0]))} ({esc(data[g][0]["game_name"])})</a></td>'
        f'<td>{GAME_CODE[g]}</td><td class="num">15:00</td></tr>'
        for g in GAMES)
    return (f'<h2>{esc(t["schedule"])}</h2><div class="table-wrap"><table>'
            f'<tbody>{rows}</tbody></table></div>')


def build_in_home(lang, data):
    t = T[lang]
    hero_game = latest_overall(data)
    cards = "\n".join(game_card(lang, g, data[g][0]) for g in GAMES)
    return "\n".join([
        head_html(lang, t["in_title"], t["in_desc"]),
        header_html(lang),
        f'<main><h1>{esc(t["in_h1"])}</h1><p class="lede">{esc(t["in_lede"])}</p>',
        f'<p class="meta"><a href="/{page_path(lang, "kerala-lottery")}">'
        f'{esc(t["kerala_h1"])}</a> · '
        f'<a href="/{page_path(lang, "nagaland-dear-lottery")}">'
        f'{esc(t["nagaland_h1"])}</a></p>',
        game_card(lang, hero_game, data[hero_game][0]),
        cards,
        schedule_html(lang, data),
        f'<p class="meta">{esc(t["malayalam_terms"])}</p>',
        "</main>",
        footer_html(lang, data[hero_game][0].get("source_url")),
    ])


def build_kerala_page(lang, data):
    t = T[lang]
    game = latest_overall(data)
    latest, _history = data[game]
    week_rows = "".join(
        f'<tr><td>{esc(fmt_date(data[g][0]["date"], lang))}</td>'
        f'<td><a href="/{page_path(lang, g)}">'
        f'{esc(game_display(lang, g, data[g][0]))}</a> '
        f'({esc(data[g][0]["draw_code"])})</td>'
        f'<td><strong>{esc(data[g][0]["first_prize"]["ticket"])}</strong></td>'
        f'<td>{esc(data[g][0]["first_prize"].get("place") or "")}</td>'
        f'<td class="num">{esc(fmt_amount(data[g][0]["first_prize"]["amount_inr"], lang))}</td></tr>'
        for g in sorted(GAMES, key=lambda g: data[g][0]["date"], reverse=True))
    doc = (f'<p><a href="{esc(latest["document_url"])}" '
           f'rel="nofollow noopener">{esc(t["official_doc"])}</a></p>'
           if latest.get("document_url") else "")
    return "\n".join([
        head_html(lang, t["kerala_title"], t["kerala_desc"], "kerala-lottery"),
        header_html(lang, "kerala-lottery"),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["in_h1"])}</a></p>',
        f'<h1>{esc(t["kerala_h1"])}</h1>',
        f'<p class="lede">{esc(game_display(lang, game, latest))} '
        f'({esc(latest["game_name"])}) {esc(latest["draw_code"])} · '
        f'{esc(fmt_date(latest["date"], lang))} · 15:00 {esc(t["ist"])}</p>',
        f'<section class="card"><p class="meta">{esc(t["first_prize"])}: '
        f'{esc(fmt_amount(latest["first_prize"]["amount_inr"], lang))}</p>'
        f'{ticket_html(latest["first_prize"]["ticket"])}'
        f'{provisional_html(lang, latest)}'
        f'<p class="meta">{esc(latest["first_prize"].get("place") or "")}</p></section>',
        top_prizes_html(lang, latest),
        ending_tiers_html(lang, latest),
        doc,
        f'<h2>{esc(t["week_results"])}</h2><div class="table-wrap"><table>'
        f'<thead><tr><th>{esc(t["date"])}</th><th>{esc(t["draw"])}</th>'
        f'<th>{esc(t["ticket"])}</th><th>{esc(t["place"])}</th>'
        f'<th class="num">{esc(t["first_prize"])}</th></tr></thead>'
        f'<tbody>{week_rows}</tbody></table></div>',
        schedule_html(lang, data),
        f'<h2>{esc(t["how_check"])}</h2><p>{esc(t["how_check_body"])}</p>',
        f'<p class="meta">{esc(t["malayalam_terms"])}</p>',
        "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_nagaland_page(lang, data):
    t = T[lang]
    return "\n".join([
        head_html(lang, t["nagaland_title"], t["nagaland_desc"],
                  "nagaland-dear-lottery"),
        header_html(lang, "nagaland-dear-lottery"),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["in_h1"])}</a></p>',
        f'<h1>{esc(t["nagaland_h1"])}</h1>',
        f'<section class="card"><p>{esc(t["nagaland_body"])}</p>'
        f'<p><a class="btn" href="https://www.nagalandlotteries.com/results.php" '
        f'rel="nofollow noopener">{esc(t["official_nagaland"])}</a></p></section>',
        f'<p class="meta"><a href="/{page_path(lang, "kerala-lottery")}">'
        f'{esc(t["kerala_h1"])}</a></p>',
        "</main>",
        footer_html(lang),
    ])


def build_game_page(lang, game, latest, history):
    t = T[lang]
    local = game_display(lang, game, latest)
    title = t["game_title"].format(local=local, game=latest["game_name"])
    desc = t["game_desc"].format(
        game=latest["game_name"], code=latest["draw_code"],
        date=fmt_date(latest["date"], lang),
        ticket=latest["first_prize"]["ticket"],
        amount=fmt_amount(latest["first_prize"]["amount_inr"], lang))
    nd = next_draw_date(game, latest)
    hist_rows = "".join(
        f'<tr><td>{esc(fmt_date(h["date"], lang))}</td>'
        f'<td>{esc(h["draw_code"])}</td>'
        f'<td><strong>{esc(h["first_prize"]["ticket"])}</strong></td>'
        f'<td>{esc(h["first_prize"].get("place") or "")}</td>'
        f'<td>{esc(h["second_prize"]["ticket"])}</td>'
        f'<td>{esc(h["third_prize"]["ticket"])}</td></tr>'
        for h in history)
    history_html = (
        f'<h2>{esc(t["history"])}</h2><div class="table-wrap"><table>'
        f'<thead><tr><th>{esc(t["date"])}</th><th>{esc(t["draw"])}</th>'
        f'<th>{esc(t["first_prize"])}</th><th>{esc(t["place"])}</th>'
        f'<th>{esc(t["second_prize"])}</th><th>{esc(t["third_prize"])}</th>'
        f'</tr></thead><tbody>{hist_rows}</tbody></table></div>')
    doc = (f'<p><a href="{esc(latest["document_url"])}" '
           f'rel="nofollow noopener">{esc(t["official_doc"])}</a></p>'
           if latest.get("document_url") else "")
    ml_name = GAME_LOCAL["ml"][game]
    return "\n".join([
        head_html(lang, title, desc, game),
        header_html(lang, game),
        f'<main><p class="meta"><a href="/{page_path(lang)}">{esc(t["in_h1"])}</a> · '
        f'<a href="/{page_path(lang, "kerala-lottery")}">{esc(t["kerala_h1"])}</a></p>',
        f'<h1>{esc(t["game_h1"].format(local=local, game=latest["game_name"]))}</h1>',
        f'<p class="lede">{esc(latest["game_name"])} ({esc(ml_name)}) · '
        f'{esc(t["latest_draw"])}: {esc(fmt_date(latest["date"], lang))} · '
        f'{esc(latest["draw_code"])} · 15:00 {esc(t["ist"])}</p>',
        f'<section class="card"><p class="meta">{esc(t["first_prize"])}: '
        f'{esc(fmt_amount(latest["first_prize"]["amount_inr"], lang))}</p>'
        f'{ticket_html(latest["first_prize"]["ticket"])}'
        f'{provisional_html(lang, latest)}'
        f'<p class="meta">{esc(latest["first_prize"].get("place") or "")}</p>'
        f'<p class="meta">{esc(t["next_draw"])}: {esc(fmt_date(nd, lang))} · '
        f'15:00 {esc(t["ist"])} · {esc(t["draw_day"])}: '
        f'{esc(WEEKDAYS[lang][WEEKDAY[game]])}</p></section>',
        top_prizes_html(lang, latest),
        ending_tiers_html(lang, latest),
        doc, history_html,
        f'<h2>{esc(t["how_check"])}</h2><p>{esc(t["how_check_body"])}</p>',
        f'<p class="meta">{esc(t["malayalam_terms"])}</p>',
        "</main>",
        footer_html(lang, latest.get("source_url")),
    ])


def build_in_files(data):
    """data: {game: (latest, history)}. Returns {path: content}."""
    files = {}
    for lang in LANGS:
        files[page_path(lang) + "index.html"] = build_in_home(lang, data)
        files[page_path(lang, "kerala-lottery") + "index.html"] = \
            build_kerala_page(lang, data)
        files[page_path(lang, "nagaland-dear-lottery") + "index.html"] = \
            build_nagaland_page(lang, data)
        for game in GAMES:
            latest, history = data[game]
            files[page_path(lang, game) + "index.html"] = \
                build_game_page(lang, game, latest, history)
    return files


def _load(game):
    import json as _json
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(root, "data", "in", f"{game}.json"),
              encoding="utf-8") as f:
        latest = _json.load(f)
    with open(os.path.join(root, "data", "in", f"{game}-history.json"),
              encoding="utf-8") as f:
        history = _json.load(f)
    return latest, history


def main():
    """Regenerate /in/ pages only (homepage/sitemap untouched)."""
    root = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".."))
    data = {g: _load(g) for g in GAMES}
    files = build_in_files(data)
    for path, content in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    print(f"generated {len(files)} India pages")


if __name__ == "__main__":
    main()
