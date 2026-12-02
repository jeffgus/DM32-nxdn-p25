# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""The repeater list file (docs/repeater-list-spec.md) and its importers (tools/repeaters), with made-up repeaters"""
import csv
import io
import json
import os
import random
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "tools/repeaters"))
import brandmeister  # noqa: E402
import icom  # noqa: E402
import repeaterbook  # noqa: E402
import rptlist  # noqa: E402

ICOM_HEAD = ("Group No,Group Name,Name,Sub Name,Repeater Call Sign,Gateway Call Sign,Frequency,Dup,Offset,Mode,TONE,"
             "Repeater Tone,RPT1USE,Position,Latitude,Longitude,UTC Offset")
ICOM_ROWS = [
    "1,Test East,Hilltop,Vermont,N0CALL  B,N0CALL  G,145.33,DUP-,0.6,DV,,,YES,Exact,44.5,-72.6,-5:00",
    "1,Test East,Hilltop,Vermont,N0CALL  C,N0CALL  G,442.1,DUP+,5,DV,,,YES,Approximate,44.5,-72.6,-5:00",
    "2,Test FM,Valley,146.94,W0FM,,146.94,DUP-,0.6,FM,TONE,100.0Hz,YES,Exact,-33.9,151.2,+10:00",
    "2,Test FM,Nowhere,,K0NONE  B,,145.0,DUP-,0.6,DV,,,YES,None,,,+0:00",
    "3,Simplex,Calling,,,,145.67,OFF,0,DV,,,NO,Exact,40,-100,-6:00",
]


def rows_of(text):
    return list(csv.DictReader(ln for ln in io.StringIO(text) if not ln.startswith("#")))


def write_csv(rows):
    s = io.StringIO()
    rptlist.write_rows(rows, s)
    return s.getvalue()


def build(rows, **kw):
    report = {}
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write(write_csv(rows))
    try:
        recs = rptlist.merge([rptlist.read_csv(f.name, report)], report)
    finally:
        os.unlink(f.name)
    return rptlist.ListFile(rptlist.encode(recs, built=0, **kw)), report


def rand_rows(n, seed=1):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        lat = rnd.uniform(-89.5, 89.5)
        lon = rnd.uniform(-180, 180)
        if i % 10 == 0:
            lon = rnd.choice([-179.9, 179.9]) + rnd.uniform(-0.1, 0.1)   # near the date line
        f = rnd.choice([145.0, 146.0, 440.0]) + rnd.randrange(400) * 0.0025
        lon = max(-180, min(180, lon))
        out.append({"call": f"T{i:05d}", "name": f"Town {i % 37}", "lat": f"{lat:.5f}", "lon": f"{lon:.5f}", "exact": "1",
                    "freq_mhz": rptlist.mhz(f), "input_mhz": rptlist.mhz(f + 0.6), "modes": rnd.choice(["fm", "dstar", "dmr", "fm+ysf", "p25"])})
    return out


class Fields(unittest.TestCase):
    def test_call_order_is_text_order(self):
        calls = ["", "A", "AA", "K1ABC", "K1ABC  B", "K1ABD", "N0CALL", "W1AW", "W1AW-L", "W1AW/R", "ZZ9ZZZ"]
        for c in calls:
            self.assertEqual(rptlist.call_unpack(rptlist.call_pack(c)), c)
        self.assertEqual(sorted(calls, key=rptlist.call_pack), sorted(calls, key=lambda c: c.ljust(8)))

    def test_dstar_module_moves_to_eighth(self):
        self.assertEqual(rptlist.call_clean("w1abc b"), "W1ABC  B")
        self.assertEqual(rptlist.call_clean("KJ4ABC  C"), "KJ4ABC C")

    def test_tone_tables(self):
        self.assertEqual(len(rptlist.CTCSS), 51)
        self.assertEqual(len(rptlist.DCS), 104)
        self.assertEqual(rptlist.tone_index("tone", "100.0"), (13, 1 << rptlist.TONE_SHIFT))
        self.assertEqual(rptlist.tone_index("dcs", "D023I"), (1, (3 << rptlist.TONE_SHIFT) | rptlist.F_DCS_INV))
        self.assertEqual(rptlist.tone_index("tone", "101.1"), (0, 0))

    def test_position_resolution(self):
        for lat, lon in ((45.123456, -122.654321), (-89.99, 179.99), (0.00001, -0.00001)):
            self.assertLess(abs(rptlist.lat_pack(lat) / rptlist.LAT_SCALE - lat), 1.1e-5)
            self.assertLess(abs(rptlist.lon_pack(lon) / rptlist.LON_SCALE - lon), 2.2e-5)


