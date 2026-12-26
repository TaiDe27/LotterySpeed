#!/usr/bin/env python3
"""Nigeria (Premier Lotto / Baba Ijebu) results scraper for lotteryspeed.com (site CLI).

CLI: python3 ng.py [--data-dir DIR] — writes data/ng/<game>.json +
history. Lambda copy at lambda/ng_scrape.py; keep in sync.

Official/operator source ONLY: the Premier Lotto (Baba Ijebu) operator
blog, https://blog.babaijebu.ng/category/archived-rs/ (WordPress; one
post per draw: "<Game> Draw Results", Winning 5 + Machine 5, time,
ISO date). Verified firsthand 2026-12-26.

⚠️ SOURCE GAP (documented, do not paper over): at verification time the
operator blog's newest post was 2026-11-27 (Royal 09:45) — about a
month stale, stopping mid-day. The operator's main site babaijebu.ng
is a JS app with no extractable results text; premierlotto.com.ng did
not resolve; the official app (publisher Premier Lotto Limited) and
USSD/agent channels are not scrapeable. Aggregator sites publish
same-day numbers, but per project rules they are NEVER used here.
Consequence: this scraper publishes the latest operator-blog results
with their real dates, emits a staleness warning when they are old,
and the pages disclose the gap. NG must NOT go into the Lambda auto
set until a same-day official channel is confirmed (manual invoke
{"country":"ng"} only, once integrated).
⚠️ Egress: blog.babaijebu.ng returned HTTP 403 (http and https) from
the dev VM on 2026-12-26 — datacenter-IP bot wall; the same pages
fetch fine via a crawler. Lambda (Sydney) egress unproven and likely
blocked too; parser is fixture-tested against the verified listing
format, seed data was read firsthand from the operator posts.

Games: 5/90 fixed-odds draws; each draw publishes 5 Winning numbers +
5 Machine numbers (draw order preserved as published). No jackpot /
prize fields exist (stake-multiplier prizes). Schedule Africa/Lagos
(WAT), cross-checked 2026-12-26 against operator-blog post dates/times
2026-11-20..27 (exact match) and secondary timetables:
  diamond  Mon 09:45, Thu 15:45
  peoples  Mon 12:45, Thu 09:45
  bingo    Mon 15:45, Thu 22:45
  gold     Tue 09:45, Fri 15:45
  06       Tue 12:45, Sat 20:15
  jackpot  Tue 15:45, Fri 20:15
Pure stdlib; scrape_game() storage-pure like uk/es/mx/br. Parsed posts
are cached per process so the 6 scrape_game() calls share one fetch.
"""
import html as _html
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _LAGOS = ZoneInfo("Africa/Lagos")
except Exception:  # pragma: no cover
    _LAGOS = timezone(timedelta(hours=1))

try:
    from uk_scrape import ScrapeError
except ImportError:  # site CLI copy
    class ScrapeError(Exception):
        pass

BLOG = "https://blog.babaijebu.ng"
CATEGORY_URL = BLOG + "/category/archived-rs/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-NG,en;q=0.9",
}
MAX_PAGES = 6          # 15 posts/page; twice-weekly games need ~2
STALE_DAYS = 7         # warn when newest operator post is older

# schedule: list of (weekday Mon=0, "HH:MM" Africa/Lagos)
GAMES = {
    "diamond": {"name": "Diamond", "schedule": [(0, "09:45"), (3, "15:45")]},
    "peoples": {"name": "Peoples", "schedule": [(0, "12:45"), (3, "09:45")]},
    "bingo":   {"name": "Bingo",   "schedule": [(0, "15:45"), (3, "22:45")]},
    "gold":    {"name": "Gold",    "schedule": [(1, "09:45"), (4, "15:45")]},
    "06":      {"name": "06",      "schedule": [(1, "12:45"), (5, "20:15")]},
    "jackpot": {"name": "Jackpot", "schedule": [(1, "15:45"), (4, "20:15")]},
}

_POST_RE = re.compile(
    r'href="(https://blog\.babaijebu\.ng/\d{4}/\d{2}/'
    r'([a-z0-9-]+)-draw-results-\d+/)"')
_RESULT_RE = re.compile(
    r"Winning\s+([\d\s–—-]+?)\s+Time:\s*(\d{1,2}:\d{2}\s*[ap]m)\s+"
    r"(\d{4}-\d{2}-\d{2})\b.*?Machine\s+([\d\s–—-]+)", re.S)
_cache = {}


