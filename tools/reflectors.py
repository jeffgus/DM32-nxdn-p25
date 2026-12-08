#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""Gather what is published about D-STAR and XLX/URF reflectors (REF, XRF, DCS, XLX) into one file: a description per
reflector and per module, its country, the software behind it, and which modes reach it, module by module where the
reflector says.

  reflectors.py [--out DIR] [--hosts-dir DIR] [--no-dashboards] [--workers N] [--timeout S] [--cache DIR]

Sources, one polite pass (docs/data/dstar/README.md):
  - the hotspot host files (DPlus_Hosts, DExtra_Hosts, DCS_Hosts, XLXHosts, and YSF_Hosts, P25_Hosts, NXDN_Hosts,
    M17_Hosts only to see which other modes reach the same address) from www.pistar.uk, or a copy of a hotspot's
    /usr/local/etc given with --hosts-dir;
  - the XLX network's registry, xlxapi.rlx.lu (http only: no working TLS), which URF servers report to as well;
  - dstarinfo's REF module list, apps.dstarinfo.com (http only);
  - each XLX/URF/XRF/DCS address's own dashboard: the main page, index.php?show=modules, and the usual other places.
DVRef (dvref.com) is not fetched: its robots.txt turns automated agents away.

Writes into --out (default research/reflectors, which git ignores):
  reflectors.json   every reflector with what was found, and the survey counts
  ref-modules.tsv, dcs-modules.tsv, xrf-modules.tsv, xlx-modules.tsv, xlx-reflectors.tsv
                    the lists in docs/data/dstar's formats, which net_write.py reads
