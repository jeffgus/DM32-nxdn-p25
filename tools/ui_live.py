#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""The radio's UI in a window, to try by hand: the UI simulator of the firmware tree (build/current/tests/host,
uiSimAll --live) with this repository's talkgroup and reflector lists in place of its made-up ones.

  python3 tools/ui_live.py                 the DM-32UV's screen
  python3 tools/ui_live.py --bm FILE       another BrandMeister list (number;option;name)
  python3 tools/ui_live.py --self-test     no window: the lists, the simulator and a few keys, then a picture

Nothing here is the radio: the simulator's radio is a stand-in that answers as the tests need (a gateway that
always links, a node with a fixed room list). The screens, the keys and the lists' search are the firmware's own.

Keys: arrows, Enter (OK), Esc or Backspace (Back), 0-9, q Quick menu, m menu key, l Link key, t Talk to,
space PTT for a second, Page Up / Page Down the channel knob. Shift with a key, or a right click on a button,
is a long press.
"""
import argparse
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TREE = os.path.join(REPO, "build", "current")
HOST = os.path.join(TREE, "tests", "host")
DATA = os.path.join(REPO, "docs", "data")
GEOM = "240x320i10x5"   # the DM-32UV's screen behind its bezel

# What a setup button sends after "reset": the channel on view put in a mode and on a network
SETUPS = [
    ("DMR: BrandMeister", "net:bm"),
    ("DMR: hotspot, dialed", "net:sx"),
    ("DMR: FreeDMR dial", "net:fd"),
    ("DMR: no network", ""),
    ("P25 reflectors", "dlmode:p25 net:air"),
    ("NXDN reflectors", "dlmode:nxdn net:air"),
    ("D-STAR + directory", "dlmode:dstar net:ds dsgw:on"),
    ("D-STAR, no directory", "dlmode:dstar"),
    ("Fusion (Wires-X)", "dlmode:ysf wxnode:on"),
    ("M17", "dlmode:m17 m17cmd:on"),
]
EVENTS = [
    ("DMR call in", "call:3120123,3100,g"),
    ("D-STAR gateway silent", "dsgw:off"),
    ("Wires-X node silent", "wxnode:off"),
    ("Commands refused", "net:refuse"),
    ("Commands accepted", "net:ok"),
]
PAD = [["quick", "up", "ctx"], ["left", "ok", "right"], ["back", "down", "linkkey"],
       ["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["tt", "0", "ptt"], ["enc-", "mon", "enc+"]]
LABEL = {"quick": "Quick", "ctx": "Menu", "ok": "OK", "back": "Back", "linkkey": "Link", "tt": "Talk to",
         "ptt": "PTT", "enc-": "Knob -", "enc+": "Knob +", "mon": "Monitor", "up": "▲", "down": "▼",
         "left": "◀", "right": "▶"}
KEYSYM = {"Up": "up", "Down": "down", "Left": "left", "Right": "right", "Return": "ok", "KP_Enter": "ok",
          "Escape": "back", "BackSpace": "back", "q": "quick", "m": "ctx", "l": "linkkey", "t": "tt",
          "space": "ptt", "Prior": "enc-", "Next": "enc+"}
NO_LONG = ("ptt", "enc-", "enc+")


def make_lists(out_dir, bm=None):
    """The list files the simulator reads (number, a tab, the name as the loader would store it), and what was
    found: {kind: (path, rows)}"""
    sys.path.insert(0, os.path.join(TREE, "tools"))
    import net_write

    def rows(path, **kw):
        return net_write.read_list(path, **kw) if os.path.exists(path) else []

    lists = {
        "bm": rows(bm or os.path.join(DATA, "dmr", "brandmeister-talkgroups.txt"), name_col=2),
        "p25": rows(os.path.join(DATA, "p25-nxdn", "p25-reflectors.txt")),
        "nxdn": rows(os.path.join(DATA, "p25-nxdn", "nxdn-reflectors.txt")),
    }
    modules = {}
    for name in ("ref", "dcs", "xrf"):
        for row in rows(os.path.join(DATA, "dstar", name + "-modules.tsv"), modules=True):
            modules.setdefault(row[0], row)
    lists["dstar"] = [modules[k] for k in sorted(modules)]
    found = {}
    for kind, entries in lists.items():
        if not entries:
            continue
        path = os.path.join(out_dir, kind + ".txt")
        with open(path, "wb") as f:
            for num, name, _line in entries[:65535]:
                f.write(b"%d\t%s\n" % (num, name))
        found[kind] = (path, min(len(entries), 65535))
    return found


class Sim:
    """uiSimAll --live: a line of script in, the picture file rewritten, a line of answer out"""

    def __init__(self, lists, png, scale):
        exe = os.path.join(HOST, "uiSimAll")
        if not os.path.isdir(HOST):
            sys.exit("no firmware tree: run python3 tools/build_current.py first")
        made = subprocess.run(["make", "-C", HOST, "uiSimAll"], capture_output=True, text=True)
        if made.returncode != 0:
            sys.exit("can't build the simulator:\n" + made.stdout[-2000:] + made.stderr[-2000:])
        cmd = [exe, "--geom", GEOM, "--scale", str(scale), "--out", png, "--live"]
        for kind, (path, _n) in sorted(lists.items()):
            cmd += ["--list", "%s=%s" % (kind, path)]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.png = png
        self._ready()

    def _ready(self):
        if self.p.stdout.readline().strip() != "ready":
            sys.exit("the simulator stopped")

    def send(self, line):
        """"" when the script ran, or why it did not"""
        if not line:
            return ""
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        answer = self.p.stdout.readline().strip()
        self._ready()
        return "" if answer == "ok" else answer

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=5)


def window(sim, lists):
    import tkinter as tk

    root = tk.Tk()
    root.title("DM-32UV UI simulator")
    status = tk.StringVar(value="  ".join("%s %d" % (k, n) for k, (_p, n) in sorted(lists.items())) or "no lists")
    left = tk.Frame(root)
    left.pack(side="left", padx=8, pady=8)
    screen = tk.Label(left, bd=0)
    screen.pack()
    tk.Label(left, textvariable=status, anchor="w", wraplength=480, justify="left").pack(fill="x")
    right = tk.Frame(root)
    right.pack(side="left", padx=8, pady=8, anchor="n")
    image = [None]

    def show():
        image[0] = tk.PhotoImage(file=sim.png)
        screen.configure(image=image[0])

    def run(line, note=None):
        err = sim.send(line)
        if err:
            status.set(err)
        elif note is not None:
            status.set(note)
        show()

    def key(name, long=False):
        run("long:" + name if long and name not in NO_LONG else name, "")

    pad = tk.LabelFrame(right, text="Keys (right click: long press)")
    pad.pack(fill="x")
    for r, names in enumerate(PAD):
        for c, name in enumerate(names):
            b = tk.Button(pad, text=LABEL.get(name, name), width=7, command=lambda n=name: key(n))
            b.bind("<Button-3>", lambda _e, n=name: key(n, True))
            b.grid(row=r, column=c, padx=1, pady=1)
    setup = tk.LabelFrame(right, text="Channel (starts over)")
    setup.pack(fill="x", pady=(8, 0))
    for i, (text, script) in enumerate(SETUPS):
        tk.Button(setup, text=text, anchor="w",
                  command=lambda s=script, t=text: (sim.send("reset"), run("allmodes netdefs " + s, t))
                  ).grid(row=i // 2, column=i % 2, sticky="ew", padx=1, pady=1)
    events = tk.LabelFrame(right, text="Things that happen")
    events.pack(fill="x", pady=(8, 0))
    for i, (text, script) in enumerate(EVENTS):
        tk.Button(events, text=text, anchor="w", command=lambda s=script, t=text: run(s, t)
                  ).grid(row=i // 2, column=i % 2, sticky="ew", padx=1, pady=1)

    def on_key(e):
        name = e.keysym if e.keysym.isdigit() and len(e.keysym) == 1 else KEYSYM.get(e.keysym) or KEYSYM.get(e.keysym.lower())
        if e.keysym.startswith("KP_") and e.keysym[3:].isdigit():
            name = e.keysym[3:]
        if name is not None:
            key(name, bool(e.state & 0x1))

    def tick():
        run("wait:100")     # the radio's clock: messages time out, a command call ends
        root.after(100, tick)

    root.bind("<Key>", on_key)
    run("allmodes netdefs " + SETUPS[0][1], SETUPS[0][0])
    root.after(100, tick)
    root.mainloop()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bm", help="a BrandMeister talkgroup list (number;option;name) in place of docs/data/dmr's")
    ap.add_argument("--scale", type=int, default=2, help="screen pixels a radio pixel (default 2)")
    ap.add_argument("--self-test", action="store_true", help="no window: check the lists and the simulator")
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="ui_live.") as tmp:
        lists = make_lists(tmp, a.bm)
        sim = Sim(lists, os.path.join(tmp, "screen.png"), a.scale)
        try:
            if a.self_test:
                fails = 0
                for kind, script in (("bm", "net:bm quick 8 expect:screen=net-directory"),
                                     ("p25", "dlmode:p25 net:air quick 8 expect:screen=net-directory"),
                                     ("dstar", "dlmode:dstar net:ds quick 9 expect:screen=net-link")):
                    sim.send("reset")
                    err = sim.send(script)
                    print("%-6s %6d rows  %s" % (kind, lists.get(kind, ("", 0))[1], err or "ok"))
                    fails += bool(err)
                return 1 if fails else 0
            window(sim, lists)
        finally:
            sim.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
