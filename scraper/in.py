#!/usr/bin/env python3
"""India (Kerala State Lotteries) results scraper for lotteryspeed.com (site CLI).

CLI: python3 in.py [--data-dir DIR] [--backfill N] - writes
data/in/<game>.json + history. NOTE: file is in.py (in is a Python
keyword, so import it via importlib, never import in). Lambda copy
at lambda/in_scrape.py; keep in sync.

Official source only: LOTIS, Directorate of Kerala State Lotteries
  index:    https://www.lotteryagent.kerala.gov.in/result/public/
            (server-rendered table, ~100 latest draws: name/code, date,
            data-item-id UUID per draw)
  document: https://www.lotteryagent.kerala.gov.in/results/<uuid>
            (official result PDF, 4 pages, real text layer, generated
            ~16:30 IST on draw day; draw itself 15:00 IST daily)

Verified live from the dev VM 2026-12-26: index HTTP 200 (65 KB,
100 rows back to 2026-09-17, top row KR-781 26-12-2026), result PDFs
HTTP 200 application/pdf. keralalotteries.com (named in the task) is
NOT the official host and dropped the connection
(RemoteDisconnected); the official hosts are
lotteryagent.kerala.gov.in (LOTIS) and statelottery.kerala.gov.in.
Note: the index page's Download button shows a client-side-only math
captcha in the browser; the PDF URL itself is served directly by the
server with no server-side check. IN is NOT in the auto set — parent
to decide before enabling scheduled runs.

PDF parsing is pure stdlib: FlateDecode content streams, literal
strings are UTF-16BE, each Tj cell is one field (ticket, ending
number, label) in reading order. No OCR, no third-party packages,
so it runs in Lambda as-is.

Games: the seven Kerala weekly lotteries, one per weekday, all
15:00 Asia/Kolkata at Gorky Bhavan, Thiruvananthapuram, fixed prizes
(1st prize Rs 1,00,00,000 = 1 crore; no rollover). Seasonal bumper
draws (e.g. Thiruvonam BR-111) appear in the index and replace the
weekly draw that day; they are skipped with a warning, not published
as a weekly game.

Nagaland Dear Lottery is deliberately NOT in GAMES: official source
nagalandlotteries.com/results.php loads (HTTP 200) but its
getContent.php gazette endpoint timed out twice on 2026-12-26, and
per batch1-source-feasibility.md the gazettes are scanned PDFs
(OCR required, ticket-number error risk). Nagaland draws are
13:00 + 20:00 IST; the 18:00 Dear draw is Sikkim's, not Nagaland's.
Revisit only with a verified text-layer official source or an OCR
pipeline with strict validation. The site carries an info page
linking to the official Nagaland results instead of numbers.

scrape_game() is storage-pure like uk/br/mx: returns
{latest, history, is_new, warnings}, raises ScrapeError on any
validation problem (nothing published).
"""
import json
import re
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

INDEX_URL = "https://www.lotteryagent.kerala.gov.in/result/public/"
DOC_URL = "https://www.lotteryagent.kerala.gov.in/results/{uuid}"
SOURCE_URL = "https://www.lotteryagent.kerala.gov.in/result/public/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/pdf",
    "Accept-Language": "en-IN,en;q=0.9",
}

# weekday: Mon=0 .. Sun=6 (Python). draw_days matches build_in.py.
GAMES = {
    "bhagyathara":    {"name": "Bhagyathara",    "code": "BT", "weekday": 0},
    "sthree-sakthi":  {"name": "Sthree Sakthi",  "code": "SS", "weekday": 1},
    "dhanalekshmi":   {"name": "Dhanalekshmi",   "code": "DL", "weekday": 2},
    "karunya-plus":   {"name": "Karunya Plus",   "code": "KN", "weekday": 3},
    "suvarna-keralam": {"name": "Suvarna Keralam", "code": "SK", "weekday": 4},
    "karunya":        {"name": "Karunya",        "code": "KR", "weekday": 5},
    "samrudhi":       {"name": "Samrudhi",       "code": "SM", "weekday": 6},
}
CODE_TO_GAME = {spec["code"]: slug for slug, spec in GAMES.items()}
DRAW_TIME_IST = "15:00"

