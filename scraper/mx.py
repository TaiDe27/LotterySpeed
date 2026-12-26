#!/usr/bin/env python3
"""Mexico (Lotería Nacional) results scraper for lotteryspeed.com (site CLI).

CLI: python3 mx.py [--data-dir DIR] — writes data/mx/<game>.json +
history. The Lambda copy at lambda/mx_scrape.py is the same parser
used in production; keep the two in sync.

Source (official only): https://www.loterianacional.gob.mx/Home/Resultados
Server-rendered page with one panel per game (pnlResul<...>), verified
fetchable with a plain HTTP client from the dev VM on 2026-12-26
(HTTP 200, no bot wall — unlike Spain/Akamai). The panel shows only
the latest draw per game (Tris: all 5 daily slots; Chispazo: both
daily draws; Melate: Melate+Revancha+Revanchita together), so
history accumulates from our own appends; missed days leave a gap
warning, never fabricated backfill.

Games/formats/draw times (America/Mexico_City, from official game
pages, verified 2026-12-26):
  melate          6/56 + adicional (+Revancha, Revanchita 6/56)
                  Wed/Fri/Sun 21:00
  melate-retro    6/39 + adicional, Tue/Sat 21:00
  chispazo        5/28, daily 15:00 (de las Tres) + 21:00 (Clásico)
  tris            5 digits 0-9, daily 13/15/17/19/21:00
  sorteo-mayor    billete 00001-60000, Tue (20:00 per secondary
                  sources; official page states day only)
  sorteo-superior billete 00001-60000, Fri (20:00, same caveat)
  sorteo-zodiaco  billete 0000-9999 + signo, Sun (20:00, same caveat)
  sorteo-especial billete 00001-60000, monthly (20:00, same caveat)
Excluded: Sorteo Magno / Gordo (occasional/annual), Zodiaco Especial,
Gana Gato, Progol/Protouch (sports) — not in TD's Mexico list.

Pure stdlib. scrape_game() is storage-pure like uk/es scrapers.
Validation: count/range/distinctness, adicional not among main,
sorteo continuity (gap = warning), same-sorteo number conflict vs
stored copy = hard failure, nothing published.
"""
import html as _html
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://www.loterianacional.gob.mx"
RESULTS_URL = BASE + "/Home/Resultados"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "es-MX,es;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
}

GAMES = {
    "melate": {"name": "Melate", "panel": "pnlResulMelates",
               "draw_days": [2, 4, 6]},
    "melate-retro": {"name": "Melate Retro", "panel": "pnlResulMelateRetro",
                     "draw_days": [1, 5]},
    "chispazo": {"name": "Chispazo", "panel": "pnlResulChispazo",
                 "draw_days": [0, 1, 2, 3, 4, 5, 6]},
    "tris": {"name": "Tris", "panel": "pnlResulTris",
             "draw_days": [0, 1, 2, 3, 4, 5, 6]},
    "sorteo-mayor": {"name": "Sorteo Mayor", "panel": "pnlResulMayor",
                     "draw_days": [1]},
    "sorteo-superior": {"name": "Sorteo Superior", "panel": "pnlResulSuperior",
                        "draw_days": [4]},
    "sorteo-zodiaco": {"name": "Sorteo Zodiaco", "panel": "pnlResulZodiaco",
                       "draw_days": [6]},
    "sorteo-especial": {"name": "Sorteo Especial", "panel": "pnlResulEspecial",
                        "draw_days": []},  # monthly, date varies
}

TRIS_SLOTS = [("Medio día", "13:00"), ("De las 3", "15:00"),
              ("Extra", "17:00"), ("De las 7", "19:00"),
              ("Clásico", "21:00")]
CHISPAZO_SLOTS = [("De las Tres", "15:00"), ("Clásico", "21:00")]


class ScrapeError(Exception):
    pass


_cache = {"at": 0.0, "html": None}