def fetch_html(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ScrapeError(f"operator blog HTTP {e.code} for {url}")
    except Exception as e:
        raise ScrapeError(f"operator blog fetch failed for {url}: {e}")


def _text(chunk):
    return _html.unescape(re.sub(r"<[^>]+>", " ", chunk))


def _nums(raw, game, what):
    nums = [int(n) for n in re.findall(r"\d+", raw)]
    if len(nums) != 5:
        raise ScrapeError(f"{game}: expected 5 {what} numbers, got {nums}")
    if any(n < 1 or n > 90 for n in nums):
        raise ScrapeError(f"{game}: {what} number out of range 1-90: {nums}")
    if len(set(nums)) != 5:
        raise ScrapeError(f"{game}: duplicate {what} numbers: {nums}")
    return nums


def _time24(raw):
    t = datetime.strptime(raw.replace(" ", "").lower(), "%I:%M%p")
    return t.strftime("%H:%M")


def parse_listing(page_html):
    """One category-listing page -> [draw dicts for target games].

    Game identity comes from the post slug (<game>-draw-results-N);
    numbers/date/time from the excerpt that follows a link to the post.
    The same post is linked several times per listing; every chunk is
    tried and the first that parses wins. Duplicate posts for the same
    (game, date, time) with identical numbers are deduped by caller;
    conflicting numbers are a hard failure there.
    """
    hits = list(_POST_RE.finditer(page_html))
    draws, seen_urls = [], set()
    for i, m in enumerate(hits):
        url, slug = m.group(1), m.group(2)
        if slug not in GAMES or url in seen_urls:
            continue
        end = hits[i + 1].start() if i + 1 < len(hits) else len(page_html)
        rm = _RESULT_RE.search(_text(page_html[m.start():end]))
        if not rm:
            continue
        seen_urls.add(url)
        winning = _nums(rm.group(1), slug, "winning")
        machine = _nums(rm.group(4), slug, "machine")
        draws.append({
            "date": rm.group(3),
            "draw_time": _time24(rm.group(2)),
            "game": slug,
            "game_name": GAMES[slug]["name"],
            "draw_no": None,  # operator publishes no draw number
            "winning": winning,
            "machine": machine,
            "rounds": [{"label": None, "main": winning, "extra": machine}],
            "source_url": url,
            "source_name": "Premier Lotto (Baba Ijebu) operator blog",
        })
    return draws


def fetch_posts(max_pages=MAX_PAGES, fetch=fetch_html):
    """Fetch listing pages until every target game is found.

    Returns {game: [draws newest-first]}. Raises ScrapeError if a game
    is missing after max_pages (nothing published on partial data).
    """
    if "posts" in _cache:
        return _cache["posts"]
    by_key = {}
    for page in range(1, max_pages + 1):
        url = CATEGORY_URL if page == 1 else f"{CATEGORY_URL}page/{page}/"
        try:
            page_html = fetch(url)
        except ScrapeError:
            if page == 1:
                raise
            break  # ran past the archive end
        for d in parse_listing(page_html):
            key = (d["game"], d["date"], d["draw_time"])
            prev = by_key.get(key)
            if prev and (prev["winning"] != d["winning"]
                         or prev["machine"] != d["machine"]):
                raise ScrapeError(
                    f"{d['game']} {d['date']} {d['draw_time']}: conflicting "
                    f"numbers across operator posts ({prev['source_url']} vs "
                    f"{d['source_url']}) — refusing to publish")
            by_key.setdefault(key, d)
        if all(any(k[0] == g for k in by_key) for g in GAMES):
            # one extra page so history gets the previous draw too
            if page >= 2:
                break
    posts = {g: sorted((d for d in by_key.values() if d["game"] == g),
                        key=lambda d: (d["date"], d["draw_time"]),
                        reverse=True)
             for g in GAMES}
    missing = [g for g, ds in posts.items() if not ds]
    if missing:
        raise ScrapeError(
            f"operator blog: no posts found for {missing} in "
            f"{max_pages} listing pages — refusing to publish partial data")
    _cache["posts"] = posts
    return posts


def _key(draw):
    return (draw["date"], draw.get("draw_time") or "")


def _entry(draw):
    return {k: draw[k] for k in
            ("date", "draw_time", "winning", "machine", "rounds",
             "source_url") if k in draw}


def scrape_game(game, stored_latest=None, stored_history=None, posts=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings}. Raises ScrapeError on any problem (nothing published)."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Nigeria game: {game!r}")
    draws = (posts or fetch_posts())[game]
    if not draws:
        raise ScrapeError(f"{game}: no operator-blog posts found")
    latest = dict(draws[0])
    warnings = []

    today = datetime.now(_LAGOS).date()
    latest_date = datetime.strptime(latest["date"], "%Y-%m-%d").date()
    if latest_date > today + timedelta(days=1):
        raise ScrapeError(f"{game}: operator post dated in the future "
                          f"({latest['date']}) — refusing to publish")
    age = (today - latest_date).days
    if age > STALE_DAYS:
        warnings.append(
            f"{game}: newest operator-blog result is {latest['date']} "
            f"({age} days old) — blog is stale, no same-day official "
            "channel confirmed; pages must disclose this")
    weekday = latest_date.weekday()
    if (weekday, latest["draw_time"]) not in GAMES[game]["schedule"]:
        warnings.append(
            f"{game}: {latest['date']} {latest['draw_time']} is off the "
            f"known schedule {GAMES[game]['schedule']} (schedule may "
            "have changed; numbers still operator-published)")
    if set(latest["winning"]) & set(latest["machine"]):
        warnings.append(f"{game}: winning/machine overlap in "
                        f"{latest['date']} draw (unusual; kept as published)")

    # Merge scraped draws into stored history (dedupe by date+time;
    # conflict vs stored copy = hard failure).
    history = {}
    for h in stored_history or []:
        history[_key(h)] = h
    for d in draws:
        k = _key(d)
        if k in history and (history[k].get("winning") != d["winning"]
                             or history[k].get("machine") != d["machine"]):
            raise ScrapeError(
                f"{game} {d['date']} {d['draw_time']}: numbers changed vs "
                "stored copy — refusing to publish")
        history.setdefault(k, _entry(d))
    history = [history[k] for k in sorted(history, reverse=True)][:50]

    if stored_latest is not None and _key(stored_latest) > _key(latest):
        # Stored seed is fresher than the blog (e.g. manual update).
        # Keep it; auto-resume when the blog catches up. Never regress.
        warnings.append(
            f"{game}: stored result {stored_latest['date']} is newer than "
            f"operator blog {latest['date']} — keeping stored copy")
        return {"latest": stored_latest, "history": history,
                "is_new": False, "warnings": warnings}
    if stored_latest is not None and _key(stored_latest) == _key(latest) \
            and (stored_latest.get("winning") != latest["winning"]
                 or stored_latest.get("machine") != latest["machine"]):
        raise ScrapeError(
            f"{game} {latest['date']}: numbers changed vs stored copy — "
            "refusing to publish")

    latest["scraped_at"] = datetime.now(timezone.utc).isoformat(
        timespec="seconds")
    is_new = stored_latest is None or _key(latest) > _key(stored_latest)
    return {"latest": latest, "history": history,
            "is_new": is_new, "warnings": warnings}