_TICKET_RE = re.compile(r"^([A-Z]{2}) (\d{6})$")
_INDEX_RE = re.compile(
    r"<td>([^<]+)</td>\s*<td>(\d{2}-\d{2}-\d{4})</td>\s*<td>\s*"
    r'<a[^>]*data-item-id="([0-9a-fA-F-]{36})"', re.S)
_CODE_RE = re.compile(r"\(([A-Z]{2,3})-(\d+)\)\s*$")

_index_cache = {"html": None, "entries": None}


def fetch_bytes(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(), resp.headers.get_content_type()
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"LOTIS HTTP {e.code} for {url}")
    except Exception as e:
        raise ScrapeError(f"LOTIS fetch failed for {url}: {e}")


def parse_index(html):
    """LOTIS index HTML -> [{name, code, draw_no, date, uuid, game}].

    game is None for bumper/other schemes not in GAMES.
    """
    entries = []
    for name, dmy, uuid in _INDEX_RE.findall(html):
        name = re.sub(r"\s+", " ", name).strip()
        m = _CODE_RE.search(name)
        if not m:
            continue
        code, draw_no = m.group(1), int(m.group(2))
        d, mo, y = dmy.split("-")
        entries.append({
            "name": name, "code": code, "draw_no": draw_no,
            "draw_code": f"{code}-{draw_no}",
            "date": f"{y}-{mo}-{d}", "uuid": uuid,
            "game": CODE_TO_GAME.get(code),
        })
    if not entries:
        raise ScrapeError("LOTIS index: no draw rows parsed "
                          "(page layout changed?)")
    return entries


def fetch_index(force=False):
    if force or _index_cache["entries"] is None:
        body, _ = fetch_bytes(INDEX_URL)
        _index_cache["html"] = body.decode("utf-8", "replace")
        _index_cache["entries"] = parse_index(_index_cache["html"])
    return _index_cache["entries"]


def pdf_text_cells(pdf_bytes):
    """Official result PDF -> list of text cells in reading order.

    Pure stdlib: inflate FlateDecode streams, take literal strings
    shown with Tj, decode UTF-16BE (mPDF writes \\x00X pairs).
    """
    if not pdf_bytes.startswith(b"%PDF"):
        raise ScrapeError("LOTIS document is not a PDF "
                          f"(starts {pdf_bytes[:20]!r})")
    cells = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
        # Remove exactly one EOL separator before endstream; stripping
        # all trailing \r/\n bytes corrupts streams whose compressed
        # data legitimately ends in 0x0a/0x0d (seen SM-86 page 3).
        candidates = [stream]
        if stream.endswith(b"\r\n"):
            candidates.insert(0, stream[:-2])
        elif stream.endswith((b"\n", b"\r")):
            candidates.insert(0, stream[:-1])
        content = None
        for candidate in candidates:
            try:
                content = zlib.decompress(candidate)
                break
            except zlib.error:
                continue
        if content is None:
            continue  # image / font / signature streams
        if b" Tj" not in content:
            continue
        for m in re.finditer(rb"\((?:\\.|[^\\()])*\)\s*Tj", content):
            raw = m.group(0)[1:m.group(0).rfind(b")")]
            raw = (raw.replace(rb"\(", b"(").replace(rb"\)", b")")
                      .replace(rb"\\", b"\\"))
            if b"\x00" in raw:
                try:
                    text = raw.decode("utf-16-be")
                except UnicodeDecodeError:
                    text = raw.decode("latin-1").replace("\x00", "")
            else:
                text = raw.decode("latin-1")
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                cells.append(text)
    if len(cells) < 50:
        raise ScrapeError(f"LOTIS PDF: only {len(cells)} text cells "
                          "extracted (scanned image? layout changed?)")
    return cells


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