# DNS-over-HTTPS fallback. Lambda's resolver (ap-southeast-2) cannot
# resolve www.loterianacional.gob.mx A records (gaierror -2, diag
# 2026-12-26) although the zone publishes A=201.144.153.154 and no
# AAAA (verified via both DoH providers 2026-12-26). When getaddrinfo
# AF_INET fails, ask Cloudflare/Google DoH for the A record and
# connect IPv4 directly with the real hostname as SNI/Host.
#
# Last-resort hardcoded-IP fallback (added 2026-12-26): from Lambda
# ap-southeast-2 the system resolver fails for gob.mx AND DoH
# (Cloudflare + Google) returns SERVFAIL (status 2) for www/apex
# A+AAAA, while locally DoH returns A=201.144.153.154 (both
# providers agree, no AAAA) and TCP/TLS to that IP with SNI
# www.loterianacional.gob.mx worked end-to-end. So when system DNS
# and DoH both fail, connect to the fallback IPs below. Verified
# 2026-12-26 via DoH from the local machine; if the official IP
# changes, update the MX_FALLBACK_IPS env var (comma-separated)
# without a code change — set it empty to disable the fallback.
# Safety: TLS certificate validation against the SNI hostname
# (www.loterianacional.gob.mx) still protects against connecting
# to a wrong/reassigned host; a stale IP fails the handshake
# instead of silently serving another site's content.
DOH_PROVIDERS = (
    ("cloudflare", "https://cloudflare-dns.com/dns-query", "1.1.1.1"),
    ("google", "https://dns.google/resolve", "8.8.8.8"),
)
_DNS_TYPE = {"A": 1, "AAAA": 28, "CNAME": 5}
DEFAULT_FALLBACK_IPS = ["201.144.153.154"]
_FALLBACK_HOSTS = {"www.loterianacional.gob.mx",
                   "loterianacional.gob.mx"}


def _fallback_ips():
    """Hardcoded last-resort IPs from MX_FALLBACK_IPS env
    (comma-separated), defaulting to DEFAULT_FALLBACK_IPS.
    Env set-but-empty disables the fallback. Invalid entries are
    ignored with a warning."""
    raw = os.environ.get("MX_FALLBACK_IPS")
    if raw is None:
        return list(DEFAULT_FALLBACK_IPS)
    ips = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ips.append(str(ipaddress.IPv4Address(part)))
        except ValueError:
            print(f"WARNING: ignoring invalid MX_FALLBACK_IPS "
                  f"entry {part!r}", file=sys.stderr)
    return ips


def _doh_get_json(url, host, ip):
    """GET a DoH JSON URL. Plain urllib first; if resolving the DoH
    hostname itself fails, connect to the provider's anycast IP with
    SNI/Host = the DoH hostname (diag showed TCP 1.1.1.1:443 works
    from Lambda even when its resolver fails)."""
    headers = {"Accept": "application/dns-json",
               "User-Agent": "lotteryspeed-scraper"}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError):
        parts = urllib.parse.urlsplit(url)
        path = parts.path + ("?" + parts.query if parts.query else "")
        ctx = ssl.create_default_context()
        raw = socket.create_connection((ip, 443), timeout=10)
        tls = ctx.wrap_socket(raw, server_hostname=host)
        conn = http.client.HTTPSConnection(host, 443, timeout=10,
                                           context=ctx)
        conn.sock = tls
        try:
            conn.request("GET", path,
                         headers={**headers, "Host": host,
                                  "Connection": "close"})
            resp = conn.getresponse()
            body = resp.read()
            if resp.status >= 400:
                raise ScrapeError(f"DoH HTTP {resp.status} for {url}")
            return json.loads(body.decode("utf-8", "replace"))
        finally:
            conn.close()


def doh_query(name, qtype, provider=None):
    """One DoH JSON query. Returns {provider, status, answers} with
    the raw Answer list. Raises ScrapeError if the provider is
    unreachable or returns unparseable JSON."""
    providers = [p for p in DOH_PROVIDERS
                 if provider is None or p[0] == provider]
    last_err = None
    for label, base, ip in providers:
        url = (f"{base}?name={urllib.parse.quote(name)}"
               f"&type={qtype}")
        host = urllib.parse.urlsplit(base).hostname
        try:
            data = _doh_get_json(url, host, ip)
        except Exception as e:  # try next provider
            last_err = e
            continue
        return {"provider": label, "status": data.get("Status"),
                "answers": data.get("Answer") or []}
    raise ScrapeError(f"DoH query failed for {name} {qtype}: {last_err}")


