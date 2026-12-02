#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""The repeater list file (docs/repeater-list-spec.md): repeaters with their positions, frequencies and modes, packed
for the radio's "nearby repeaters" and call sign search.

  rptlist.py build CSV [CSV ...] --out FILE [--near LAT,LON --km N] [--modes dstar,dmr] [--bands 144-148,420-450]
  rptlist.py show FILE                    what the file holds
  rptlist.py near FILE LAT,LON [--km N] [--modes ...] [--limit N]
  rptlist.py find FILE PREFIX             repeaters whose call sign starts with PREFIX
  rptlist.py carray FILE --name NAME      the file as a C array (the UI simulator's sample list)

CSV files are in the common form the importers write (icom.py, repeaterbook.py, brandmeister.py; COLUMNS below).
Lines starting with '#' are skipped. When two rows have the same call sign and output frequency, the first is kept and
the modes of both are joined.
"""
import argparse
import bisect
import csv
import math
import struct
import sys
import time
import unicodedata
import zlib

MAGIC = b"RLst"
VERSION = 1
HEAD = 64
REC = 24
BANDS = 180                     # one a degree of latitude; the table has BANDS + 1 entries
NAME_MAX = 24
CALL_LEN = 8
REC_MAX = 0xFFFF
NAMES_MAX = 0xFFFF
FREQ_UNIT = 125                 # Hz
SPLIT_UNIT = 1250               # Hz
SPLIT_NONE = -0x8000            # the input is not stored (cross band, or more than 40.9 MHz away)
LAT_SCALE = (1 << 23) / 90.0
LON_SCALE = (1 << 23) / 180.0
I24_MAX = (1 << 23) - 1

ALPHABET = " -./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"   # base 40, in ASCII order: the numbers sort as the text does

MODES = ("fm", "dstar", "dmr", "p25", "nxdn", "ysf", "m17", "other")
MODE_BIT = {m: 1 << i for i, m in enumerate(MODES)}
MODE_NAMES = {"fm": "FM", "dstar": "D-STAR", "dmr": "DMR", "p25": "P25", "nxdn": "NXDN", "ysf": "YSF", "m17": "M17",
              "other": "other"}

# flags (octet 21)
F_EXACT = 0x01
F_OFF_AIR = 0x02
TONE_SHIFT = 2                  # bits 2-3: 0 none, 1 CTCSS sent, 2 CTCSS sent and decoded, 3 DCS
TONE_KINDS = ("", "tone", "tsql", "dcs")
F_DCS_INV = 0x10
F_CC = 0x20                     # the low 4 bits of code hold a DMR colour code or M17 CAN (0 is one)

CTCSS = (67.0, 69.3, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5, 94.8, 97.4, 100.0, 103.5, 107.2, 110.9, 114.8,
         118.8, 123.0, 127.3, 131.8, 136.5, 141.3, 146.2, 150.0, 151.4, 156.7, 159.8, 162.2, 165.5, 167.9, 171.3, 173.8,
         177.3, 179.9, 183.5, 186.2, 189.9, 192.8, 196.6, 199.5, 203.5, 206.5, 210.7, 218.1, 225.7, 229.1, 233.6, 241.8,
         250.3, 254.1)
DCS = (23, 25, 26, 31, 32, 36, 43, 47, 51, 53, 54, 65, 71, 72, 73, 74, 114, 115, 116, 122, 125, 131, 132, 134, 143,
       145, 152, 155, 156, 162, 165, 172, 174, 205, 212, 223, 225, 226, 243, 244, 245, 246, 251, 252, 255, 261, 263,
       265, 266, 271, 274, 306, 311, 315, 325, 331, 332, 343, 346, 351, 356, 364, 365, 371, 411, 412, 413, 423, 431,
       432, 445, 446, 452, 454, 455, 462, 464, 465, 466, 503, 506, 516, 523, 526, 532, 546, 565, 606, 612, 624, 627,
       631, 632, 654, 662, 664, 703, 712, 723, 731, 732, 734, 743, 754)   # octal digits written as decimal

# The common CSV every importer writes and build reads
COLUMNS = ("call", "name", "lat", "lon", "exact", "freq_mhz", "input_mhz", "modes", "tone_mode", "tone", "dmr_cc",
           "p25_nac", "m17_can", "on_air", "source")


class ListError(Exception):
    pass


# ── fields ──
def radio_text(s, limit):
    """s in the radio's text bytes (ASCII and Latin-1 0xA0-0xFF; another character folded to its plain form), cut to
    limit. The same rule as the directory file's names (net_write.py)"""
    out = bytearray()
    for ch in unicodedata.normalize("NFC", s or ""):
        c = ord(ch)
        if 0x20 <= c < 0x7F or 0xA0 <= c <= 0xFF:
            out.append(c)
        else:
            plain = "".join(x for x in unicodedata.normalize("NFKD", ch) if 0x20 <= ord(x) < 0x7F)
            out += (plain or " ").encode("ascii")
    return b" ".join(bytes(out).split())[:limit].rstrip()


def call_pack(call):
    """A call sign (at most 8 characters of ALPHABET; others become spaces, lower case is raised) as 6 octets, big
    endian, so the packed values sort as the call signs do. D-STAR's module letter is the 8th character: "W1ABC  B"
    """
    s = (call or "").upper()[:CALL_LEN].ljust(CALL_LEN)
    v = 0
    for ch in s:
        i = ALPHABET.find(ch)
        v = v * 40 + (i if i > 0 else 0)
    return v.to_bytes(6, "big")


def call_unpack(b):
    v = int.from_bytes(b, "big")
    out = []
    for _ in range(CALL_LEN):
        v, i = divmod(v, 40)
        out.append(ALPHABET[i])
    return "".join(reversed(out)).rstrip()


def call_clean(call):
    """The call sign as the file keeps it: upper case, ALPHABET only, at most 8. A D-STAR module letter given after a
    space ("W1ABC B") is moved to the 8th place"""
    s = "".join(ch if ch in ALPHABET else " " for ch in (call or "").upper().strip())
    parts = s.split()
    if len(parts) == 2 and len(parts[1]) == 1 and len(parts[0]) < CALL_LEN:
        return parts[0].ljust(CALL_LEN - 1) + parts[1]
    return s[:CALL_LEN].rstrip()


def lat_pack(lat):
    return max(-I24_MAX, min(I24_MAX, round(lat * LAT_SCALE)))


def lon_pack(lon):
    return max(-I24_MAX, min(I24_MAX, round(lon * LON_SCALE)))


def i24(v):
    return struct.pack("<i", v)[:3]


def i24_read(b, p):
    return int.from_bytes(b[p:p + 3], "little", signed=True)


def u24_read(b, p):
    return int.from_bytes(b[p:p + 3], "little")


def band_of(lat_raw):
    """The latitude band (0 = 90 S to 89 S, 179 = 89 N to 90 N) of a packed latitude"""
    return min(BANDS - 1, max(0, math.floor(lat_raw / LAT_SCALE) + 90))


def tone_index(kind, value):
    """(tone octet, flags bits) for a tone: kind "tone" | "tsql" | "dcs", value Hz or a DCS code (digits as written,
    "023", optionally ending in N or I). (0, 0) when none or not a standard one"""
    if not kind or not value:
        return 0, 0
    if kind == "dcs":
        s = str(value).upper().lstrip("D")
        inv = s.endswith("I") or s.endswith("R")
        s = s.rstrip("NIR")
        if not s.isdigit() or int(s) not in DCS:
            return 0, 0
        return DCS.index(int(s)) + 1, (3 << TONE_SHIFT) | (F_DCS_INV if inv else 0)
    try:
        hz = float(str(value).lower().replace("hz", ""))
    except ValueError:
        return 0, 0
    for i, t in enumerate(CTCSS):
        if abs(t - hz) < 0.05:
            return i + 1, (TONE_KINDS.index(kind) << TONE_SHIFT)
    return 0, 0


# ── records ──
class Rec:
    __slots__ = ("call", "name", "lat", "lon", "exact", "freq", "split", "modes", "tone", "flags", "code")

    def key(self):
        return (self.call or self.name, self.freq)


def rec_from_row(row, report):
    """A Rec from a common CSV row (strings), or None when it can't go in the file (the reason counted in report)"""
    def bad(why):
        report[why] = report.get(why, 0) + 1
        return None

    r = Rec()
    r.call = call_clean(row.get("call", ""))
    if not r.call and not (row.get("name") or "").strip():
        return bad("no call sign or name")
    try:
        lat, lon = float(row.get("lat") or "nan"), float(row.get("lon") or "nan")
    except ValueError:
        return bad("no position")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return bad("no position")
    r.lat, r.lon = lat_pack(lat), lon_pack(lon)
    r.exact = str(row.get("exact", "")).strip().lower() in ("1", "yes", "true", "exact")
    try:
        out_hz = round(float(row["freq_mhz"]) * 1e6)
    except (KeyError, ValueError):
        return bad("no frequency")
    r.freq = round(out_hz / FREQ_UNIT)
    if not 0 < r.freq <= 0xFFFFFF:
        return bad("frequency out of range")
    if r.freq * FREQ_UNIT != out_hz:
        report["frequency rounded"] = report.get("frequency rounded", 0) + 1
    r.split = 0
    inp = row.get("input_mhz") or ""
    if inp.strip():
        try:
            d = round(float(inp) * 1e6) - out_hz
        except ValueError:
            d = 0
        s = round(d / SPLIT_UNIT)
        if not -0x7FFF <= s <= 0x7FFF:
            r.split = SPLIT_NONE
            report["input not stored (too far)"] = report.get("input not stored (too far)", 0) + 1
        else:
            r.split = s
            if s * SPLIT_UNIT != d:
                report["input rounded"] = report.get("input rounded", 0) + 1
    r.modes = 0
    for m in (row.get("modes") or "").lower().replace(",", "+").split("+"):
        m = m.strip()
        if m:
            r.modes |= MODE_BIT.get(m, MODE_BIT["other"])
    if not r.modes:
        return bad("no mode")
    r.tone, r.flags = tone_index((row.get("tone_mode") or "").strip().lower(), (row.get("tone") or "").strip())
    if row.get("tone") and not r.tone:
        report["tone not standard"] = report.get("tone not standard", 0) + 1
    if r.exact:
        r.flags |= F_EXACT
    if str(row.get("on_air", "")).strip().lower() in ("0", "no", "false", "off"):
        r.flags |= F_OFF_AIR
    code, cc_known = 0, False
    for col, lo, hi, shift in (("dmr_cc", 0, 15, 0), ("m17_can", 0, 15, 0), ("p25_nac", 0, 0xFFF, 4)):
        v = (row.get(col) or "").strip()
        if not v:
            continue
        try:
            n = int(v, 16) if col == "p25_nac" else int(v)
        except ValueError:
            continue
        if not lo <= n <= hi or (shift == 0 and cc_known):
            continue
        code |= n << shift
        cc_known = cc_known or shift == 0
    r.code = code
    if cc_known:
        r.flags |= F_CC
    r.name = radio_text(row.get("name", ""), NAME_MAX)
    return r


def read_csv(path, report):
    """[Rec] of a common CSV file"""
    out = []
    with open(path, encoding="utf-8", newline="") as f:
        lines = (ln for ln in f if not ln.startswith("#"))
        for row in csv.DictReader(lines):
            r = rec_from_row(row, report)
            if r is not None:
                out.append(r)
    return out


def merge(lists, report):
    """One list from several: the first row of a call sign and frequency kept, the modes of the others joined to it
    and their missing fields taken"""
    seen, out = {}, []
    for recs in lists:
        for r in recs:
            k = r.key()
            if k not in seen:
                seen[k] = r
                out.append(r)
                continue
            report["duplicate merged"] = report.get("duplicate merged", 0) + 1
            first = seen[k]
            first.modes |= r.modes
            if not first.name:
                first.name = r.name
            if not first.flags & F_EXACT and r.flags & F_EXACT:
                first.lat, first.lon = r.lat, r.lon
                first.flags |= F_EXACT
            if not first.tone and r.tone:
                first.tone = r.tone
                first.flags |= r.flags & ((3 << TONE_SHIFT) | F_DCS_INV)
            if not first.code and not first.flags & F_CC:
                first.code = r.code
                first.flags |= r.flags & F_CC
            if not first.split:
                first.split = r.split
    return out


# ── the file ──
def encode(recs, source="", built=None):
    """The file's bytes. Records in band order, by longitude within a band; a call sign index; names stored once"""
    if len(recs) > REC_MAX:
        raise ListError(f"{len(recs)} repeaters: at most {REC_MAX}")
    recs = sorted(recs, key=lambda r: (band_of(r.lat), r.lon, r.lat, r.call, r.freq))
    names, pool, name_off = {}, bytearray(), []
    for r in recs:
        if r.name not in names:
            names[r.name] = len(name_off)
            name_off.append(len(pool))
            pool += bytes([len(r.name)]) + r.name
    if len(name_off) > NAMES_MAX:
        raise ListError(f"{len(name_off)} names: at most {NAMES_MAX}")
    band = [0] * (BANDS + 1)
    for r in recs:
        band[band_of(r.lat) + 1] += 1
    for b in range(BANDS):
        band[b + 1] += band[b]
    body = bytearray()
    for r in recs:
        body += (i24(r.lat) + i24(r.lon) + struct.pack("<I", r.freq)[:3] + struct.pack("<h", r.split) +
                 call_pack(r.call) + bytes([r.modes, r.tone]) + struct.pack("<H", r.code) + bytes([r.flags]) +
                 struct.pack("<H", names[r.name]))
    calls = sorted(range(len(recs)), key=lambda i: (call_pack(recs[i].call), recs[i].freq))

    def align(b):
        b += bytes(-len(b) % 4)

    data = bytearray()
    off_band = HEAD
    data += struct.pack(f"<{BANDS + 1}H", *band)
    align(data)
    off_recs = HEAD + len(data)
    data += body
    align(data)
    off_calls = HEAD + len(data)
    data += struct.pack(f"<{len(calls)}H", *calls)
    align(data)
    off_names = HEAD + len(data)
    data += b"".join(struct.pack("<I", o)[:3] for o in name_off)
    align(data)
    off_pool = HEAD + len(data)
    data += pool
    align(data)
    size = HEAD + len(data)
    built = int(time.time()) if built is None else built
    src = source.encode("ascii", "replace")[:16].ljust(16, b"\0")
    head = (MAGIC + bytes([VERSION, HEAD]) + struct.pack("<H", 0) +
            struct.pack("<IIIIIIIHH", len(recs), built, off_band, off_recs, off_calls, off_names, off_pool,
                        len(name_off), 0) +
            struct.pack("<II", size, zlib.crc32(data) & 0xFFFFFFFF) + src)
    assert len(head) == HEAD, len(head)
    return bytes(head + data)


class ListFile:
    """The reader the firmware's is checked against: everything it does is a few reads at known offsets"""

    def __init__(self, data):
        if len(data) < HEAD or data[:4] != MAGIC or data[4] != VERSION or data[5] != HEAD:
            raise ListError("not a repeater list file (or another version)")
        (self.count, self.built, self.off_band, self.off_recs, self.off_calls, self.off_names, self.off_pool,
         self.name_count, _r) = struct.unpack_from("<IIIIIIIHH", data, 8)
        self.size, crc = struct.unpack_from("<II", data, 40)
        self.source = data[48:64].rstrip(b"\0").decode("ascii", "replace")
        if self.size > len(data) or zlib.crc32(data[HEAD:self.size]) & 0xFFFFFFFF != crc:
            raise ListError("the repeater list file is damaged")
        self.data = data
        self.band = struct.unpack_from(f"<{BANDS + 1}H", data, self.off_band)

    def name(self, i):
        o = self.off_pool + u24_read(self.data, self.off_names + 3 * i)
        return bytes(self.data[o + 1:o + 1 + self.data[o]])

    def rec(self, i):
        d, p = self.data, self.off_recs + REC * i
        split = struct.unpack_from("<h", d, p + 9)[0]
        flags = d[p + 21]
        tone_kind = TONE_KINDS[(flags >> TONE_SHIFT) & 3]
        tone = d[p + 18]
        tone_val = None
        if tone and tone_kind == "dcs" and tone <= len(DCS):
            tone_val = f"{DCS[tone - 1]:03d}" + ("I" if flags & F_DCS_INV else "N")
        elif tone and tone_kind and tone <= len(CTCSS):
            tone_val = CTCSS[tone - 1]
        freq = u24_read(d, p + 6) * FREQ_UNIT
        return {
            "index": i,
            "lat": i24_read(d, p) / LAT_SCALE,
            "lon": i24_read(d, p + 3) / LON_SCALE,
            "lat_raw": i24_read(d, p),
            "lon_raw": i24_read(d, p + 3),
            "freq_hz": freq,
            "input_hz": None if split == SPLIT_NONE else freq + split * SPLIT_UNIT,
            "call": call_unpack(d[p + 11:p + 17]),
            "modes": [m for m in MODES if d[p + 17] & MODE_BIT[m]],
            "tone_mode": tone_kind if tone_val is not None else "",
            "tone": tone_val,
            "cc": (struct.unpack_from("<H", d, p + 19)[0] & 0xF) if flags & F_CC else None,
            "nac": struct.unpack_from("<H", d, p + 19)[0] >> 4,
            "exact": bool(flags & F_EXACT),
            "on_air": not flags & F_OFF_AIR,
            "name": self.name(struct.unpack_from("<H", d, p + 22)[0]).decode("latin-1"),
        }

    def _lon_raw(self, i):
        return i24_read(self.data, self.off_recs + REC * i + 3)

    def near(self, lat, lon, km, modes=0):
        """[(km, bearing, rec)] within km of (lat, lon), nearest first. Reads only the bands and longitudes that can
        hold one: a band is found with the table, the longitude window with a binary search in it"""
        dlat = km / 111.2
        coslat = max(math.cos(math.radians(min(89.9, abs(lat) + dlat))), 1e-6)
        dlon = km / (111.32 * coslat)
        lo_b = max(0, math.floor(lat - dlat) + 90)
        hi_b = min(BANDS - 1, math.floor(lat + dlat) + 90)
        windows = []
        if dlon >= 180:
            windows.append((-I24_MAX, I24_MAX))
        else:
            a, b = lon - dlon, lon + dlon
            if a < -180:
                windows += [(lon_pack(a + 360), I24_MAX), (-I24_MAX, lon_pack(b))]
            elif b > 180:
                windows += [(lon_pack(a), I24_MAX), (-I24_MAX, lon_pack(b - 360))]
            else:
                windows.append((lon_pack(a), lon_pack(b)))
        out = []
        for bnd in range(lo_b, hi_b + 1):
            first, last = self.band[bnd], self.band[bnd + 1]
            keys = _Keys(self, first, last)
            for wa, wb in windows:
                i = first + bisect.bisect_left(keys, wa)
                while i < last and self._lon_raw(i) <= wb:
                    r = self.rec(i)
                    i += 1
                    if modes and not any(MODE_BIT[m] & modes for m in r["modes"]):
                        continue
                    d, brg = distance(lat, lon, r["lat"], r["lon"])
                    if d <= km:
                        out.append((d, brg, r))
        out.sort(key=lambda t: (t[0], t[2]["call"], t[2]["freq_hz"]))
        return out

    def find(self, prefix):
        """[rec] whose call sign starts with prefix, by the call sign index"""
        p = call_clean(prefix).rstrip()
        lo_key = call_pack(p)
        hi_key = call_pack(p + "Z" * (CALL_LEN - len(p))) if len(p) < CALL_LEN else lo_key
        idx = struct.unpack_from(f"<{self.count}H", self.data, self.off_calls)
        keys = [self.data[self.off_recs + REC * i + 11:self.off_recs + REC * i + 17] for i in idx]
        a = bisect.bisect_left(keys, lo_key)
        b = bisect.bisect_right(keys, hi_key)
        return [self.rec(idx[k]) for k in range(a, b)]


class _Keys:
    """The longitudes of one band, as a sequence bisect can search without reading them all"""

    def __init__(self, f, first, last):
        self.f, self.first, self.n = f, first, last - first

    def __len__(self):
        return self.n

    def __getitem__(self, k):
        return self.f._lon_raw(self.first + k)


def distance(lat1, lon1, lat2, lon2):
    """(km, initial bearing in degrees) on a sphere"""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    d = 2 * 6371.0 * math.asin(min(1.0, math.sqrt(a)))
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return d, (math.degrees(math.atan2(y, x)) + 360) % 360


# ── for the importers ──
def write_rows(rows, out, header_note=""):
    """Rows (dicts with COLUMNS keys) as the common CSV"""
    if header_note:
        for line in header_note.splitlines():
            out.write(f"# {line}\n")
    w = csv.DictWriter(out, fieldnames=COLUMNS, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in COLUMNS})