def _amount(cell, what):
    m = re.search(r"Rs\s*:\s*(\d+)", cell)
    if not m:
        raise ScrapeError(f"Kerala PDF: no Rs amount in {what}: {cell!r}")
    value = int(m.group(1))
    if value <= 0:
        raise ScrapeError(f"Kerala PDF: non-positive amount in {what}")
    return value


def _ticket(cell, what):
    m = re.match(r"^(?:1\)\s*)?([A-Z]{2} \d{6})(?:\s*\(([^)]+)\))?$", cell)
    if not m:
        raise ScrapeError(f"Kerala PDF: unparseable {what} ticket: {cell!r}")
    return {"ticket": m.group(1),
            "place": (m.group(2) or "").strip().title() or None}


def parse_result_pdf(game, pdf_bytes, entry=None):
    """Official Kerala result PDF -> draw dict. Validates hard."""
    spec = GAMES[game]
    cells = pdf_text_cells(pdf_bytes)
    joined = " | ".join(cells)

    head = re.search(
        r"LOTTERY NO\.([A-Z]{2,3})-(\d+)(?:st|nd|rd|th) DRAW held on:-?\s*"
        r"(\d{2})/(\d{2})/(\d{4}),\s*(\d{1,2}:\d{2})\s*PM", joined)
    if not head:
        raise ScrapeError(f"{game}: PDF header (draw code/date) not found")
    code, draw_no = head.group(1), int(head.group(2))
    date = f"{head.group(5)}-{head.group(4)}-{head.group(3)}"
    if code != spec["code"]:
        raise ScrapeError(f"{game}: PDF code {code} != expected {spec['code']}")
    if entry is not None:
        if entry["draw_code"] != f"{code}-{draw_no}" or entry["date"] != date:
            raise ScrapeError(
                f"{game}: PDF {code}-{draw_no} {date} does not match index "
                f"entry {entry['draw_code']} {entry['date']}")

    def find(label_re, what):
        for i, cell in enumerate(cells):
            if re.match(label_re, cell):
                return i, cell
        raise ScrapeError(f"{game}: {what} label not found in PDF")

    draw = {
        "date": date, "game": game, "game_name": spec["name"],
        "draw_code": f"{code}-{draw_no}", "draw_no": draw_no,
        "draw_time": DRAW_TIME_IST,
        "source_url": SOURCE_URL,
        "document_url": DOC_URL.format(uuid=entry["uuid"]) if entry else None,
    }

    for key, label in (("first_prize", r"1st Prize"),
                       ("second_prize", r"2nd Prize"),
                       ("third_prize", r"3rd Prize")):
        i, cell = find(label, key)
        prize = _ticket(cells[i + 1], key)
        prize["amount_inr"] = _amount(cell, key)
        prize["amount"] = "₹" + indian_format(prize["amount_inr"])
        draw[key] = prize
    if not (draw["first_prize"]["amount_inr"] >
            draw["second_prize"]["amount_inr"] >
            draw["third_prize"]["amount_inr"] > 0):
        raise ScrapeError(f"{game}: top prize amounts not descending: "
                          f"{[draw[k]['amount_inr'] for k in ('first_prize', 'second_prize', 'third_prize')]}")

    # Consolation: same 6 digits in the other 11 series.
    i, cell = find(r"Cons Prize", "consolation")
    cons_tickets = []
    j = i + 1
    while j < len(cells) and _TICKET_RE.match(cells[j]):
        cons_tickets.append(cells[j])
        j += 1
    first_series, first_digits = draw["first_prize"]["ticket"].split(" ")
    if len(cons_tickets) != 11:
        raise ScrapeError(f"{game}: expected 11 consolation tickets, "
                          f"got {len(cons_tickets)}: {cons_tickets}")
    if any(t.split(" ")[1] != first_digits for t in cons_tickets):
        raise ScrapeError(f"{game}: consolation digits differ from 1st prize")
    series = [t.split(" ")[0] for t in cons_tickets]
    if len(set(series)) != 11 or first_series in series:
        raise ScrapeError(f"{game}: consolation series clash: {series}")
    draw["consolation"] = {
        "amount_inr": _amount(cell, "consolation"),
        "amount": "₹" + indian_format(_amount(cell, "consolation")),
        "tickets": cons_tickets,
    }

    # Ending-number tiers 4th..9th ("tickets ending with").
    tiers = []
    for tier_no in range(4, 10):
        i, cell = find(rf"{tier_no}th Prize", f"{tier_no}th prize")
        endings, j = [], i + 1
        while j < len(cells) and re.fullmatch(r"\d{4}", cells[j]):
            endings.append(cells[j])
            j += 1
        if not endings:
            raise ScrapeError(f"{game}: {tier_no}th prize has no endings")
        if len(set(endings)) != len(endings):
            raise ScrapeError(f"{game}: duplicate {tier_no}th endings")
        tiers.append({"tier": tier_no,
                      "amount_inr": _amount(cell, f"{tier_no}th prize"),
                      "amount": "₹" + indian_format(
                          _amount(cell, f"{tier_no}th prize")),
                      "endings": endings})
    amounts = [t["amount_inr"] for t in tiers]
    if amounts != sorted(amounts, reverse=True):
        raise ScrapeError(f"{game}: ending-tier amounts not descending: {amounts}")
    draw["ending_tiers"] = tiers

    nxt = re.search(r"Next [A-Z -]+Draw will be held on\s*\|?\s*"
                    r"(\d{2})/(\d{2})/(\d{4})", joined)
    if nxt:
        draw["next_draw_date"] = f"{nxt.group(3)}-{nxt.group(2)}-{nxt.group(1)}"
        if draw["next_draw_date"] <= date:
            raise ScrapeError(f"{game}: next draw {draw['next_draw_date']} "
                              f"not after {date}")
    else:
        draw["next_draw_date"] = None

    # Generic-shape compatibility (br federal style): rounds + jackpot.
    draw["rounds"] = [{"label": "1st Prize", "main": [], "extra": [],
                       "digits": draw["first_prize"]["ticket"]}]
    draw["jackpot"] = draw["first_prize"]["amount"]
    draw["next_jackpot"] = None  # fixed prizes, no rollover
    draw["prize_breakdown"] = (
        [{"tier": "1st Prize", "winners": 1,
          "prize_per_winner": draw["first_prize"]["amount"]},
         {"tier": "Consolation Prize", "winners": len(cons_tickets),
          "prize_per_winner": draw["consolation"]["amount"]},
         {"tier": "2nd Prize", "winners": 1,
          "prize_per_winner": draw["second_prize"]["amount"]},
         {"tier": "3rd Prize", "winners": 1,
          "prize_per_winner": draw["third_prize"]["amount"]}] +
        [{"tier": f"{t['tier']}th Prize (ending numbers)",
          "winners": len(t["endings"]),
          "prize_per_winner": t["amount"]} for t in tiers])
    return draw


