#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""Refresh the talkgroup lists the web codeplug editor loads with one click (docs/data/dmr, packaged by
tools/package_cps.py): BrandMeister and TGIF from Pi-Star's published lists, normalized as docs/data/dmr/README.md
describes, and docs/data/dmr/lists.json updated (date, count). Run monthly by .github/workflows/talkgroups.yml.

  refresh_tglists.py                  download, check, write (prints what changed)
  refresh_tglists.py --from DIR       the same from TGList_BM.txt and TGList_TGIF.txt already in DIR (no download)
  refresh_tglists.py --self-test      the normalizing rules on built-in samples

A list much shorter than the one it replaces (under half) is refused: a broken download never replaces a good list.
"""
import argparse
import datetime
import html
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "docs", "data", "dmr")
SOURCES = {
    "brandmeister": ("https://www.pistar.uk/downloads/TGList_BM.txt", "brandmeister-talkgroups.txt"),
    "tgif": ("https://www.pistar.uk/downloads/TGList_TGIF.txt", "TGList_TGIF.txt"),
}
LABELS = {"brandmeister": "Pi-Star's TGList_BM.txt (from api.brandmeister.network)", "tgif": "Pi-Star's TGList_TGIF.txt"}


def rows(text):
    """[(number, fields, separator)] of a list: lines whose first field is ASCII digits, split on ';' when the line has
    one, else ','"""
    out = {}
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        # HTML escapes first: "&amp;" holds a ';', which would split the name
        line = html.unescape(line.strip().lstrip("\ufeff"))
        if not line or line.startswith("#"):
            continue
        sep = ";" if ";" in line else ","
        f = [x.strip() for x in line.split(sep)]
        if not (f[0].isascii() and f[0].isdigit()):
            continue
        n = int(f[0])
        if n not in out:
            out[n] = (f, sep)
    return [(n, f, sep) for n, (f, sep) in sorted(out.items())]


def brandmeister(text):
    """number;option;name;description, as Pi-Star publishes it (option 0 talkgroup, 1 reflector, 2 private call)"""
    out = []
    for n, f, _ in rows(text):
        f = f + [""] * (4 - len(f))
        out.append(f"{n};{f[1] or '0'};{html.unescape(f[2])};{html.unescape(f[3])}")
    return "\n".join(out) + "\n"


def tgif(text, fetched):
    """number,name, two comment lines on top; a name is the list's name column (the third of a ';' list, the second of
    a ',' list), its HTML escapes decoded"""
    out = ["# TGIF talkgroups: number,name. No hotspot prefix: the prefix belongs to the repeater entry (binding offset 4-5).",
           f"# Source: TGList_TGIF.txt from pistar.uk/downloads, fetched {fetched}, {{n}} talkgroups. Names over 24 characters are cut by tools/net_write.py."]
    lines = []
    for n, f, sep in rows(text):
        name = f[2] if sep == ";" and len(f) >= 3 else f[1] if len(f) > 1 else ""
        lines.append(f"{n},{html.unescape(name).replace(',', ' ')}")
    out[1] = out[1].replace("{n}", f"{len(lines):,}")
    return "\n".join(out + lines) + "\n"


def count(text):
    return len(rows(text))


def refresh(get, today):
    idx_path = os.path.join(DATA, "lists.json")
    idx = json.load(open(idx_path, encoding="utf-8"))
    changed = []
    for key, (url, name) in SOURCES.items():
        raw = get(url, os.path.basename(url))
        new = brandmeister(raw) if key == "brandmeister" else tgif(raw, today)
        path = os.path.join(DATA, name)
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        n_old, n_new = count(old), count(new)
        if n_new < max(1, n_old // 2):
            raise SystemExit(f"{key}: {n_new} talkgroups against {n_old} before: refused (a broken download?)")
        # the TGIF file's own date line changes every run: compare without the comments
        body = lambda s: "\n".join(x for x in s.split("\n") if not x.startswith("#"))  # noqa: E731
        if body(new) != body(old):
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
            idx[key] = {"file": name, "updated": today, "source": LABELS[key], "count": n_new}
            changed.append(f"{key}: {n_old} -> {n_new} talkgroups")
    if changed:
        with open(idx_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(idx, indent=1) + "\n")
    return changed


def self_test():
    bm = "# from api.brandmeister.network\n91;0;WORLD-WIDE;World &amp; more\n9;0;LOCAL;TG9\n9;0;dup;x\n4000;2;Disconnect;\n"
    assert brandmeister(bm) == "9;0;LOCAL;TG9\n91;0;WORLD-WIDE;World & more\n4000;2;Disconnect;\n", brandmeister(bm)
    tg = "102,Tac-102\n101,Tac &amp; 101\nabc,header\n"
    t = tgif(tg, "2027-01-01")
    assert t.split("\n")[2:5] == ["101,Tac & 101", "102,Tac-102", ""], t
    assert "fetched 2027-01-01, 2 talkgroups" in t
    semi = "777;0;Name, with comma;desc\n"
    assert tgif(semi, "x").split("\n")[2] == "777,Name  with comma"
    print("refresh_tglists: self-test passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="src", metavar="DIR")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    today = datetime.date.today().isoformat()
    if a.src:
        get = lambda url, name: open(os.path.join(a.src, name), encoding="utf-8", errors="replace").read()  # noqa: E731
    else:
        def get(url, name):
            req = urllib.request.Request(url, headers={"User-Agent": "DM32-nxdn-p25 talkgroup refresh"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
    changed = refresh(get, today)
    print("\n".join(changed) if changed else "no change")


if __name__ == "__main__":
    sys.exit(main())