def _doh_addresses(name, qtype):
    """All addresses of qtype for name across DoH providers
    (CNAMEs in the answer are ignored; providers return the final
    A/AAAA alongside)."""
    want = _DNS_TYPE[qtype]
    addrs, errors = [], []
    for label, _base, _ip in DOH_PROVIDERS:
        try:
            result = doh_query(name, qtype, provider=label)
        except ScrapeError as e:
            errors.append(str(e))
            continue
        for ans in result["answers"]:
            if ans.get("type") == want and ans.get("data") \
                    and ans["data"] not in addrs:
                addrs.append(ans["data"])
        if addrs:
            break
    return addrs, errors


def _resolve_ipv4_with_source(host):
    """(IPv4 addresses, source) for host: system resolver first,
    then DoH, then the hardcoded-IP last resort (Lambda/gob.mx
    case, see DEFAULT_FALLBACK_IPS). Raises ScrapeError with a
    clear diagnosis when every path fails."""
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET,
                                   socket.SOCK_STREAM)
        addrs = []
        for info in infos:
            if info[4][0] not in addrs:
                addrs.append(info[4][0])
        if addrs:
            return addrs, "system"
        dns_err = "getaddrinfo returned no IPv4 addresses"
    except socket.gaierror as e:
        dns_err = f"getaddrinfo AF_INET failed: {e}"
    addrs, doh_errors = _doh_addresses(host, "A")
    if addrs:
        return addrs, "doh"
    # System DNS and DoH both failed (from Lambda, DoH SERVFAILs
    # for gob.mx): last resort is the hardcoded official IP.
    if host in _FALLBACK_HOSTS:
        fallback = _fallback_ips()
        if fallback:
            print(f"WARNING: DNS resolution failed for {host} "
                  f"(system: {dns_err}; DoH errors: "
                  f"{doh_errors or 'none'}) — using hardcoded "
                  f"fallback IPs {fallback} (MX_FALLBACK_IPS)",
                  file=sys.stderr)
            return fallback, "fallback"
    aaaa, _ = _doh_addresses(host, "AAAA")
    if aaaa:
        raise ScrapeError(
            f"{host} is IPv6-only (DoH: no A record, AAAA={aaaa}); "
            "Lambda has no IPv6 egress — an egress change is the "
            f"only fix. System resolver: {dns_err}")
    raise ScrapeError(
        f"cannot resolve {host}: {dns_err}; DoH returned no A or "
        f"AAAA records (errors: {doh_errors or 'none'})")


def _resolve_ipv4(host):
    return _resolve_ipv4_with_source(host)[0]


def _fetch_ipv4(url, headers, timeout=30, _redirects=0):
    """GET url over a forced-IPv4 connection.

    Lambda (ap-southeast-2) has no IPv6 egress, and its resolver
    cannot resolve loterianacional.gob.mx at all (gaierror -2;
    Errno 16 via AF_UNSPEC — diag 2026-12-26). Resolve A records
    only (system resolver, then DNS-over-HTTPS, then hardcoded-IP
    last resort — see _resolve_ipv4_with_source), connect to the
    IPv4 address, but keep TLS SNI / certificate hostname and the
    Host header as the real hostname. Raises ScrapeError on
    resolution failure, HTTP >= 400, or fallback-IP connect
    failure; OSError on other network failure.
    """
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname
    port = parts.port or 443
    ips, source = _resolve_ipv4_with_source(host)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    last_err = None
    for ip in ips:
        conn = None
        try:
            raw = socket.create_connection((ip, port), timeout=timeout)
            ctx = ssl.create_default_context()
            tls = ctx.wrap_socket(raw, server_hostname=host)
            conn = http.client.HTTPSConnection(host, port,
                                               timeout=timeout,
                                               context=ctx)
            conn.sock = tls  # pre-connected; request() won't reconnect
            conn.request("GET", path,
                         headers={**headers, "Host": host,
                                  "Connection": "close"})
            resp = conn.getresponse()
            body = resp.read()
            status, location = resp.status, resp.getheader("Location")
            conn.close()
            if status in (301, 302, 303, 307, 308) and location:
                if _redirects >= 3:
                    raise ScrapeError(f"official source redirect loop "
                                      f"for {url}")
                return _fetch_ipv4(
                    urllib.parse.urljoin(url, location), headers,
                    timeout=timeout, _redirects=_redirects + 1)
            if status >= 400:
                via = (f" via hardcoded fallback IP {ip}"
                        if source == "fallback" else "")
                raise ScrapeError(f"official source HTTP {status} "
                                  f"for {url}{via}")
            return body.decode("utf-8", "replace")
        except ScrapeError:
            raise
        except OSError as e:  # connect/TLS/read failure: try next A
            last_err = e
            if conn is not None:
                conn.close()
    if source == "fallback":
        raise ScrapeError(
            f"official source unreachable for {url}: system DNS "
            f"and DoH failed and hardcoded fallback IPs {ips} "
            f"were tried but connect/TLS failed: {last_err}. "
            "The official IP may have changed — verify the "
            "current A record and update MX_FALLBACK_IPS.")
    raise last_err