class FileFormat(unittest.TestCase):
    def test_round_trip(self):
        rows = [{"call": "N0CALL B", "name": "Hilltop, VT", "lat": "44.5", "lon": "-72.6", "exact": "1",
                 "freq_mhz": "145.33", "input_mhz": "144.73", "modes": "dstar"},
                {"call": "W0FM", "name": "Valley", "lat": "-33.9", "lon": "151.2", "exact": "0", "freq_mhz": "146.94",
                 "input_mhz": "146.34", "modes": "fm+dmr", "tone_mode": "tsql", "tone": "100", "dmr_cc": "0",
                 "on_air": "0"},
                {"call": "K0P25", "name": "Valley", "lat": "40", "lon": "-105", "freq_mhz": "449.0",
                 "input_mhz": "1290.0", "modes": "p25", "p25_nac": "293"}]
        lf, report = build(rows, source="test")
        self.assertEqual(lf.count, 3)
        self.assertEqual(lf.name_count, 2)           # "Valley" stored once
        self.assertEqual(lf.source, "test")
        by = {lf.rec(i)["call"]: lf.rec(i) for i in range(lf.count)}
        a = by["N0CALL B"]
        self.assertEqual((a["freq_hz"], a["input_hz"], a["modes"], a["exact"]), (145330000, 144730000, ["dstar"], True))
        b = by["W0FM"]
        self.assertEqual((b["tone_mode"], b["tone"], b["cc"], b["on_air"], b["modes"]), ("tsql", 100.0, 0, False,
                                                                                       ["fm", "dmr"]))
        c = by["K0P25"]
        self.assertEqual((c["input_hz"], c["nac"], c["cc"]), (None, 0x293, None))
        self.assertEqual(report.get("input not stored (too far)"), 1)

    def test_size(self):
        lf, _ = build(rand_rows(1000))
        # 24 octets a repeater, 2 for the call sign index, the band table and the names
        self.assertLess(lf.size, 1000 * 26 + 400 + 37 * 12 + 64 + 16)

    def test_damage_found(self):
        lf, _ = build(rand_rows(10))
        data = bytearray(lf.data)
        data[200] ^= 1
        with self.assertRaises(rptlist.ListError):
            rptlist.ListFile(bytes(data))

    def test_near_matches_brute_force(self):
        rows = rand_rows(3000)
        lf, _ = build(rows)
        all_recs = [lf.rec(i) for i in range(lf.count)]
        rnd = random.Random(7)
        points = [(rnd.uniform(-85, 85), rnd.uniform(-180, 180)) for _ in range(40)] + [(10, 179.95), (-20, -179.9),
                                                                                         (88, 0), (-88, 90)]
        for lat, lon in points:
            for km in (50, 400, 1500):
                got = sorted(r["call"] for _, _, r in lf.near(lat, lon, km))
                want = sorted(r["call"] for r in all_recs if rptlist.distance(lat, lon, r["lat"], r["lon"])[0] <= km)
                self.assertEqual(got, want, (lat, lon, km))

    def test_near_mode_filter_and_order(self):
        lf, _ = build(rand_rows(2000))
        got = lf.near(40, -100, 2000, rptlist.MODE_BIT["dmr"])
        self.assertTrue(got)
        self.assertTrue(all("dmr" in r["modes"] for _, _, r in got))
        self.assertEqual([d for d, _, _ in got], sorted(d for d, _, _ in got))

    def test_find(self):
        lf, _ = build(rand_rows(500))
        self.assertEqual([r["call"] for r in lf.find("T0001")], [f"T0001{i}" for i in range(10)])
        self.assertEqual([r["call"] for r in lf.find("t00123")], ["T00123"])
        self.assertEqual(lf.find("X"), [])

    def test_merge_joins_modes(self):
        rows = [{"call": "W1X", "lat": "40", "lon": "-100", "freq_mhz": "445.5", "modes": "fm"},
                {"call": "W1X", "lat": "40.1", "lon": "-100.1", "exact": "1", "freq_mhz": "445.5", "modes": "ysf"}]
        lf, report = build(rows)
        self.assertEqual(lf.count, 1)
        r = lf.rec(0)
        self.assertEqual((r["modes"], r["exact"], round(r["lat"], 3)), (["fm", "ysf"], True, 40.1))
        self.assertEqual(report["duplicate merged"], 1)

    def test_deterministic(self):
        rows = rand_rows(200)
        self.assertEqual(build(rows)[0].data, build(list(reversed(rows)))[0].data)