def run(data_dir):
    """Scrape all games vs stored data; write JSON. Returns (results, warnings)."""
    import os as _os
    results, warnings = {}, []
    for game in GAMES:
        latest = history = None
        try:
            with open(_os.path.join(data_dir, f"{game}.json"), encoding="utf-8") as f:
                latest = json.load(f)
            with open(_os.path.join(data_dir, f"{game}-history.json"), encoding="utf-8") as f:
                history = json.load(f)
        except (OSError, ValueError):
            pass
        r = scrape_game(game, latest, history)
        warnings.extend(r["warnings"])
        results[game] = r["latest"]
        _os.makedirs(data_dir, exist_ok=True)
        with open(_os.path.join(data_dir, f"{game}.json"), "w", encoding="utf-8") as f:
            json.dump(r["latest"], f, ensure_ascii=False, indent=1); f.write("\n")
        with open(_os.path.join(data_dir, f"{game}-history.json"), "w", encoding="utf-8") as f:
            json.dump(r["history"], f, ensure_ascii=False, indent=1); f.write("\n")
    return results, warnings


def main(argv=None):
    import os as _os, sys
    argv = argv if argv is not None else sys.argv[1:]
    here = _os.path.dirname(_os.path.abspath(__file__))
    data_dir = _os.path.join(here, "..", "data", "ng")
    if "--data-dir" in argv:
        data_dir = argv[argv.index("--data-dir") + 1]
    try:
        results, warnings = run(_os.path.normpath(data_dir))
    except ScrapeError as e:
        print(f"VALIDATION FAILED, nothing published: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for game, d in results.items():
        print(f"{d['game_name']}: {d['date']} {d['draw_time']} "
              f"winning={d['winning']} machine={d['machine']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
