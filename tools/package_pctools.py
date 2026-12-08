#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""Bundle the computer-side tools a release's users need, ready to run with Python 3 alone (pyserial for a programming
cable): net_write.py (networks, talkgroup lists, NXDN IDs and the repeater list, docs/channel-networks.md 4) with the
helpers it imports, the repeater list builder and its importers (tools/repeaters), the lists of docs/data and an example
definitions file. net_write.py and its helpers exist only in the built tree (tools/build_current.py applies the patch
series), so this runs after the build.

  package_pctools.py [--tree build/current] [--out dist/dm32-pc-tools.zip]

Then it unpacks the zip in a scratch folder and runs the tools from it (build a directory file from the example, read
the sample repeater list): a bundle missing a file fails here, not on a user's computer. Nothing touches a radio.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = "dm32-pc-tools"
# from the built tree: net_write.py and what it imports (cps_fast -> cps_client, rfoundry_debug, stub/stubtool)
TREE_FILES = ["tools/net_write.py", "tools/cps_fast.py", "tools/cps_client.py", "tools/rfoundry_debug.py",
              "stub/stubtool.py", "stub/f4stub.py", "tools/rfoundry/pyproject.toml", "tools/rfoundry/README.md"]
TREE_DIRS = ["tools/rfoundry/rfoundry"]
DATA = ["dmr", "dstar", "p25-nxdn", "repeaters"]

EXAMPLE = """\
# Networks for net_write.py (docs/channel-networks.md section 4 has every field). Edit the channel names to match
# channels in your codeplug, then:  python3 tools/net_write.py --port PORT put my-networks.toml

[[network]]
name = "BrandMeister"
tag = "BM"
list = "data/dmr/brandmeister-talkgroups.txt"
columns = { name = 2 }          # this list is number;option;name;description
kind = "talkgroups"
modes = ["dmr"]
select = "direct"
disconnect = 4000
echo = { number = 9990, call = "private" }   # BrandMeister's parrot: Link, Parrot (echo test)

[[network]]
name = "TGIF"
tag = "TGIF"
list = "data/dmr/TGList_TGIF.txt"   # number,name
modes = ["dmr"]

[[repeater]]
channel = "Hotspot BM"          # an existing channel, by name
network = "BrandMeister"
default = 91

[[repeater]]
channel = "Hotspot TGIF"
network = "TGIF"
prefix = 5                      # the hotspot's digit for this network, if it has one
width = 6

# NXDN caller names: download radioid.net's nxdn.csv beside this file and uncomment
# nxdn_ids = "nxdn.csv"
"""

README = """\
# DM-32UV computer tools

For the DM32-nxdn-p25 firmware release {version}. Needs Python 3.11 or newer; for a programming cable (rather than the
radio's USB port) also `pip install pyserial`. Run the commands from this folder.

## Networks and talkgroup names

Edit `my-networks.toml` (the channel names must be channels in your codeplug), then:

    python3 tools/net_write.py --port /dev/ttyUSB0 put my-networks.toml     # Windows: --port COM3
    python3 tools/net_write.py --port /dev/ttyUSB0 show                     # what the radio holds

`put` saves what it replaces first; `restore FILE` puts it back. `net_write.py build my-networks.toml --out dir.bin`
checks a definitions file without a radio. `--from-dmrgateway FILE` turns a copy of a Pi-Star hotspot's
`/etc/dmrgateway` into `[[repeater]]` entries. The web codeplug editor (Networks tab) does the same from a browser.

## Repeater list (Tools > Repeaters)

1. Turn an export into the common CSV: `tools/repeaters/icom.py`, `repeaterbook.py` or `brandmeister.py` (each has
   `--help`).
2. Build the list file:

       python3 tools/repeaters/rptlist.py build repeaters.csv --out repeaters.rlst --near LAT,LON --km 150

3. Load it:

       python3 tools/net_write.py --port /dev/ttyUSB0 repeaters repeaters.rlst      # "-" instead of a file erases it

`data/repeaters/sample.rlst` is a made-up list to try (`rptlist.py show data/repeaters/sample.rlst`).

## Reflector lists (D-STAR REF, DCS, XRF; XLX over DMR)

    python3 tools/reflectors.py          # about 15 minutes: visits every reflector's dashboard once

writes `reflectors/lists/`: `dstar-all.txt` (or `dstar-ref.txt`, `dstar-dcs.txt`, `dstar-xrf.txt`) for a D-STAR
network of kind `modules`, and `xlx-dmr/xlxNNN-dmr.txt` for a hotspot's XLX network over DMR (a private call to
64000 + n picks module n). Load them in the web editor (Directories, Import) or name them in `my-networks.toml`.
`--no-dashboards` reads the lists only (a minute). `net_write.py --from-dmrgateway` makes the XLX network's table
from your hotspot's `/etc/dmrgateway`. The sources state no reuse terms: the lists are for your own radio.

## Licences

`tools/net_write.py`, `tools/reflectors.py` and `tools/repeaters/` are GPL-3.0-or-later (LICENSE). `tools/cps_*.py`, `tools/rfoundry_debug.py`,
`tools/rfoundry/` and `stub/` are RadioFoundry's, MIT (LICENSE-RadioFoundry). Each file's SPDX line says which.
"""


def package(tree, out, version):
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        def add(src, arc):
            z.write(src, f"{TOP}/{arc}")
        for f in TREE_FILES:
            add(tree / f, f)
        for d in TREE_DIRS:
            for p in sorted((tree / d).rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    add(p, p.relative_to(tree).as_posix())
        for p in sorted((ROOT / "tools/repeaters").glob("*.py")):
            add(p, f"tools/repeaters/{p.name}")
        add(ROOT / "tools/reflectors.py", "tools/reflectors.py")
        for d in DATA:
            for p in sorted((ROOT / "docs/data" / d).iterdir()):
                if p.is_file():
                    add(p, f"data/{d}/{p.name}")
        add(ROOT / "LICENSE", "LICENSE")
        add(tree / "LICENSES/MIT.txt", "LICENSE-RadioFoundry")
        z.writestr(f"{TOP}/my-networks.toml", EXAMPLE)
        z.writestr(f"{TOP}/README.md", README.format(version=version))


def self_test(out):
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(out).extractall(tmp)
        top = Path(tmp) / TOP
        run = lambda *a: subprocess.run([sys.executable, "-I", *a], cwd=top, check=True,  # noqa: E731
                                        capture_output=True, text=True).stdout
        report = run("tools/net_write.py", "build", "my-networks.toml", "--out", "dir.bin")
        assert "2 directories" in report and (top / "dir.bin").stat().st_size > 0, report
        assert "repeaters" in run("tools/net_write.py", "--help")
        assert run("tools/repeaters/rptlist.py", "show", "data/repeaters/sample.rlst").strip()
        assert "reflectors.json" in run("tools/reflectors.py", "--help")
        # the helpers net_write.py imports when it talks to a radio
        run("-c", "import sys; sys.path[:0] = ['tools', 'stub']; import cps_fast, cps_client, rfoundry_debug, stubtool")
    print(f"package_pctools: {out.name} runs on its own")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tree", type=Path, default=ROOT / "build/current")
    ap.add_argument("--out", type=Path, default=ROOT / "dist/dm32-pc-tools.zip")
    ap.add_argument("--version", default=os.environ.get("VERSION", "(local build)"))
    a = ap.parse_args()
    package(a.tree, a.out, a.version)
    self_test(a.out)


if __name__ == "__main__":
    sys.exit(main())