class Icom(unittest.TestCase):
    def test_csv(self):
        report = {}
        rows = icom.parse("\n".join([ICOM_HEAD] + ICOM_ROWS), report=report)
        self.assertEqual([r["call"] for r in rows], ["N0CALL B", "N0CALL C", "W0FM"])
        self.assertEqual(rows[0]["input_mhz"], "144.73")
        self.assertEqual(rows[1]["input_mhz"], "447.1")
        self.assertEqual((rows[0]["exact"], rows[1]["exact"]), ("1", "0"))
        self.assertEqual((rows[2]["modes"], rows[2]["tone_mode"], rows[2]["tone"], rows[2]["name"]),
                         ("fm", "tone", "100.0", "Valley"))
        self.assertEqual(rows[0]["name"], "Hilltop, Vermont")
        self.assertEqual(report, {"no position": 1, "simplex left out": 1})

    def test_zip_and_groups(self):
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "list.zip")
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("GPS.csv", "Name,Latitude,Longitude\nx,1,2\n")
                zf.writestr("Repeater.csv", "﻿" + "\n".join([ICOM_HEAD] + ICOM_ROWS))
            out = os.path.join(d, "out.csv")
            self.assertEqual(icom.main([z, "--group", "east", "--out", out]), 0)
            with open(out, encoding="utf-8") as f:
                got = rows_of(f.read())
            self.assertEqual([r["call"] for r in got], ["N0CALL B", "N0CALL C"])

    def test_header_order_free(self):
        head = ICOM_HEAD.split(",")
        order = list(reversed(range(len(head))))
        lines = [",".join(head[i] for i in order)] + [",".join(r.split(",")[i] for i in order) for r in ICOM_ROWS]
        self.assertEqual(len(icom.parse("\n".join(lines))), 3)