def _fetch_urllib(url, headers, timeout=30):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def fetch_results_html():
    """Official results page, cached 60s so one Lambda invocation
    checking 8 games fetches once. Forced IPv4 with DoH fallback
    (see _fetch_ipv4/_resolve_ipv4), 2 retries with backoff on
    network errors. Resolution failure raises ScrapeError
    immediately (next poll retries)."""
    if _cache["html"] and time.time() - _cache["at"] < 60:
        return _cache["html"]
    body = None
    last_err = None
    for attempt in range(3):
        if attempt:
            time.sleep(attempt)  # 1s, then 2s backoff
        try:
            body = _fetch_ipv4(RESULTS_URL, HEADERS, timeout=30)
            break
        except OSError as e:
            last_err = e
    if body is None:
        # IPv4 path exhausted: last-resort urllib (original behaviour;
        # also the path that works behind the dev VM's proxy DNS,
        # where direct TLS to the resolved address fails).
        try:
            body = _fetch_urllib(RESULTS_URL, HEADERS, timeout=30)
        except urllib.error.HTTPError as e:
            raise ScrapeError(f"official source HTTP {e.code} "
                              f"for {RESULTS_URL}") from e
        except urllib.error.URLError as e:
            raise ScrapeError(f"official source unreachable: "
                              f"ipv4={last_err}; urllib={e}") from e
    if "pnlResulMelates" not in body:
        raise ScrapeError("official results page missing game panels "
                          f"({len(body)} bytes) — layout changed?")
    _cache.update(at=time.time(), html=body)
    return body


def _panel_text(page, panel):
    """Visible text of one game panel (up to the next panel)."""
    starts = [(m.group(1), m.start())
              for m in re.finditer(r'id="(pnlResul[^"]+)"', page)]
    for i, (name, start) in enumerate(starts):
        if name == panel:
            end = starts[i + 1][1] if i + 1 < len(starts) else len(page)
            seg = page[start:end]
            seg = re.sub(r"<script.*?</script>", " ", seg, flags=re.S)
            seg = re.sub(r"<style.*?</style>", " ", seg, flags=re.S)
            seg = re.sub(r"<[^>]+>", " ", seg)
            return re.sub(r"\s+", " ", _html.unescape(seg)).strip()
    raise ScrapeError(f"panel {panel} not found on official results page")


def _date(text, game):
    m = re.search(r"Fecha (\d{2})/(\d{2})/(\d{4})", text)
    if not m:
        raise ScrapeError(f"{game}: no Fecha in official panel: {text[:160]!r}")
    d, mo, y = (int(x) for x in m.groups())
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _check_main(game, main, count, lo, hi):
    if len(main) != count or len(set(main)) != count \
            or any(not lo <= n <= hi for n in main):
        raise ScrapeError(f"{game}: invalid main numbers {main} "
                          f"(want {count} distinct in {lo}-{hi})")


def _bolsa(value):
    return f"${value} millones" if value else None