def _history_entry(draw):
    return {k: draw[k] for k in
            ("date", "draw_no", "draw_code", "draw_time", "rounds",
             "jackpot", "first_prize", "second_prize", "third_prize",
             "document_url") if k in draw}


def _signature(draw):
    return json.dumps(
        {"first": draw.get("first_prize"), "second": draw.get("second_prize"),
         "third": draw.get("third_prize"),
         "cons": (draw.get("consolation") or {}).get("tickets"),
         "tiers": draw.get("ending_tiers")}, sort_keys=True)


def scrape_game(game, stored_latest=None, stored_history=None,
                entry=None, pdf_bytes=None):
    """Fetch + validate one Kerala game. Returns {latest, history,
    is_new, warnings}. Raises ScrapeError on any problem."""
    if game not in GAMES:
        raise ScrapeError(f"unknown India game: {game!r}")
    warnings = []
    if entry is None:
        entries = fetch_index()
        mine = [e for e in entries if e["game"] == game]
        if not mine:
            raise ScrapeError(f"{game}: no draw in LOTIS index")
        entry = mine[0]
        skipped = [e["draw_code"] for e in entries
                   if e["game"] is None and e["date"] > entry["date"]]
        if skipped:
            warnings.append(
                f"{game}: newer non-weekly (bumper) draws in index "
                f"{skipped} — not published as {game}")
    if pdf_bytes is None:
        pdf_bytes, ctype = fetch_bytes(DOC_URL.format(uuid=entry["uuid"]))
        if ctype and "pdf" not in ctype:
            warnings.append(f"{game}: document content-type {ctype!r}")
    draw = parse_result_pdf(game, pdf_bytes, entry)
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official draw {draw['draw_code']} older than "
                f"stored {stored_latest.get('draw_code')} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _signature(draw) != _signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for {draw['draw_code']} changed vs "
                "stored copy — refusing to publish")
        gap = draw["draw_no"] - stored_latest["draw_no"]
        if gap > 1:
            warnings.append(
                f"{game}: draw gap {stored_latest.get('draw_code')} -> "
                f"{draw['draw_code']} (history may miss draws; backfill "
                "from the LOTIS index, ~100 draws listed)")
    if is_new:
        history = [_history_entry(draw)] + \
            [h for h in history if h["draw_no"] != draw["draw_no"]]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def run(data_dir, backfill=2):
    """Scrape all games vs stored data; write JSON.

    backfill: when a game has no stored history yet, also parse that
    many most-recent index entries so history is seeded (default 2 =
    latest + previous week). Returns (results, warnings).
    """
    import os as _os
    entries = fetch_index()
    results, warnings = {}, []
    for game in GAMES:
        latest = history = None
        try:
            with open(_os.path.join(data_dir, f"{game}.json"),
                      encoding="utf-8") as f:
                latest = json.load(f)
            with open(_os.path.join(data_dir, f"{game}-history.json"),
                      encoding="utf-8") as f:
                history = json.load(f)
        except (OSError, ValueError):
            pass
        r = scrape_game(game, latest, history)
        warnings.extend(r["warnings"])
        history = r["history"]
        if len(history) < backfill:
            mine = [e for e in entries if e["game"] == game]
            for entry in mine[1:backfill]:
                pdf, _ = fetch_bytes(DOC_URL.format(uuid=entry["uuid"]))
                old = parse_result_pdf(game, pdf, entry)
                if all(h["draw_no"] != old["draw_no"] for h in history):
                    history.append(_history_entry(old))
            history.sort(key=lambda h: h["draw_no"], reverse=True)
        results[game] = r["latest"]
        _os.makedirs(data_dir, exist_ok=True)
        with open(_os.path.join(data_dir, f"{game}.json"), "w",
                  encoding="utf-8") as f:
            json.dump(r["latest"], f, ensure_ascii=False, indent=1)
            f.write("\n")
        with open(_os.path.join(data_dir, f"{game}-history.json"), "w",
                  encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return results, warnings


def main(argv=None):
    import os as _os, sys
    argv = argv if argv is not None else sys.argv[1:]
    here = _os.path.dirname(_os.path.abspath(__file__))
    data_dir = _os.path.join(here, "..", "data", "in")
    backfill = 2
    if "--data-dir" in argv:
        data_dir = argv[argv.index("--data-dir") + 1]
    if "--backfill" in argv:
        backfill = int(argv[argv.index("--backfill") + 1])
    try:
        results, warnings = run(_os.path.normpath(data_dir), backfill)
    except ScrapeError as e:
        print(f"VALIDATION FAILED, nothing published: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for game, d in results.items():
        print(f"{d['game_name']}: {d['draw_code']} {d['date']} "
              f"1st {d['first_prize']['ticket']} "
              f"({d['first_prize']['place']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