class RepeaterBook(unittest.TestCase):
    API = [{"State ID": "08", "Rptr ID": "1", "Frequency": "447.1500", "Input Freq": "442.1500", "PL": "100.0",
            "TSQ": "", "Lat": "39.7", "Long": "-105.0", "Precise": 1, "Callsign": "N0RPT", "Nearest City": "Denver",
            "State": "Colorado", "Operational Status": "On-air", "FM Analog": "Yes", "DMR": "Yes",
            "DMR Color Code": "1", "D-Star": "No", "NXDN": "No", "APCO P-25": "No", "System Fusion": "Yes"},
           {"Frequency": "145.1000", "Input Freq": "144.5000", "PL": "D023N", "Lat": "39.8", "Long": "-105.1",
            "Callsign": "N0DCS", "Nearest City": "Boulder", "State": "CO", "Operational Status": "Off-air",
            "FM Analog": "Yes"}]

    def run_file(self, name, text, *args):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, name)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            out = os.path.join(d, "out.csv")
            self.assertEqual(repeaterbook.main([p, "--out", out, *args]), 0)
            with open(out, encoding="utf-8") as f:
                return rows_of(f.read())

    def test_api_json(self):
        got = self.run_file("rb.json", json.dumps({"count": 2, "results": self.API}))
        a, b = got
        self.assertEqual((a["call"], a["name"], a["modes"], a["dmr_cc"], a["tone_mode"], a["exact"], a["input_mhz"]),
                         ("N0RPT", "Denver, CO", "fm+dmr+ysf", "1", "tone", "1", "442.15"))
        self.assertEqual((b["tone_mode"], b["tone"], b["on_air"]), ("dcs", "023N", "0"))

    def test_connect_csv(self):
        text = ("id,Call,Band,RX,TX,Offset,CTCSS,DCS,Location,State,Lat,Lng,ServiceTxt,NAC,M17CAN,OpStatus\n"
                "1,N0P25,70cm,444.5,449.5,+5.000,0,0,Pueblo,CO,38.25,-104.6,P25,293,,1\n"
                "2,N0M17,70cm,446.5,441.5,-5.000,0,0,Salida,CO,38.5,-106.0,M17 FM,,4,1\n")
        a, b = self.run_file("connect.csv", text)
        self.assertEqual((a["freq_mhz"], a["input_mhz"], a["modes"], a["p25_nac"]), ("444.5", "449.5", "p25", "293"))
        self.assertEqual((b["modes"], b["m17_can"]), ("fm+m17", "4"))

    def test_columns_listing(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "rb.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(self.API, f)
            buf = io.StringIO()
            old, sys.stdout = sys.stdout, buf
            try:
                repeaterbook.main([p, "--columns"])
            finally:
                sys.stdout = old
            self.assertIn("'Long'", buf.getvalue())
            self.assertIn("-> lon", buf.getvalue())


class BrandMeister(unittest.TestCase):
    DEV = [{"id": 310123, "callsign": "N0DMR", "tx": "444.9250", "rx": "449.9250", "colorcode": 1,
            "lastKnownMaster": 3102, "lat": 39.7, "lng": -105.0, "city": "Denver, DM79lr"},
           {"id": 235454, "callsign": "GB7XX", "tx": "439.7125", "rx": "430.7125", "colorcode": 3,
            "lastKnownMaster": 3102, "lat": 57.6, "lng": -2.6, "city": "Banff"},
           {"id": 3101234, "callsign": "N0HOT", "tx": "438.8000", "rx": "438.8000", "colorcode": 1,
            "lastKnownMaster": 3102, "lat": 39.0, "lng": -104.0, "city": "Home"},
           {"id": 310124, "callsign": "N0NOPOS", "tx": "145.1", "rx": "144.5", "colorcode": 1,
            "lastKnownMaster": 3102, "lat": 0, "lng": 0, "city": ""},
           {"id": 240100, "callsign": "SK0XX", "tx": "434.6", "rx": "432.6", "colorcode": 1,
            "lastKnownMaster": 2401, "lat": 59.3, "lng": 18.0, "city": "Stockholm"}]
    MASTERS = {3102: "US", 2401: "SE"}

    def test_repeaters_only_by_country(self):
        report = {}
        us = brandmeister.rows(self.DEV, self.MASTERS, ["US"], report)
        self.assertEqual([r["call"] for r in us], ["N0DMR"])        # GB7XX is on a US master, but its ID is British
        self.assertEqual((us[0]["name"], us[0]["freq_mhz"], us[0]["input_mhz"], us[0]["dmr_cc"]),
                         ("Denver", "444.925", "449.925", 1))
        self.assertEqual(report, {"no position": 1})
        self.assertEqual([r["call"] for r in brandmeister.rows(self.DEV, self.MASTERS, ["se"])], ["SK0XX"])
        self.assertEqual(len(brandmeister.rows(self.DEV, self.MASTERS)), 3)

    def test_saved_files(self):
        with tempfile.TemporaryDirectory() as d:
            dev, mas, out = (os.path.join(d, n) for n in ("dev.json", "mas.json", "out.csv"))
            with open(dev, "w") as f:
                json.dump(self.DEV, f)
            with open(mas, "w") as f:
                json.dump([{"id": k, "country": v} for k, v in self.MASTERS.items()], f)
            self.assertEqual(brandmeister.main(["--file", dev, "--masters", mas, "--country", "US", "--out", out]), 0)
            with open(out, encoding="utf-8") as f:
                self.assertEqual([r["call"] for r in rows_of(f.read())], ["N0DMR"])


class EndToEnd(unittest.TestCase):
    def test_build_command(self):
        with tempfile.TemporaryDirectory() as d:
            a, b, out = (os.path.join(d, n) for n in ("a.csv", "b.csv", "list.bin"))
            with open(a, "w", encoding="utf-8") as f:
                rptlist.write_rows(icom.parse("\n".join([ICOM_HEAD] + ICOM_ROWS)), f)
            with open(b, "w", encoding="utf-8") as f:
                rptlist.write_rows(brandmeister.rows(BrandMeister.DEV, BrandMeister.MASTERS), f)
            self.assertEqual(rptlist.main(["build", a, b, "--out", out, "--near", "44,-72", "--km", "500",
                                           "--bands", "144-148,420-450", "--built", "0"]), 0)
            with open(out, "rb") as f:
                lf = rptlist.ListFile(f.read())
            self.assertEqual(sorted(lf.rec(i)["call"] for i in range(lf.count)), ["N0CALL B", "N0CALL C"])


if __name__ == "__main__":
    unittest.main()
