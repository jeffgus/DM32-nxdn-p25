#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""RepeaterBook data you exported yourself to the common CSV that rptlist.py builds the radio's file from.

  repeaterbook.py FILE [...] [--out OUT.csv] [--columns]

RepeaterBook lets a registered user export its data for their own, non-commercial use, and does not allow the data to
be passed on (docs/repeater-sources.md 3). So this tool never downloads anything: it reads files you saved, and what
it writes is for your radio only. Don't commit it, share it or publish it.

FILE is any of:
  - a JSON export (a list of repeaters, or an object holding one under "results"), as RepeaterBook's export API gives
    it to an approved client;
  - a CSV export from the website;
  - a CSV of RepeaterBook Connect's columns (Call, RX, TX, Lat, Lng, CTCSS, DCS, NAC, M17CAN, ServiceTxt, ...).
The columns are found by name (letters and digits only, case ignored; ALIASES below). --columns lists the columns a
file has and which of them were used, to check an export of a kind not seen before.
"""
import argparse
import csv
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rptlist  # noqa: E402


def norm(h):
    return "".join(ch for ch in str(h or "").lower() if ch.isalnum())


# our field: the column names it may have (normalized). The export API's labels (Frequency, Input Freq, PL, TSQ, Lat,
# Long, Precise, Callsign, Nearest City, Landmark, State, Country, Operational Status, FM Analog, DMR, DMR Color Code,
# D-Star, NXDN, APCO P-25, P-25 NAC, M17, M17 CAN, System Fusion) and RepeaterBook Connect's columns. The export API's
# key names are not published; these are the labels its page lists, and are checked against a real export with
# --columns before they are trusted (docs/repeater-sources.md 3.3)
ALIASES = {
    "call": ("callsign", "call", "repeatercallsign"),
    "freq": ("frequency", "outputfrequency", "output", "downlink", "rx", "freq"),
    "input": ("inputfreq", "inputfrequency", "input", "uplink", "tx"),
    "offset": ("offset",),
    "pl": ("pl", "plctcssuplink", "ctcss", "uplinktone", "tone", "ctcssuplink"),
    "tsq": ("tsq", "plctcsstsqdownlink", "downlinktone", "ctcssdownlink"),
    "dcs": ("dcs", "dtcs"),
    "lat": ("lat", "latitude"),
    "lon": ("long", "lng", "lon", "longitude"),
    "precise": ("precise", "exact"),
    "city": ("nearestcity", "locationnearestcity", "city", "location"),
    "landmark": ("landmark",),
    "state": ("state", "province", "stateprovince"),
    "country": ("country",),
    "status": ("operationalstatus", "opstatus", "status"),
    "analog": ("fmanalog", "analogcapable", "analog", "fm"),
    "dmr": ("dmr", "dmrcapable"),
    "dstar": ("dstar", "dstarcapable"),
    "nxdn": ("nxdn", "nxdncapable"),
    "p25": ("apcop25", "p25", "p25capable"),
    "ysf": ("systemfusion", "yaesusystemfusioncapable", "ysf", "fusion"),
    "m17": ("m17",),
    "cc": ("dmrcolorcode", "colorcode", "dmrcc"),
    "nac": ("p25nac", "nac"),
    "can": ("m17can",),
    "services": ("servicetxt", "services", "mode", "operatingmode"),
}

STATES = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
          "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
          "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
          "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
          "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
          "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
          "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
          "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
          "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
          "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY", "Puerto Rico": "PR", "Guam": "GU",
          "U.S. Virgin Islands": "VI"}


def records(path):
    """[dict] of one file, JSON or CSV"""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        text = f.read()
    s = text.lstrip()
    if s.startswith("[") or s.startswith("{"):
        d = json.loads(s)
        if isinstance(d, dict):
            for key in ("results", "repeaters", "data"):
                if isinstance(d.get(key), list):
                    return d[key]
            raise ValueError(f"{path}: a JSON object without a list of repeaters")
        return d
    lines = [ln for ln in io.StringIO(text) if not ln.startswith("#")]
    return list(csv.DictReader(lines))


def columns(keys):
    """{our field: the file's key}"""
    have = {}
    for k in keys:
        have.setdefault(norm(k), k)
    out = {}
    for field, names in ALIASES.items():
        for n in names:
            if n in have and have[n] not in out.values():
                out[field] = have[n]
                break
    return out


def yes(v):
    return str(v).strip().lower() in ("yes", "y", "1", "true", "x", "on")


def row(rec, col, report):
    def get(field):
        k = col.get(field)
        v = rec.get(k) if k is not None else None
        return "" if v is None else str(v).strip()

    def count(why):
        report[why] = report.get(why, 0) + 1

    try:
        out_f = float(get("freq"))
    except ValueError:
        count("no frequency")
        return None
    inp = get("input")
    if not inp and get("offset"):
        try:
            off = get("offset").lower().replace("mhz", "")
            inp = rptlist.mhz(out_f + (0 if off in ("simplex", "") else float(off)))
        except ValueError:
            inp = ""
    try:
        inp = rptlist.mhz(float(inp)) if inp else ""
    except ValueError:
        inp = ""
    # RepeaterBook Connect's RX is the radio's receive frequency, the repeater's output; its TX the input
    modes = []
    services = get("services").lower().replace("-", "").replace(" ", "")
    for field, mode, words in (("analog", "fm", ("fm", "analog")), ("dstar", "dstar", ("dstar",)),
                               ("dmr", "dmr", ("dmr",)), ("p25", "p25", ("p25", "apco")),
                               ("nxdn", "nxdn", ("nxdn",)), ("ysf", "ysf", ("fusion", "ysf", "c4fm")),
                               ("m17", "m17", ("m17",))):
        if yes(get(field)) or any(w in services for w in words):
            modes.append(mode)
    tone_mode, tone = "", ""
    dcs = get("dcs")
    pl, tsq = get("pl"), get("tsq")
    if pl.upper().startswith("D") and pl[1:4].isdigit():
        tone_mode, tone = "dcs", pl[1:]
    elif dcs and dcs not in ("0", ""):
        tone_mode, tone = "dcs", dcs
    elif pl and pl not in ("0", "0.0", "CSQ"):
        tone_mode, tone = ("tsql" if tsq and tsq == pl else "tone"), pl
    if not modes:
        modes.append("fm")          # an analog repeater listed without its mode
        count("mode taken as FM")
    city, state = get("city"), get("state")
    state = STATES.get(state, state)
    name = city if not state or len(state) > 3 else f"{city}, {state}"
    status = get("status").lower()
    on_air = "0" if status in ("off-air", "offair", "off air", "0") else "1"
    return {
        "call": get("call"),
        "name": name or get("landmark"),
        "lat": get("lat"),
        "lon": get("lon"),
        "exact": "1" if yes(get("precise")) else "0",
        "freq_mhz": rptlist.mhz(out_f),
        "input_mhz": inp,
        "modes": "+".join(modes),
        "tone_mode": tone_mode if "fm" in modes else "",
        "tone": tone if "fm" in modes else "",
        "dmr_cc": get("cc") if "dmr" in modes else "",
        "p25_nac": get("nac") if "p25" in modes else "",
        "m17_can": get("can") if "m17" in modes else "",
        "on_air": on_air,
        "source": "repeaterbook",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", help="the common CSV (default: standard output)")
    ap.add_argument("--columns", action="store_true", help="only list each file's columns and how they were read")
    a = ap.parse_args(argv)
    rows, report = [], {}
    for path in a.files:
        try:
            recs = records(path)
        except (OSError, ValueError) as e:
            print(f"repeaterbook: {e}", file=sys.stderr)
            return 1
        keys = list(recs[0].keys()) if recs else []
        col = columns(keys)
        if a.columns:
            used = {v: k for k, v in col.items()}
            print(f"{path}: {len(recs)} rows")
            for k in keys:
                print(f"  {k!r:<34} {'-> ' + used[k] if k in used else '(not used)'}")
            continue
        if not all(k in col for k in ("freq", "lat", "lon")):
            print(f"repeaterbook: {path}: no frequency, latitude or longitude column (try --columns)", file=sys.stderr)
            return 1
        got = [r for r in (row(rec, col, report) for rec in recs) if r is not None]
        rows += got
        print(f"{path}: {len(got)} repeaters", file=sys.stderr)
    if a.columns:
        return 0
    for k, v in sorted(report.items()):
        print(f"  {v} {k}", file=sys.stderr)
    out = rptlist.open_out(a.out)
    rptlist.write_rows(rows, out, "Data courtesy of RepeaterBook.com, for the exporting user's own radio only.\n"
                                  "Not to be redistributed (docs/repeater-sources.md).")
    if out is not sys.stdout:
        out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