def parse_panel(game, text):
    """Panel text -> draw dict (without scraped_at). Raises ScrapeError."""
    date = _date(text, game)
    base = {"date": date, "game": game, "game_name": GAMES[game]["name"],
            "prize_breakdown": [], "next_draw_date": None,
            "next_jackpot": None, "next_draw_promo": None,
            "source_url": RESULTS_URL}
    if game == "melate":
        pat = (r"Número ganador {name} ((?:\d{{2}} ){{5}}\d{{2}})"
               r"(?:-(\d{{2}}))? Bolsa acumulada ([\d.]+)")
        rounds = []
        for name in ("Melate", "Revancha", "Revanchita"):
            m = re.search(pat.format(name=name), text)
            if not m:
                raise ScrapeError(f"melate: {name} not found in panel: {text[:200]!r}")
            main = [int(x) for x in m.group(1).split()]
            _check_main("melate", main, 6, 1, 56)
            extra = [int(m.group(2))] if m.group(2) else []
            if extra and (extra[0] in main or not 1 <= extra[0] <= 56):
                raise ScrapeError(f"melate: adicional {extra} conflicts {main}")
            rounds.append({"label": name, "main": main, "extra": extra,
                           "bolsa_millones": float(m.group(3))})
        m = re.search(r"Bolsa acumulada ([\d.]+) Millones Sorteo (\d+)", text)
        if not m:
            raise ScrapeError(f"melate: sorteo not found: {text[:200]!r}")
        return {**base, "draw_no": int(m.group(2)), "rounds": rounds,
                "extra_label": "Adicional",
                "jackpot": _bolsa(m.group(1))}
    if game == "melate-retro":
        m = re.search(r"Número ganador ((?:\d{2} ){5}\d{2})-(\d{2}) "
                      r"Bolsa acumulada ([\d.]+) Millones Sorteo (\d+)", text)
        if not m:
            raise ScrapeError(f"melate-retro: pattern not found: {text[:200]!r}")
        main = [int(x) for x in m.group(1).split()]
        _check_main(game, main, 6, 1, 39)
        extra = [int(m.group(2))]
        if extra[0] in main or not 1 <= extra[0] <= 39:
            raise ScrapeError(f"melate-retro: adicional {extra} conflicts {main}")
        return {**base, "draw_no": int(m.group(4)),
                "rounds": [{"main": main, "extra": extra}],
                "extra_label": "Adicional", "jackpot": _bolsa(m.group(3))}
    if game == "chispazo":
        found = re.findall(r"Número ganador ((?:\d{2} ){4}\d{2}) Sorteo (\d+)", text)
        if len(found) != 2:
            raise ScrapeError(f"chispazo: want 2 draws, found {len(found)}: {text[:200]!r}")
        rounds = []
        for (nums, sorteo), (label, t) in zip(found, CHISPAZO_SLOTS):
            main = [int(x) for x in nums.split()]
            _check_main(game, main, 5, 1, 28)
            rounds.append({"label": label, "time": t, "draw_no": int(sorteo),
                           "main": main, "extra": []})
        if rounds[1]["draw_no"] != rounds[0]["draw_no"] + 1:
            raise ScrapeError(f"chispazo: sorteo numbers not consecutive: {rounds}")
        return {**base, "draw_no": rounds[-1]["draw_no"], "rounds": rounds,
                "extra_label": None, "jackpot": None}
    if game == "tris":
        rounds = []
        for label, t in TRIS_SLOTS:
            m = re.search(re.escape(label) +
                          r" Número ganador (\d{5}) Sorteo (\d+)", text)
            if not m:
                raise ScrapeError(f"tris: slot {label} not found: {text[:240]!r}")
            rounds.append({"label": label, "time": t,
                           "draw_no": int(m.group(2)),
                           "main": [int(c) for c in m.group(1)],
                           "extra": [], "digits": m.group(1)})
        nos = [r["draw_no"] for r in rounds]
        if nos != list(range(nos[0], nos[0] + 5)):
            raise ScrapeError(f"tris: sorteo numbers not consecutive: {nos}")
        return {**base, "draw_no": nos[-1], "rounds": rounds,
                "extra_label": None, "jackpot": None}
    # Traditional billete draws
    m = re.search(r"Billete 1° Lugar (\d+) Sorteo (\d+) Fecha [\d/]+ "
                  r"Num\. Terminacion(?: / Signo)? (\d)(?: / ([A-ZÁÉÍÓÚÑ]+))?",
                  text)
    if not m:
        raise ScrapeError(f"{game}: billete pattern not found: {text[:200]!r}")
    billete, sorteo, terminacion, signo = m.groups()
    width = 4 if game == "sorteo-zodiaco" else 5
    if len(billete) != width or not (0 <= int(billete) <= (9999 if width == 4 else 60000)):
        raise ScrapeError(f"{game}: invalid billete {billete!r}")
    if int(billete[-1]) != int(terminacion):
        raise ScrapeError(f"{game}: terminación {terminacion} != billete {billete}")
    draw = {**base, "draw_no": int(sorteo),
            "rounds": [{"main": [int(c) for c in billete], "extra": [],
                        "digits": billete}],
            "extra_label": None, "jackpot": None,
            "billete": billete, "terminacion": terminacion}
    if signo:
        draw["signo"] = signo.title()
    return draw