None of the sources states reuse terms: the output is for the user's own radio until the owners agree otherwise.
"""
import argparse
import concurrent.futures as cf
import hashlib
import html
import ipaddress
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "dm32-reflector-list/1.0 (+https://github.com/jeffgus/DM32-nxdn-p25)"
PISTAR = "https://www.pistar.uk/downloads/"
XLXAPI = "http://xlxapi.rlx.lu/api.php?do=GetReflectorList"
DSTARINFO = "http://apps.dstarinfo.com/reflectors.aspx"
HOSTFILES = {"REF": "DPlus_Hosts.txt", "XRF": "DExtra_Hosts.txt", "DCS": "DCS_Hosts.txt", "XLX": "XLXHosts.txt"}
OTHER_HOSTFILES = {"ysf": "YSF_Hosts.txt", "p25": "P25_Hosts.txt", "nxdn": "NXDN_Hosts.txt", "m17": "M17_Hosts.txt"}
DASH_PATHS = ("", "index.php?show=modules", "db/", "dashboard/", "xlx/", "_monitor.html")
MODES = ("dstar", "dmr", "ysf", "nxdn", "p25", "m17")
MODE_WORDS = {"dstar": r"d-?star|dplus|dextra|dcs|\bref\b|\bxrf\b", "dmr": r"\bdmr", "ysf": r"\bysf|fusion|c4fm|wires",
              "nxdn": r"\bnxdn", "p25": r"\bp-?25|imbe", "m17": r"\bm17"}


# --- fetching ---

class Fetcher:
    def __init__(self, cache, timeout):
        self.cache = cache
        self.timeout = timeout
        if cache:
            cache.mkdir(parents=True, exist_ok=True)

    def get(self, url, timeout=None):
        """The body as text, or None. Cached by URL so a second run (or a crash) asks nobody again"""
        key = self.cache / hashlib.sha1(url.encode()).hexdigest() if self.cache else None
        if key and key.exists():
            b = key.read_bytes()
            return None if b == b"\0none" else b.decode("utf-8", "replace")
        body = None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,text/plain,*/*"})
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                if r.status == 200:
                    raw = r.read(4 << 20)
                    cs = r.headers.get_content_charset() or "utf-8"
                    body = raw.decode(cs, "replace")
        except (urllib.error.URLError, OSError, ValueError, UnicodeError):
            body = None
        if key:
            key.write_bytes(body.encode() if body is not None else b"\0none")
        return body


# --- host files ---

def parse_hosts(text, kind):
    """{name: (address, port)} of a host file: 'REF001<TAB>host' or XLX 'nnn;ip;port'"""
    out = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if kind == "XLX" and ";" in line:
            f = line.split(";")
            if re.fullmatch(r"[0-9A-Z]{3}", f[0].strip()):
                out["XLX" + f[0].strip()] = (f[1].strip(), f[2].strip() if len(f) > 2 else "")
            continue
        f = re.split(r"[\t ;]+", line)
        if len(f) >= 2 and re.fullmatch(kind + r"[0-9A-Z]{3}", f[0]):   # (DCS_Hosts also lists the XLX names)
            out[f[0]] = (f[1], f[2] if len(f) > 2 else "")
    return out


def parse_other_hosts(text):
    """[address] of a YSF/P25/NXDN/M17 host file, with its designator: [(designator, address)]"""
    out = []
    for line in (text or "").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = re.split(r"[;\t]", line.strip())
        addrs = [x.strip() for x in f[1:] if re.fullmatch(r"[0-9A-Za-z.\-]+\.[A-Za-z0-9\-]+", x.strip())]
        if addrs:
            out.append((f[0].strip(), addrs[0]))
    return out


_dns = {}


def resolve(addr):
    """An address as an IP (hostnames looked up once; '' when it doesn't resolve)"""
    try:
        return str(ipaddress.ip_address(addr))
    except ValueError:
        pass
    if addr not in _dns:
        try:
            _dns[addr] = socket.gethostbyname(addr)
        except OSError:
            _dns[addr] = ""
    return _dns[addr]


# --- XLX registry ---

def parse_xlxapi(text):
    out = {}
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        # comments carry stray '<>' ("DStar <> DMR"): escape what isn't a tag and try again
        fixed = re.sub(r"<(?!/?[a-zA-Z]+>|\?)", "&lt;", text)
        fixed = re.sub(r"&(?!lt;|gt;|amp;|quot;|apos;|#)", "&amp;", fixed)
        try:
            root = ET.fromstring(fixed)
        except ET.ParseError:
            return out
    for r in root.iter("reflector"):
        g = lambda k: (r.findtext(k) or "").strip()  # noqa: E731
        name = g("name").upper()
        if re.fullmatch(r"XLX[0-9A-Z]{3}", name):
            out[name] = {"ip": g("lastip"), "dashboard": g("dashboardurl"), "country": g("country"),
                         "comment": g("comment"), "lastcontact": int(g("lastcontact") or 0)}
    return out


# --- dstarinfo REF list ---

class Cells(HTMLParser):
    """Tables as rows of cell texts (a <br> becomes ' / ')"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell, self.depth = [], None, None, 0
        self.th = []        # (text) of <th> cells, in order
        self.in_th = False
        self.title = ""
        self.in_title = False
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
            self.in_th = tag == "th"
        elif tag == "br" and self.cell is not None:
            self.cell.append(" / ")
        elif tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            t = re.sub(r"\s+", " ", "".join(self.cell)).strip(" /")
            if self.row is not None:
                self.row.append(t)
            if self.in_th:
                self.th.append(t)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.in_title:
            self.title += data
        self.text.append(data)


def cells(text):
    p = Cells()
    try:
        p.feed(text or "")
        p.close()
    except Exception:  # noqa: BLE001 (a broken page gives what was read)
        pass
    return p


def parse_dstarinfo(text):
    """{REFnnnM: {use, location, speed}}"""
    out = {}
    for row in cells(text).rows:
        if row and re.fullmatch(r"REF\d{3}[A-Z]", row[0]):
            rest = [c for c in row[1:] if c and c not in ("Status", "Usage Guide", "Information")]
            speed = next((c for c in rest if re.fullmatch(r"\d+\s*[GM]bps", c)), "")
            rest = [c for c in rest if c != speed]
            out[row[0]] = {"use": rest[0] if rest else "", "location": rest[1] if len(rest) > 1 else "",
                           "speed": speed}
    return out


# --- dashboards ---

def modes_in(text):
    t = text.lower()
    return [m for m in MODES if re.search(MODE_WORDS[m], t)]


def letters(spec):
    """'A-G', 'ABC', 'A,B,C' -> 'ABCDEFG'"""
    out = ""
    for a, b in re.findall(r"([A-Z])(?:\s*-\s*([A-Z]))?", spec.upper()):
        out += "".join(chr(c) for c in range(ord(a), ord(b or a) + 1))
    return "".join(sorted(set(out)))


def read_dashboard(page):
    """What one dashboard page says: {title, software, number, modules: {L: {name, modes, transcoded}}}"""
    p = cells(page)
    title = re.sub(r"\s+", " ", html.unescape(p.title)).strip()
    text = " ".join(p.text)
    info = {"title": title[:120], "modules": {}}
    m = re.search(r"\b(XLX|URF|XRF|DCS|REF)\s?-?(\d[0-9A-Z]{2}|[0-9A-Z]{2}\d)\b", title, re.I) or \
        re.search(r"\b(XLX|URF|XRF|DCS)\s?(\d[0-9A-Z]{2}|[0-9A-Z]{2}\d)\b", text[:4000], re.I)
    if m:
        info["family"], info["number"] = m.group(1).upper(), m.group(2).upper()
    low = text.lower()
    if "urfd" in low or re.search(r"\burf\d{3}\b", low) or (m and m.group(1).upper() == "URF"):
        info["software"] = "urfd"
    elif "xlxd" in low or (m and m.group(1).upper() == "XLX"):
        info["software"] = "xlxd"
    elif "xrfd" in low:
        info["software"] = "xrfd"
    elif "dcs" in low and "_monitor" in low:
        info["software"] = "dcs"
    # module rows: a single letter first, with a module link name (REF256AL, XRF001A, DCS001A) or 4001-4026 in the row
    for row in p.rows:
        if len(row) >= 2 and re.fullmatch(r"[A-Z]", row[0]):
            joined = " ".join(row)
            if not (re.search(r"\b(REF|XRF|DCS|XLX)\d{3}[A-Z]", joined) or re.search(r"\b40[0-2]\d\b", joined)
                    or len(row) <= 4):
                continue
            mod = info["modules"].setdefault(row[0], {})
            name = row[1]
            tc = next((c for c in row if re.match(r"TC\s*:", c)), None)
            direct = next((c for c in row if re.match(r"Direct\s*:", c, re.I)), None)
            if tc:
                mod["transcoded"] = True
                mod["modes"] = modes_in(tc.split(":", 1)[1])
            elif direct:
                mod["transcoded"] = False
                mod["modes"] = modes_in(direct.split(":", 1)[1])
            name = re.sub(r"^TC\s*\|\s*", "", name).strip()
            if name and not re.fullmatch(r"\d+|-|REF\d{3}[A-Z]+", name):
                mod["name"] = name[:40]
    # the main page's module headers: <th>Name<br />A</th>
    for t in p.th:
        mm = re.fullmatch(r"(.+?) / ([A-Z])", t)
        if mm and len(mm.group(1)) <= 40:
            info["modules"].setdefault(mm.group(2), {}).setdefault("name", mm.group(1))
    # 'TC A-G' / 'transcoded modules: ABC' anywhere on the page
    tcm = re.search(r"\b(?:TC|transcod\w*(?: modules?)?)\s*[:=]?\s*([A-Z](?:\s*[-,]?\s*[A-Z])+)\b", text)
    if tcm:
        info["tc_claim"] = letters(tcm.group(1))
    return info


def survey_host(fetch, addr, dashboard_url):
    """Every page tried for one address; the best reading of them (the one naming most modules)"""
    bases = []
    if dashboard_url:
        u = dashboard_url.strip()
        u = re.sub(r"index\.php.*$", "", u)
        bases.append(u if u.endswith("/") else u + "/")
    for scheme in ("http", "https"):
        b = f"{scheme}://{addr}/"
        if b not in bases:
            bases.append(b)
    best, tried = None, 0
    for base in bases:
        for path in DASH_PATHS:
            if path == "_monitor.html" and not base.startswith("http://"):
                continue
            page = fetch.get(base + path)
            tried += 1
            if not page:
                if path == "":
                    break       # nothing answers at this base: don't try its sub-pages
                continue
            info = read_dashboard(page)
            info["url"] = base + path
            score = len(info["modules"]) * 4 + sum(1 for x in info["modules"].values() if "modes" in x) * 8 + \
                (2 if info.get("software") else 0) + (1 if info.get("number") is not None else 0)
            if best is None or score > best[0]:
                best = (score, info)
            if path == "index.php?show=modules" and info["modules"]:
                break
        if best and best[0] >= 8:
            break
    return (best[1] if best else None), tried


# --- putting it together ---

def comment_claims(comment):
    """Modes and transcoded modules an operator's comment claims: (modes, 'ABC' or '')"""
    modes = modes_in(comment)
    tc = ""
    # "TC A-G", "transcoded: ABC", "Module A Transcoder", "modules A and B transcoded"
    for pat in (r"\b(?:TC|transcod\w*(?:\s+modules?)?)\s*[:=]?\s*([A-Z](?:\s*[-,/&]\s*[A-Z]|[A-Z])*)\b",
                r"\bmod(?:ule)?s?\s+([A-Z](?:\s*(?:[-,/&]|and)\s*[A-Z])*)\s*(?:is\s+|are\s+|=\s*|:\s*)?(?:a\s+)?transcod"):
        for m in re.finditer(pat, comment, re.I):
            if re.fullmatch(r"[A-Z](?:\s*(?:[-,/&]|and)\s*[A-Z]|[A-Z])*", m.group(1).strip()):
                tc += letters(re.sub(r"\band\b", ",", m.group(1)))
    return modes, "".join(sorted(set(tc)))


def build(args):
    fetch = Fetcher(Path(args.cache) if args.cache else None, args.timeout)
    hosts_text = {}
    for kind, fn in {**HOSTFILES, **OTHER_HOSTFILES}.items():
        if args.hosts_dir:
            p = Path(args.hosts_dir) / fn
            alt = Path(args.hosts_dir) / fn.replace("_Hosts", "Hosts")
            hosts_text[kind] = (p if p.exists() else alt).read_text(errors="replace") if (p.exists() or alt.exists()) else ""
        else:
            hosts_text[kind] = fetch.get(PISTAR + fn, 60) or ""
    lists = {k: parse_hosts(hosts_text[k], k) for k in HOSTFILES}
    other = {k: parse_other_hosts(hosts_text[k]) for k in OTHER_HOSTFILES}
    xlx = parse_xlxapi(fetch.get(XLXAPI, 60) or "")
    refinfo = parse_dstarinfo(fetch.get(DSTARINFO, 60) or "")
    print(f"host files: " + ", ".join(f"{k} {len(v)}" for k, v in lists.items()) +
          f"; XLX registry {len(xlx)}; dstarinfo REF modules {len(refinfo)}", file=sys.stderr)

    # one record per reflector name
    recs = {}
    for kind, entries in lists.items():
        for name, (addr, port) in entries.items():
            recs[name] = {"name": name, "kind": kind, "number": name[3:], "address": addr, "port": port}
    for name, x in xlx.items():
        r = recs.setdefault(name, {"name": name, "kind": "XLX", "number": name[3:], "address": x["ip"],
                                   "port": ""})
        r.update(country=x["country"], comment=x["comment"], dashboard=x["dashboard"])
    # addresses, and the XLX reflector at each one
    for r in recs.values():
        r["ip"] = resolve(r["address"]) if r["address"] else ""
    xlx_at = {}
    for r in recs.values():
        if r["kind"] == "XLX" and r["ip"]:
            xlx_at.setdefault((r["ip"], r["number"]), r["name"])
            xlx_at.setdefault((r["ip"], None), r["name"])
    for r in recs.values():
        if r["kind"] != "XLX":
            backing = xlx_at.get((r["ip"], r["number"]))
            if backing:
                r["xlx"] = backing      # the same server, same number: an XLX (or URF) reached by this name
    other_at = {}
    for mode, entries in other.items():
        for desig, addr in entries:
            ip = resolve(addr)
            if ip:
                other_at.setdefault(ip, {}).setdefault(mode, []).append(desig)

    # dashboards: one survey per address
    survey = {}
    if not args.no_dashboards:
        jobs = {}
        for r in recs.values():
            if r["kind"] == "REF" and "xlx" not in r:
                continue        # REF servers (drefd) have no dashboard of this kind; dstarinfo covers them
            addr = r["ip"] or r["address"]
            if addr and addr not in jobs:
                x = recs.get(r.get("xlx") or r["name"]) if r["kind"] == "XLX" or r.get("xlx") else None
                jobs[addr] = (x or {}).get("dashboard", "")
        print(f"surveying {len(jobs)} addresses with {args.workers} at a time", file=sys.stderr)
        done = 0
        with cf.ThreadPoolExecutor(args.workers) as ex:
            futs = {ex.submit(survey_host, fetch, a, d): a for a, d in jobs.items()}
            for f in cf.as_completed(futs):
                done += 1
                try:
                    survey[futs[f]] = f.result()[0]
                except Exception:  # noqa: BLE001
                    survey[futs[f]] = None
                if done % 50 == 0:
                    print(f"  {done}/{len(jobs)}", file=sys.stderr)

    # what each reflector is, and which modes reach it
    for r in recs.values():
        x = recs.get(r.get("xlx")) if r.get("xlx") else (r if r["kind"] == "XLX" else None)
        dash = survey.get(r["ip"] or r["address"])
        if dash and dash.get("number") is not None and dash["number"] != r["number"] and not x:
            dash = None     # the address's dashboard is another reflector's
        sw = (dash or {}).get("software")
        comment = (x or {}).get("comment", "")
        if not sw and x:
            sw = "urfd" if re.search(r"\burf", comment + " " + (x.get("dashboard") or ""), re.I) else "xlxd"
        if not sw:
            sw = {"REF": "dplus", "XRF": "xrfd", "DCS": "dcs"}.get(r["kind"], "")
        r["software"] = sw
        if x and r is not x:
            r["country"], r["comment"] = x.get("country", ""), comment
        reach = set()
        if r["kind"] in ("REF", "XRF", "DCS"):
            reach.add("dstar")
        if x:
            reach.update(["dstar", "dmr"])      # D-STAR by its DCS/XRF name, DMR through the hotspot's XLX network
        for mode, desigs in other_at.get(r["ip"], {}).items():
            reach.add(mode)
            r.setdefault("also", {})[mode] = sorted(set(desigs))[:8]
        claimed, tc = comment_claims(comment)
        r["reach"] = sorted(reach)
        r["claimed"] = sorted(set(claimed) - reach)
        mods = {}
        if dash:
            r["dashboard_seen"] = dash.get("url")
            mods = {k: dict(v) for k, v in dash["modules"].items()}
            tc = tc or dash.get("tc_claim", "")
        if r["kind"] == "REF":
            for k, v in refinfo.items():
                if k[:6] == r["name"]:
                    mods.setdefault(k[6], {})["name"] = v["use"]
                    if v["location"]:
                        mods[k[6]]["location"] = v["location"]
        for letter in tc:
            m = mods.setdefault(letter, {})
            m.setdefault("transcoded", True)
        r["modules"] = dict(sorted(mods.items()))
        r["transcoding_known"] = any("transcoded" in m for m in mods.values())
    return recs, survey


def write(recs, survey, out):
    out.mkdir(parents=True, exist_ok=True)
    rows = sorted(recs.values(), key=lambda r: (r["kind"], r["number"]))
    surveyed = [s for s in survey.values() if s is not None]
    stats = {
        "reflectors": {k: sum(1 for r in rows if r["kind"] == k) for k in ("REF", "XRF", "DCS", "XLX")},
        "addresses_surveyed": len(survey),
        "dashboards_answered": len(surveyed),
        "dashboards_with_module_names": sum(1 for s in surveyed if any("name" in m for m in s["modules"].values())),
        "dashboards_with_per_module_modes": sum(1 for s in surveyed if any("modes" in m for m in s["modules"].values())),
        "software": {sw: sum(1 for r in rows if r.get("software") == sw) for sw in sorted({r.get("software") or "" for r in rows})},
        "xlx_with_transcoding_known": sum(1 for r in rows if r["kind"] == "XLX" and r["transcoding_known"]),
        "xrf_dcs_backed_by_xlx": sum(1 for r in rows if r["kind"] in ("XRF", "DCS") and r.get("xlx")),
        "ref_backed_by_xlx": sum(1 for r in rows if r["kind"] == "REF" and r.get("xlx")),
        "reach_other_modes": {m: sum(1 for r in rows if m in r["reach"]) for m in MODES},
    }
    doc = {"generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
           "sources": [PISTAR, XLXAPI, DSTARINFO, "each reflector's dashboard"],
           "terms": "No source states reuse terms. For your own radio; ask the operators before redistributing.",
           "survey": stats, "reflectors": rows}
    (out / "reflectors.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))

    def tsv(fn, lines):
        (out / fn).write_text("".join("\t".join(c.replace("\t", " ").replace("\n", " ") for c in l) + "\n"
                                      for l in lines))
    for kind, fn in (("DCS", "dcs-modules.tsv"), ("XRF", "xrf-modules.tsv"), ("XLX", "xlx-modules.tsv")):
        tsv(fn, [(r["name"] + k, m["name"]) for r in rows if r["kind"] == kind
                 for k, m in r["modules"].items() if m.get("name")])
    tsv("ref-modules.tsv", [(r["name"] + k, m.get("name", ""), m.get("location", ""), "") for r in rows
                            if r["kind"] == "REF" for k, m in r["modules"].items() if m.get("name")])
    tsv("xlx-reflectors.tsv", [(r["name"], r.get("country", ""), r.get("comment", "")) for r in rows
                               if r["kind"] == "XLX"])
    write_lists(rows, out / "lists")
    return stats


# Module names that say nothing of the module (the reflector software's defaults are kept: they say what it is for)
UNUSED = {"", "tbd", "reserved", "free", "-", "n/a", "none", "not used", "unused", "spare"}
DEFAULTS = {"int.", "regional", "national", "guest"}


def short(r):
    """A few words for a reflector: its country, else the start of its operator's comment"""
    c = (r.get("country") or "").strip()
    if not c:
        c = re.split(r"[|.;,(]", r.get("comment") or "")[0].strip()
    if len(c) > 14:
        c = c[:15].rsplit(" ", 1)[0] if " " in c[:15] else c[:14]
    return c.strip()


def earlier_names():
    """{'XRF307C': name} from the lists gathered before (docs/data/dstar in the repository, data/dstar in the computer
    tools zip): a dashboard shows only the modules in use when it is read"""
    out = {}
    for d in (ROOT / "docs/data/dstar", ROOT / "data/dstar"):
        for fn in ("ref-modules.tsv", "dcs-modules.tsv", "xrf-modules.tsv", "xlx-modules.tsv"):
            p = d / fn
            if p.exists():
                for line in p.read_text(errors="replace").splitlines():
                    f = line.split("\t")
                    if len(f) >= 2 and re.fullmatch(r"[A-Z]{3}[0-9A-Z]{3}[A-Z]", f[0]) and f[1].strip():
                        out.setdefault(f[0], f[1].strip())
    return out


def entry_name(r, m):
    """A module's name for the radio's list (24 characters): its own, or the reflector's words before a default one;
    None for a module marked unused"""
    n = re.sub(r"\s+", " ", (m.get("name") or "")).strip()
    if n.lower() in UNUSED:
        return None
    if n.lower() in DEFAULTS or not n:
        n = f"{short(r)} {n}".strip() if short(r) else n
    if m.get("transcoded"):
        n = f"{n} TC" if len(n) <= 21 else n[:21] + " TC"
    return n[:24] or None


def write_lists(rows, out, before=None):
    """Lists ready for the codeplug editor's Directories (Import) and net_write.py: D-STAR reflectors with modules
    (REF, DCS, XRF, and all three in one for a hotspot that links them all), a module per line, and each XLX
    reflector's modules through a hotspot's XLX network over DMR (a private call to 64000 + n picks module n)"""
    out.mkdir(parents=True, exist_ok=True)
    before = earlier_names() if before is None else before
    for r in rows:
        for key, name in before.items():
            if key[:6] == r["name"] or (r["kind"] == "XLX" and key[:6] == r["name"]):
                m = r["modules"].setdefault(key[6], {})
                if not m.get("name"):
                    m["name"] = name
    dstar = {"REF": [], "DCS": [], "XRF": []}
    for r in rows:
        if r["kind"] not in dstar or not r["number"].isdigit():
            continue        # (the radio links a reflector by three digits: REF00A has no number there)
        for letter, m in r["modules"].items():
            if m.get("modes") and "dstar" not in m["modes"]:
                continue        # a module for another mode only: no D-STAR user is heard there
            n = entry_name(r, m)
            if n:
                dstar[r["kind"]].append(f"{r['name']}{letter}\t{n}")
    head = "# {what}, gathered {when} by tools/reflectors.py from the XLX registry, the reflectors' dashboards{ref}.\n" \
           "# Load it in the codeplug editor (Networks, Directories, Import) for a network of kind 'modules'.\n"
    when = time.strftime("%Y-%m-%d", time.gmtime())
    for kind, lines in dstar.items():
        (out / f"dstar-{kind.lower()}.txt").write_text(
            head.format(what=f"D-STAR {kind} reflector modules", when=when,
                        ref=" and dstarinfo.com" if kind == "REF" else "") + "\n".join(lines) + "\n")
    allx = dstar["REF"] + dstar["DCS"] + dstar["XRF"]
    (out / "dstar-all.txt").write_text(head.format(what="D-STAR REF, DCS and XRF reflector modules in one list",
                                                   when=when, ref=" and dstarinfo.com") + "\n".join(allx) + "\n")
    xdir = out / "xlx-dmr"
    xdir.mkdir(exist_ok=True)
    n = 0
    for r in rows:
        if r["kind"] != "XLX" or "dmr" not in r["reach"] or not r["number"].isdigit():
            continue        # (DMRGateway's Startup is a number)
        lines = []
        for i, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 1):
            m = r["modules"].get(letter, {})
            if m.get("modes") and "dmr" not in m["modes"]:
                continue
            nm = entry_name(r, m) if m else None
            lines.append(f"{64000 + i};{letter} {nm}" if nm else f"{64000 + i};{letter}")
        (xdir / f"{r['name'].lower()}-dmr.txt").write_text(
            f"# {r['name']} modules through a hotspot's XLX network (DMRGateway Base 64000): a private call to "
            f"64000 + n picks module n. {r.get('comment', '')[:80]}\n" + "\n".join(lines) + "\n")
        n += 1
    print(f"lists: {', '.join(f'{k} {len(v)}' for k, v in dstar.items())} D-STAR modules, {n} XLX DMR lists, "
          f"in {out}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    home = ROOT / "research/reflectors" if (ROOT / ".git").exists() else Path.cwd() / "reflectors"
    ap.add_argument("--out", type=Path, default=home)
    ap.add_argument("--hosts-dir", help="a copy of a hotspot's host files instead of www.pistar.uk's")
    ap.add_argument("--no-dashboards", action="store_true", help="the lists only: visit no reflector")
    ap.add_argument("--from-json", type=Path, metavar="FILE",
                    help="write the lists again from an earlier run's reflectors.json, fetching nothing")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--cache", default=None,
                    help="where pages are kept between runs ('' for none)")
    a = ap.parse_args()
    if a.cache is None:
        a.cache = str(a.out / "cache")
    if a.from_json:
        write_lists(json.loads(a.from_json.read_text())["reflectors"], a.out / "lists")
        return 0
    recs, survey = build(a)
    stats = write(recs, survey, a.out)
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    sys.exit(main())
