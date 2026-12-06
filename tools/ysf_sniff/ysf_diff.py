#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""Compare two transmissions in ysf_sniff dumps and list every difference.

usage: ysf_diff.py DUMP_A[:N] DUMP_B[:M]

DUMP is what ysf_sniff printed (the full dump, not --summary: the frames are compared too); N and M pick the
transmission (from 1; default 1). Listed: the summary's fields (values as sets, counts left out, then the counts
and signal numbers side by side), the FICH fields of each frame kind, what each frame kind and FN carries, and the
timing of the frames.
"""
import re
import sys

FRAME = re.compile(r"^\[\s*([\d.]+) s\] tx (\d+) frame (\d+) (\S+)(.*)$")
SUMMARY = re.compile(r"^== transmission (\d+) ==$")
KV = re.compile(r"^  ([a-z_]+): (.*)$")
# Lines in a frame's content that say how well it was received, not what it carries
NOISE = re.compile(r"bits corrected|triplets out of|voice: |^sig |^\(DCH bits")
# Summary keys that are numbers about the signal or the reception, shown side by side
SIGNAL = {"offset_hz", "levels_hz", "deviation_hz", "deviation_fit_hz", "pulse_taps", "sync_fit", "slicer_error",
          "bit_errors", "voice_fec", "frame_period", "frame_gaps", "frame_gap", "firmware_rx", "time", "duration",
          "frames", "communication", "dch_crc_failed", "fich_failed"}


def load(spec):
    path, _, n = spec.rpartition(":") if re.search(r":\d+$", spec) else (spec, "", "1")
    want = int(n)
    frames, summary, cur = [], {}, None
    in_summary = False
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.rstrip("\n")
            m = FRAME.match(line)
            if m:
                in_summary = False
                if int(m.group(2)) == want:
                    toks = dict(t.split("=", 1) for t in m.group(5).split() if "=" in t)
                    cur = {"t": float(m.group(1)), "kind": m.group(4), "fich": toks, "content": []}
                    frames.append(cur)
                else:
                    cur = None
                continue
            m = SUMMARY.match(line)
            if m:
                in_summary = int(m.group(1)) == want
                cur = None
                continue
            if in_summary:
                m = KV.match(line)
                if m:
                    key = m.group(1)
                    summary[key] = summary[key] + "; " + m.group(2) if key in summary else m.group(2)
                elif not line.strip():
                    in_summary = False
                continue
            if cur is not None and line.startswith("      "):
                text = line.strip()
                if not NOISE.search(text):
                    cur["content"].append(text)
    if not frames and not summary:
        sys.exit(f"ysf_diff: no transmission {want} in {path}")
    return frames, summary


def values(v):
    """A summary value without its counts: the set of distinct values"""
    return sorted(set(re.sub(r" x\d+$", "", p.strip()) for p in re.split(r'(?<=x\d),|(?<=\d),(?= ")', v)))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = load(sys.argv[1]), load(sys.argv[2])
    names = sys.argv[1], sys.argv[2]
    print(f"A = {names[0]}\nB = {names[1]}\n")

    # Fields
    sa, sb = a[1], b[1]
    diffs = 0
    print("-- fields (distinct values, counts left out) --")
    for key in sorted(set(sa) | set(sb)):
        if key in SIGNAL:
            continue
        va, vb = values(sa.get(key, "(absent)")), values(sb.get(key, "(absent)"))
        if va != vb:
            diffs += 1
            print(f"  {key}:\n    A: {', '.join(va)}\n    B: {', '.join(vb)}")
    if not diffs:
        print("no differences in the fields")

    # Signal and counts, side by side where they differ
    print("\n-- counts, timing and signal (side by side where they differ) --")
    for key in sorted((set(sa) | set(sb)) & SIGNAL):
        va, vb = sa.get(key, "(absent)"), sb.get(key, "(absent)")
        if va != vb:
            print(f"  {key}:\n    A: {va}\n    B: {vb}")

    # FICH fields per frame kind
    print("\n-- FICH fields per frame kind (distinct values) --")
    fd = 0
    for kind in ("HC", "CC", "TC", "TEST", "??"):
        fa = [f for f in a[0] if f["kind"] == kind]
        fb = [f for f in b[0] if f["kind"] == kind]
        if not fa and not fb:
            continue
        if len(fa) != len(fb):
            print(f"  {kind} frames: A {len(fa)}, B {len(fb)}")
            fd += 1
        keys = sorted(set(k for f in fa + fb for k in f["fich"]) - {"fi", "fn", "fich"})
        for k in keys:
            xa = sorted(set(f["fich"].get(k, "-") for f in fa))
            xb = sorted(set(f["fich"].get(k, "-") for f in fb))
            if xa != xb:
                fd += 1
                print(f"  {kind} {k}: A {' '.join(xa) or '-'}, B {' '.join(xb) or '-'}")
    if not fd:
        print("no differences")

    # What each frame kind and FN carries
    print("\n-- content per frame kind and FN (lines found in one only) --")
    cd = 0

    def by_slot(frames):
        slots = {}
        for f in frames:
            key = (f["kind"], f["fich"].get("fn", "-"))
            slots.setdefault(key, set()).update(f["content"])
        return slots

    ca, cb = by_slot(a[0]), by_slot(b[0])
    for key in sorted(set(ca) | set(cb)):
        la, lb = ca.get(key, set()), cb.get(key, set())
        only_a, only_b = sorted(la - lb), sorted(lb - la)
        if not (only_a or only_b):
            continue
        cd += 1
        print(f"  {key[0]} FN {key[1]}:")
        if key not in ca:
            print("    (A has no such frame)")
        if key not in cb:
            print("    (B has no such frame)")
        for line in only_a:
            print(f"    A: {line}")
        for line in only_b:
            print(f"    B: {line}")
    if not cd:
        print("no differences")

    # Timing of the frames
    print("\n-- frame timing --")
    for name, (frames, _) in zip("AB", (a, b)):
        if not frames:
            print(f"  {name}: no frames")
            continue
        t = [f["t"] for f in frames]
        gaps = [y - x for x, y in zip(t, t[1:])]
        seq = " ".join(f["kind"] + ("" if f["kind"] != "CC" else f["fich"].get("fn", "?")) for f in frames[:10])
        print(f"  {name}: {len(frames)} frames, first {frames[0]['kind']} at {t[0]:.4f} s, last {frames[-1]['kind']}"
              f" at {t[-1]:.4f} s; gaps min {min(gaps) * 1e3 if gaps else 0:.3f} ms, max"
              f" {max(gaps) * 1e3 if gaps else 0:.3f} ms; first frames: {seq}")


if __name__ == "__main__":
    main()