def _numbers_signature(draw):
    return [(r.get("label"), tuple(r["main"]), tuple(r["extra"]))
            for r in draw["rounds"]]


def scrape_game(game, stored_latest=None, stored_history=None, page=None):
    """Fetch + validate one game. Returns {latest, history, is_new,
    warnings} (uk/es shape). Raises ScrapeError on any problem."""
    if game not in GAMES:
        raise ScrapeError(f"unknown Mexico game: {game!r}")
    page = page if page is not None else fetch_results_html()
    draw = parse_panel(game, _panel_text(page, GAMES[game]["panel"]))
    draw["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings = []
    history = list(stored_history or [])
    is_new = stored_latest is None or draw["draw_no"] > stored_latest["draw_no"]
    if stored_latest is not None:
        if draw["draw_no"] < stored_latest["draw_no"]:
            raise ScrapeError(
                f"{game}: official sorteo {draw['draw_no']} older than "
                f"stored {stored_latest['draw_no']} — refusing to regress")
        if draw["draw_no"] == stored_latest["draw_no"] and \
                _numbers_signature(draw) != _numbers_signature(stored_latest):
            raise ScrapeError(
                f"{game}: numbers for sorteo {draw['draw_no']} changed vs "
                "stored copy — refusing to publish")
        # Expected sorteo step between polls of this game.
        step = {"tris": 5, "chispazo": 2}.get(game, 1)
        gap = draw["draw_no"] - stored_latest["draw_no"]
        if gap > step:
            warnings.append(
                f"{game}: sorteo gap {stored_latest['draw_no']} -> "
                f"{draw['draw_no']} (missed draws not in history; "
                "official panel shows latest only)")
    if is_new:
        entry = {k: draw[k] for k in
                 ("date", "draw_no", "rounds", "jackpot") if k in draw}
        for k in ("billete", "terminacion", "signo"):
            if k in draw:
                entry[k] = draw[k]
        history = [entry] + [h for h in history
                             if h["draw_no"] != draw["draw_no"]]
    return {"latest": draw, "history": history,
            "is_new": is_new, "warnings": warnings}


def run(data_dir):
    import json as _json
    import os as _os
    results, all_warnings = {}, []
    for game in GAMES:
        stored_latest = stored_history = None
        for suffix in ("", "-history"):
            path = _os.path.join(data_dir, f"{game}{suffix}.json")
            try:
                with open(path, encoding="utf-8") as f:
                    value = _json.load(f)
            except (FileNotFoundError, _json.JSONDecodeError):
                value = None
            if suffix:
                stored_history = value or []
            else:
                stored_latest = value
        result = scrape_game(game, stored_latest, stored_history)
        _os.makedirs(data_dir, exist_ok=True)
        for name, payload in ((f"{game}.json", result["latest"]),
                              (f"{game}-history.json", result["history"])):
            tmp = _os.path.join(data_dir, name + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                _json.dump(payload, f, ensure_ascii=False, indent=1)
            _os.replace(tmp, _os.path.join(data_dir, name))
        results[game] = result["latest"]
        all_warnings.extend(result["warnings"])
    return results, all_warnings


def main(argv=None):
    import os as _os
    import sys
    argv = argv if argv is not None else sys.argv[1:]
    here = _os.path.dirname(_os.path.abspath(__file__))
    data_dir = _os.path.join(here, "..", "data", "mx")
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
        print(f"{d['game_name']}: sorteo {d['draw_no']} {d['date']}  "
              f"{d['rounds']}  bolsa={d.get('jackpot')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
