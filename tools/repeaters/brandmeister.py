#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""BrandMeister's DMR repeaters to the common CSV that rptlist.py builds the radio's file from.

  brandmeister.py [--country US ...] [--out OUT.csv]                 fetch the lists from BrandMeister's API
  brandmeister.py --file devices.json [--masters masters.json] ...   use lists saved before
  brandmeister.py --save DIR ...                                     also keep what was fetched, for --file later

BrandMeister's public API (https://api.brandmeister.network/docs) lists every device seen on the network in the last
day, repeaters and hotspots, with no key needed (GET /v2/device, about 10 MB), and its master servers with their
countries (GET /v2/master). A repeater is a device with a 6-digit ID whose transmit and receive frequencies differ;
hotspots (7- and 9-digit IDs, simplex) are left out. Its country is its master's (--country takes ISO 3166 codes such
as US, CA, GB) by its ID's country code (MCC) for the countries in MCC below, and by its master's country for
others. A device's "tx" is its output.
Nothing but the two GET requests is sent: no key, no call sign, no position.
"""
import argparse
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rptlist  # noqa: E402

API = "https://api.brandmeister.network/v2"
AGENT = "dm32-rptlist/1"
LOCATOR = re.compile(r"(,\s*|\s+)[A-R]{2}\d{2}([A-X]{2})?\s*$", re.I)
# The first three digits of a repeater's ID are its country's MCC (these are the countries asked for most)
MCC = {"US": range(310, 317), "CA": (302,), "GB": (234, 235), "DE": (262,), "AU": (505,), "JP": (440, 441),
       "MX": (334,), "BR": (724,), "NL": (204,), "FR": (208,), "IT": (222,), "ES": (214,)}


def read(path):
    with open(path, "rb") as f:
        return f.read()


def fetch(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def in_country(dev, want, masters):
    """Is the device in one of the countries want? For a country MCC knows, by the first three digits of the device's
    ID (its country's MCC): a repeater may be linked to a master in another country. For another, by its master's"""
    mcc = int(dev["id"]) // 1000
    for c in want:
        if c in MCC:
            if mcc in MCC[c]:
                return True
        elif (masters.get(dev.get("lastKnownMaster")) or "").upper() == c:
            return True
    return False


def is_repeater(dev):
    try:
        return 100000 <= int(dev["id"]) <= 999999 and float(dev.get("tx") or 0) != float(dev.get("rx") or 0)
    except (TypeError, ValueError):
        return False


def rows(devices, masters, countries=(), report=None):
    report = report if report is not None else {}
    want = {c.upper() for c in countries}
    out = []
    for dev in devices:
        if not is_repeater(dev):
            continue
        if want and not in_country(dev, want, masters):
            continue
        lat, lng = dev.get("lat"), dev.get("lng")
        if lat in (None, "", 0) or lng in (None, "", 0):
            report["no position"] = report.get("no position", 0) + 1
            continue
        city = LOCATOR.sub("", (dev.get("city") or "").strip()).strip(" ,")
        out.append({
            "call": dev.get("callsign") or "",
            "name": city,
            "lat": lat,
            "lon": lng,
            "exact": "1",       # the position the repeater's owner gave; BrandMeister doesn't say how good it is
            "freq_mhz": rptlist.mhz(dev["tx"]),
            "input_mhz": rptlist.mhz(dev["rx"]),
            "modes": "dmr",
            "dmr_cc": dev.get("colorcode", ""),
            "on_air": "1",
            "source": f"brandmeister:{dev['id']}",
        })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--country", action="append", default=[], help="keep repeaters of this country (repeatable)")
    ap.add_argument("--file", help="a saved /v2/device list, in place of fetching it")
    ap.add_argument("--masters", help="a saved /v2/master list, in place of fetching it")
    ap.add_argument("--save", help="a directory to keep the fetched lists in")
    ap.add_argument("--out", help="the common CSV (default: standard output)")
    a = ap.parse_args(argv)
    try:
        dev_raw = read(a.file) if a.file else fetch("/device")
        if a.masters:
            m_raw = read(a.masters)
        elif a.file and not a.country:
            m_raw = b"[]"
        else:
            m_raw = fetch("/master")
        devices, masters = json.loads(dev_raw), json.loads(m_raw)
    except (OSError, ValueError) as e:
        print(f"brandmeister: {e}", file=sys.stderr)
        return 1
    if a.save:
        os.makedirs(a.save, exist_ok=True)
        for name, raw in (("devices.json", dev_raw), ("masters.json", m_raw)):
            with open(os.path.join(a.save, name), "wb") as f:
                f.write(raw)
    master_country = {m.get("id"): m.get("country", "") for m in masters if isinstance(m, dict)}
    report = {}
    got = rows(devices, master_country, a.country, report)
    print(f"brandmeister: {len(devices)} devices, {len(got)} repeaters kept", file=sys.stderr)
    for k, v in sorted(report.items()):
        print(f"  {v} {k}", file=sys.stderr)
    out = rptlist.open_out(a.out)
    rptlist.write_rows(got, out, "From BrandMeister's API (api.brandmeister.network/v2/device)")
    if out is not sys.stdout:
        out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