def mhz(v):
    """A frequency as the CSV writes it: MHz, up to 6 decimals, no trailing zeros"""
    return f"{float(v):.6f}".rstrip("0").rstrip(".")


def open_out(path):
    return sys.stdout if path in (None, "-") else open(path, "w", encoding="utf-8", newline="")


# ── command line ──
def parse_bands(text):
    out = []
    for part in (text or "").split(","):
        if part.strip():
            a, _, b = part.partition("-")
            out.append((float(a), float(b or a)))
    return out


def parse_modes(text):
    m = 0
    for part in (text or "").split(","):
        part = part.strip().lower().replace("-", "")
        if part:
            if part not in MODE_BIT:
                raise ListError(f"mode {part!r}: one of {', '.join(MODES)}")
            m |= MODE_BIT[part]
    return m


def parse_point(text):
    a, b = text.split(",")
    return float(a), float(b)


def fmt(r, d=None, brg=None):
    f = r["freq_hz"] / 1e6
    inp = r["input_hz"]
    split = "" if inp is None else ("" if inp == r["freq_hz"] else f"{(inp - r['freq_hz']) / 1e6:+.4f}")
    where = f"{d:6.1f} km {brg:3.0f}°  " if d is not None else ""
    tone = ""
    if r["tone"] is not None:
        tone = (f"DCS {r['tone']}" if r["tone_mode"] == "dcs" else f"{r['tone_mode'].upper()} {r['tone']:.1f}")
    return (f"{where}{r['call']:<8} {f:10.4f} {split:>8}  {'+'.join(MODE_NAMES[m] for m in r['modes']):<14} "
            f"{tone:<11} {r['name']}{'' if r['on_air'] else ' (off the air)'}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="the file from common CSV files")
    b.add_argument("csv", nargs="+")
    b.add_argument("--out", required=True)
    b.add_argument("--near", help="LAT,LON: keep only repeaters within --km of here")
    b.add_argument("--km", type=float, default=300.0)
    b.add_argument("--modes", help="keep only these modes, e.g. dstar,dmr,fm")
    b.add_argument("--bands", help="keep only output frequencies in these MHz ranges, e.g. 144-148,420-450")
    b.add_argument("--source", default="", help="a short label kept in the file (16 characters)")
    b.add_argument("--built", type=int, help="the build time (seconds), for a reproducible file")
    s = sub.add_parser("show")
    s.add_argument("file")
    n = sub.add_parser("near")
    n.add_argument("file")
    n.add_argument("point", help="LAT,LON")
    n.add_argument("--km", type=float, default=50.0)
    n.add_argument("--modes")
    n.add_argument("--limit", type=int, default=20)
    f = sub.add_parser("find")
    f.add_argument("file")
    f.add_argument("prefix")
    c = sub.add_parser("carray")
    c.add_argument("file")
    c.add_argument("--name", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "build":
            report = {}
            recs = merge([read_csv(p, report) for p in a.csv], report)
            keep_modes = parse_modes(a.modes)
            bands = parse_bands(a.bands)
            here = parse_point(a.near) if a.near else None
            kept = []
            for r in recs:
                if keep_modes:
                    r.modes &= keep_modes
                    if not r.modes:
                        continue
                if bands and not any(lo <= r.freq * FREQ_UNIT / 1e6 <= hi for lo, hi in bands):
                    continue
                if here and distance(here[0], here[1], r.lat / LAT_SCALE, r.lon / LON_SCALE)[0] > a.km:
                    continue
                kept.append(r)
            data = encode(kept, a.source, a.built)
            with open(a.out, "wb") as fo:
                fo.write(data)
            print(f"{a.out}: {len(kept)} repeaters, {len(data)} bytes ({len(recs) - len(kept)} left out by the "
                  f"filters)")
            for k, v in sorted(report.items()):
                print(f"  {v} {k}")
        else:
            with open(a.file, "rb") as fi:
                lf = ListFile(fi.read())
            if a.cmd == "carray":
                data = lf.data[:lf.size]
                print("// SPDX-License-Identifier: GPL-3.0-or-later")
                print(f"// Generated by tools/repeaters/rptlist.py carray from a repeater list of {lf.count} repeaters "
                      f"(source {lf.source!r}): do not edit")
                print("#include <stdint.h>")
                print(f"const uint8_t {a.name}[{len(data)}] = {{")
                for k in range(0, len(data), 16):
                    print("\t" + " ".join(f"0x{x:02x}," for x in data[k:k + 16]))
                print("};")
                print(f"const uint32_t {a.name}_len = {len(data)}u;")
            elif a.cmd == "show":
                print(f"{a.file}: {lf.count} repeaters, {lf.name_count} names, {lf.size} bytes, source "
                      f"{lf.source or '-'}, built {time.strftime('%Y-%m-%d %H:%M', time.gmtime(lf.built))} UTC")
                counts = {}
                for i in range(lf.count):
                    for m in lf.rec(i)["modes"]:
                        counts[m] = counts.get(m, 0) + 1
                print("  " + ", ".join(f"{MODE_NAMES[m]} {counts[m]}" for m in MODES if m in counts))
            elif a.cmd == "near":
                lat, lon = parse_point(a.point)
                for d, brg, r in lf.near(lat, lon, a.km, parse_modes(a.modes))[:a.limit]:
                    print(fmt(r, d, brg))
            else:
                for r in lf.find(a.prefix):
                    print(fmt(r))
    except (ListError, OSError) as e:
        print(f"rptlist: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
