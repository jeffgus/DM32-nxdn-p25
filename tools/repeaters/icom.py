#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""Icom's repeater list (the CSV in the "Repeater List, GPS data" download for an ID-52, ID-50, ID-5100, IC-705,
IC-9700 and others; docs/repeater-sources.md 2) to the common CSV that rptlist.py builds the radio's file from.

  icom.py FILE.zip|FILE.csv [...] [--out OUT.csv] [--group TEXT ...] [--simplex] [--list-groups]

A zip is searched for its repeater list CSV (the one with the columns below). The columns are found by name, so their
order does not matter:

  Group No, Group Name, Name, Sub Name, Repeater Call Sign, Gateway Call Sign, Frequency, Dup, Offset, Mode, TONE,
  Repeater Tone, RPT1USE, Position, Latitude, Longitude, UTC Offset

Rows with Position "None" (or no latitude and longitude) are left out: the radio's list finds repeaters by where they
are. Simplex rows (no Dup, no repeater call sign) are left out unless --simplex.
"""
import argparse
import csv
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rptlist  # noqa: E402

NEEDED = ("frequency", "latitude", "longitude")


def norm(h):
    return "".join(ch for ch in (h or "").lower() if ch.isalnum())


ALIASES = {
    "group_no": ("groupno", "group"),
    "group": ("groupname",),
    "name": ("name",),
    "sub": ("subname",),
    "call": ("repeatercallsign", "callsign", "rpt1", "repeatercall"),
    "gw": ("gatewaycallsign", "gwcallsign"),
    "freq": ("frequency", "freq"),
    "dup": ("dup", "duplex"),
    "offset": ("offset", "offsetfreq"),
    "mode": ("mode",),
    "tone_mode": ("tone",),
    "tone": ("repeatertone", "rtone"),
    "position": ("position",),
    "lat": ("latitude", "lat"),
    "lon": ("longitude", "lon", "long"),
}


def columns(header):
    """{our name: column number} of a header row; None when it isn't a repeater list"""
    have = {norm(h): i for i, h in enumerate(header)}
    out = {}
    for key, names in ALIASES.items():
        for n in names:
            if n in have:
                out[key] = have[n]
                break
    if not all(k in out for k in ("freq", "lat", "lon")):
        return None
    return out


def decode(raw):
    """Icom's files are usually UTF-8 (with or without a BOM); older ones are Windows-1252 or Shift JIS"""
    for enc in ("utf-8-sig", "cp1252", "shift_jis"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def tables(path):
    """[(name, text)] of the CSV files in path (a zip, or one CSV)"""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return [(n, decode(z.read(n))) for n in z.namelist() if n.lower().endswith(".csv")]
    with open(path, "rb") as f:
        return [(os.path.basename(path), decode(f.read()))]


def parse(text, groups=(), simplex=False, report=None):
    """Common rows of one CSV's text; None when the text is not a repeater list"""
    report = report if report is not None else {}
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return None
    col = columns(rows[0])
    if col is None:
        return None

    def get(row, key):
        i = col.get(key)
        return row[i].strip() if i is not None and i < len(row) else ""

    def count(why):
        report[why] = report.get(why, 0) + 1

    out = []
    for row in rows[1:]:
        if not any(c.strip() for c in row):
            continue
        group = get(row, "group")
        if groups and not any(g.lower() in group.lower() for g in groups):
            continue
        try:
            f = float(get(row, "freq"))
        except ValueError:
            count("no frequency")
            continue
        call = get(row, "call")
        dup = get(row, "dup").upper()
        try:
            off = float(get(row, "offset") or 0)
        except ValueError:
            off = 0.0
        if dup in ("DUP-", "-"):
            inp = f - off
        elif dup in ("DUP+", "+"):
            inp = f + off
        else:
            inp = f
            if not simplex and not call:
                count("simplex left out")
                continue
        pos = get(row, "position").lower()
        lat, lon = get(row, "lat"), get(row, "lon")
        if pos == "none" or not lat or not lon:
            count("no position")
            continue
        mode = get(row, "mode").upper()
        if mode in ("DV", "D-STAR", "DSTAR") or (not mode and call):
            modes = "dstar"
        elif mode in ("FM", "FM-N", "NFM"):
            modes = "fm"
        else:
            modes = "other"
        tone_mode = get(row, "tone_mode").upper()
        tm = {"TONE": "tone", "TSQL": "tsql", "DTCS": "dcs"}.get(tone_mode, "")
        name = get(row, "name")
        sub = get(row, "sub")
        # Sub Name is sometimes the frequency again; otherwise it says where (a state, a country)
        try:
            float(sub)
            sub = ""
        except ValueError:
            pass
        if sub and sub.lower() not in name.lower():
            name = f"{name}, {sub}" if name else sub
        out.append({
            "call": rptlist.call_clean(call),
            "name": name,
            "lat": lat,
            "lon": lon,
            "exact": "1" if pos == "exact" else "0",
            "freq_mhz": rptlist.mhz(f),
            "input_mhz": rptlist.mhz(inp),
            "modes": modes,
            "tone_mode": tm if modes == "fm" else "",
            "tone": get(row, "tone").lower().replace("hz", "") if tm and modes == "fm" else "",
            "source": "icom:" + get(row, "group_no"),
        })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="Icom's zip, or the repeater list CSV from it")
    ap.add_argument("--out", help="the common CSV (default: standard output)")
    ap.add_argument("--group", action="append", default=[], help="keep groups whose name holds this (repeatable)")
    ap.add_argument("--simplex", action="store_true", help="keep simplex rows too")
    ap.add_argument("--list-groups", action="store_true", help="only list the groups and how many rows each has")
    a = ap.parse_args(argv)
    rows, report, found = [], {}, 0
    for path in a.files:
        for name, text in tables(path):
            got = parse(text, a.group, a.simplex, report)
            if got is None:
                continue
            found += 1
            if a.list_groups:
                groups = {}
                for r in csv.DictReader(io.StringIO(text)):
                    g = (r.get("Group No", ""), r.get("Group Name", ""))
                    groups[g] = groups.get(g, 0) + 1
                for (no, gname), n in sorted(groups.items(), key=lambda t: (int(t[0][0] or 0), t[0][1])):
                    print(f"{no:>3}  {gname:<20} {n}")
                continue
            rows += got
            print(f"{name}: {len(got)} repeaters", file=sys.stderr)
    if not found:
        print("icom: no repeater list CSV found (it needs Frequency, Latitude and Longitude columns)", file=sys.stderr)
        return 1
    if a.list_groups:
        return 0
    for k, v in sorted(report.items()):
        print(f"  {v} {k}", file=sys.stderr)
    out = rptlist.open_out(a.out)
    rptlist.write_rows(rows, out, "From Icom's repeater list. For your own radio: see docs/repeater-sources.md")
    if out is not sys.stdout:
        out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
