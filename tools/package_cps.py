#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bundle the matching DM-32UV codeplug editor, retaining the companion site's CHIRP and PIN support."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "integration/cps"
BASE = "ec62a1ef36c273dc54f0ac5f5da6e29aca47f5bc"
URL = "https://github.com/donttellmeimcute/dm32-web-cps-flasher.git"
INSTRUCTIONS = """DM-32UV and DM-36 Codeplug Editor / Editor de codeplug DM-32UV y DM-36

Extract this folder, then run / Descomprime esta carpeta y ejecuta:
  python3 -m http.server 8000 --bind 127.0.0.1
Windows:
  py -m http.server 8000 --bind 127.0.0.1
Español: http://localhost:8000/codeplug/
English: http://localhost:8000/en/codeplug/
Open in Chrome or Edge. Use the programming cable with the radio booted normally.
"""


def package_reflectors(src, dest):
    """Copy the reflector lists the editor offers (docs/data/reflectors) and write their index.json: the day they were
    gathered, the DVRef credit line, each mode's list and every XLX reflector's (number, file, modules, first names)"""
    def data_lines(text):
        return [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]

    def header(text):
        return [l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")]
    dest.mkdir(parents=True, exist_ok=True)
    index = {"gathered": "", "attribution": "", "lists": [], "xlx": []}
    for kind in ("dstar", "p25", "nxdn"):
        text = (src / f"{kind}.txt").read_text(encoding="utf-8")
        shutil.copyfile(src / f"{kind}.txt", dest / f"{kind}.txt")
        index["lists"].append({"type": kind, "file": f"{kind}.txt", "entries": len(data_lines(text))})
        for line in header(text):
            day = re.search(r"gathered (\d{4}-\d{2}-\d{2})", line)
            index["gathered"] = max(index["gathered"], day[1]) if day else index["gathered"]
            if "DVRef" in line and not index["attribution"]:
                index["attribution"] = line
    (dest / "dmr-xlx").mkdir(exist_ok=True)
    for path in sorted((src / "dmr-xlx").glob("xlx*.txt")):
        rows = data_lines(path.read_text(encoding="utf-8"))
        names = [r.split(";")[1].strip()[2:].strip() for r in rows if r.count(";") >= 1]
        shutil.copyfile(path, dest / "dmr-xlx" / path.name)
        index["xlx"].append({"xlx": path.stem[3:].upper(), "file": f"dmr-xlx/{path.name}", "entries": len(rows),
                             "names": ", ".join(n for n in names if n)[:60]})
    (dest / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def package(out, source=URL, firmware_dir=ROOT / "dist"):
    strings = json.loads((ASSETS / "strings.json").read_text())
    # Each editor feature's strings (strings-<feature>.json) are read after strings.json and may override its texts
    for extra in sorted(ASSETS.glob("strings-*.json")):
        more = json.loads(extra.read_text())
        for lang in strings:
            strings[lang].update(more.get(lang, {}))
    editor_source = ROOT / "build/current/site"
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        def git(*args):
            subprocess.run(["git", "-C", tree, *args], check=True)
        git("init", "-q")
        git("fetch", "-q", "--depth=1", str(source), BASE)
        git("checkout", "-q", "--detach", BASE)
        git("apply", str(ASSETS / "editor.patch"))
        git("apply", str(ASSETS / "auto-digital.patch"))
        git("apply", str(ASSETS / "m17-destinations.patch"))
        git("apply", str(ASSETS / "authorized-cps-key-read.patch"))
        git("apply", str(ASSETS / "channel-transfer.patch"))
        git("apply", str(ASSETS / "restricted-write-baseline.patch"))
        git("apply", str(ASSETS / "fm-mdc-editor.patch"))
        git("apply", str(ASSETS / "portable-clone.patch"))
        git("apply", str(ASSETS / "ysf-auto-deviation.patch"))
        git("apply", str(ASSETS / "p25-csv-clone-theme.patch"))
        git("apply", str(ASSETS / "privacy-workflow.patch"))
        # Keep the pinned editor's release checks while admitting the matching
        # Phase 2 variant's explicit sha-p25p2 version alongside normal presets.
        git("apply", str(ASSETS / "phase2-release-catalog.patch"))
        # The pinned editor reads a stock DCS word as a decimal number; the stock radio stores BCD nibbles (#338)
        git("apply", str(ASSETS / "stock-dcs-bcd.patch"))
        git("apply", "-C1", str(ASSETS / "dpmr446.patch"))
        subprocess.run(["node", "--test", str(tree / "tests/dpmr446.test.mjs")], check=True)
        for name in ("static/js/codeplug/protected-backup.js", "static/js/editor/protectedpart.js"):
            shutil.copyfile(editor_source / name, tree / name)
        git("apply", str(ASSETS / "tier3-dialing.patch"))
        shutil.copyfile(ASSETS / "tier3-dialing.test.mjs", tree / "tests/tier3-dialing.test.mjs")
        subprocess.run(["node", "--test", str(tree / "tests/tier3-dialing.test.mjs")], check=True)
        git("apply", "-C1", str(ASSETS / "p25-adp.patch"))
        git("apply", str(ASSETS / "capacity-plus.patch"))
        shutil.copyfile(ASSETS / "capacity-plus.test.mjs", tree / "tests/capacity-plus.test.mjs")
        subprocess.run(["node", "--test", str(tree / "tests/capacity-plus.test.mjs")], check=True)
        shutil.copyfile(ASSETS / "p25-adp.test.mjs", tree / "tests/p25-adp.test.mjs")
        subprocess.run(["node", "--test", str(tree / "tests/p25-adp.test.mjs")], check=True)
        # Channel networks: the Networks tab, a channel's network and hotspot prefix, the networks file and DMRGateway
        # imports (the fork's, merged from this branch's PR #450)
        git("apply", str(ASSETS / "networks.patch"))
        # The Channels tab's mode tabs: All, and a tab per mode with its own fields (the fork's, merged from PR #453)
        git("apply", str(ASSETS / "channel-tabs.patch"))
        # Share the YSF channel format with the firmware tree. The offline editor has a separate CSV schema.
        ysf_module = "static/js/codeplug/mode_ysf.js"
        shutil.copyfile(editor_source / ysf_module, tree / ysf_module)
        git("apply", str(ASSETS / "ysf-room-csv.patch"))
        git("apply", "-C1", str(ASSETS / "nxdn-scrambler.patch"))
        shutil.copyfile(ASSETS / "nxdn-scrambler.test.mjs", tree / "tests/nxdn-scrambler.test.mjs")
        subprocess.run(["node", "--test", str(tree / "tests/nxdn-scrambler.test.mjs")], check=True)
        git("apply", str(ASSETS / "tetra-channels.patch"))
        shutil.copyfile(ASSETS / "tetra-channels.test.mjs", tree / "tests/tetra-channels.test.mjs")
        subprocess.run(["node", "--test", str(tree / "tests/tetra-channels.test.mjs"),
                        str(tree / "tests/channel-tabs.test.mjs")], check=True)
        # Network directories and the NXDN ID list: the Networks tab's lists, the ID databases tab, read and write
        git("apply", str(ASSETS / "directories.patch"))
        # Every radio-wide setting as a codeplug key, in a Settings area with sub-tabs; the side keys; the D-STAR message
        git("apply", str(ASSETS / "settings-editor.patch"))
        # One-click talkgroup lists (BrandMeister, TGIF, packaged below) and RadioID's NXDN list downloaded
        git("apply", str(ASSETS / "lists.patch"))
        # The D-STAR call list (call routing): the "calls" kind, its reader and QuadNet's Smart Groups as a starter list
        git("apply", str(ASSETS / "dstar-calls.patch"))
        # APRS symbols by name in Settings > APRS details: an emoji where Unicode has a clear match, else an icon of our
        # own (tools/aprs_symbols.py writes the module and integration/cps/strings-aprs.json)
        git("apply", str(ASSETS / "aprs-symbols.patch"))
        # SmartBeaconing's seven settings (record 0xD970, Kenwood's units), in the APRS sub-tab
        git("apply", str(ASSETS / "aprs-smart.patch"))
        # The repeater list: made from Icom's list or common CSV files, filtered, and read and written in its own area
        git("apply", str(ASSETS / "repeater-list.patch"))
        # Reflector lists: a mode's list loaded as a named network with its directory (D-STAR, DMR XLX, P25, NXDN), the
        # generated lists packaged below for one click; M17 and YSF lists read and shown only (no directory on the radio yet)
        git("apply", str(ASSETS / "reflector-lists.patch"))
        # The status bar's battery as an icon, a percentage or both (key 0xD921, Settings > Display)
        git("apply", str(ASSETS / "battery-style.patch"))
        # A channel's link target (Link to): what holding 9 on the radio's Home links, in its binding (key 0xD400+),
        # a Fusion, M17 or D-STAR channel's with no network
        git("apply", str(ASSETS / "link-target.patch"))
        # Directory files version 2: a second line the same as the record before's is one byte, as net_write.py
        # writes it (the reflector lists' modules no longer repeat their server's description)
        git("apply", str(ASSETS / "directories-same-line.patch"))
        subprocess.run(["node", "--test", str(tree / "tests/netdir-same.test.mjs")], check=True)
        # The fast protocol asks again a request that only reads when no answer came (a byte lost on a serial cable)
        git("apply", str(ASSETS / "fastlink-retry.patch"))
        subprocess.run(["node", "--test", str(tree / "tests/fastlink-retry.test.mjs")], check=True)
        # No donation links or outside counters in this branch's editor (the jeffgus site's choice; see its
        # tools/debrand.py): support.js becomes inert, the supporter list and visit counter go
        (tree / "static/js/support.js").write_text("// SPDX-License-Identifier: MIT\n// No donation link after a write.\n"
                                                   "export function supportAfterSuccess() {}\n")
        for gone in ("static/js/kofi-supporters.js", "static/js/visit-counter.js"):
            (tree / gone).unlink(missing_ok=True)
        # Tux in place of the original author's avatar (Larry Ewing's Linux penguin with The GIMP; Inkscape's sample
        # drawing, GPL-2.0-or-later; credited in integration/cps/README-images.txt)
        shutil.copyfile(ASSETS / "tux.png", tree / "static/img/lyra.png")
        shutil.copyfile(ASSETS / "favicon-tux.png", tree / "static/img/favicon-lyra.png")
        # The talkgroup lists the editor's Networks tab loads with one click (codeplug/bundled.js), with their index
        lists = tree / "static/js/codeplug/lists"
        lists.mkdir(parents=True, exist_ok=True)
        for name in ("brandmeister-talkgroups.txt", "TGList_TGIF.txt", "lists.json"):
            shutil.copyfile(ROOT / "docs/data/dmr" / name, lists / name)
        shutil.copyfile(ROOT / "docs/data/dstar/dstar-calls-quadnet.txt", lists / "dstar-calls-quadnet.txt")
        # and the reflector lists (codeplug/reflists.js), with their index.json, in their own folder
        package_reflectors(ROOT / "docs/data/reflectors", lists / "reflectors")
        # The matching package uses the same default signal tools as this firmware.
        shutil.copyfile(ASSETS / "signal-tools-custommodes.js", tree / "static/js/flasher/custommodes.js")
        # The pinned editor predates the DM-36. Its offline catalog drives serial identification.
        catalog_file = tree / "data/radios.json"
        catalog = json.loads(catalog_file.read_text())
        catalog["radios"].append(json.loads((ASSETS / "dm36-radio.json").read_text()))
        catalog_file.write_text(json.dumps(catalog, indent=1) + "\n")
        manifests = sorted(firmware_dir.resolve().glob("rfoundry-dm32-*.json"))
        if not manifests:
            raise ValueError(f"No firmware manifests in {firmware_dir}")
        # Bind the offline release inventory and both footer stamps to the firmware being published.
        subprocess.run([sys.executable, tree / "tools/set_firmware.py", *manifests], check=True)
        for lang, name in (("es", "codeplug/index.html"), ("en", "en/codeplug/index.html")):
            p = tree / name
            html = p.read_text()
            mark = re.search(r'(<script type="application/json" id="i18n">)(.*?)(</script>)', html, re.S)
            if not mark:
                raise ValueError(f"Missing editor translations in {name}")
            labels = json.loads(mark[2])
            labels.update(strings[lang])
            privacy_labels = json.loads((editor_source / f"i18n/{lang}.json").read_text())
            labels.update({key: value for key, value in privacy_labels.items()
                           if key.startswith(("editor.protected.", "editor.bulk_", "editor.keys.bulk_arc4",
                                              "editor.csv.err.privacy_", "editor.ysf.room"))
                           or key in ("editor.csv.save_privacy", "editor.problem.ysf_room")})
            html = html[:mark.start(2)] + json.dumps(labels, ensure_ascii=False) + html[mark.end(2):]
            html = re.sub(r'<script[^>]*src="[^"]*/(?:pwa|kofi-supporters|visit-counter)\.js[^"]*"[^>]*></script>', "", html)
            html = re.sub(r'\n?<section class="wrap creator-wrap".*?</div>\s*</div>\s*</section>\s*?\n', "\n", html, flags=re.S)
            html = re.sub(r'[ \t]*<a [^>]*href="https://(?:ko-fi\.com|boosty\.to|throne\.com|youtube\.com/@)[^"]*"[^>]*>.*?</a>[ \t]*\n?', "", html, flags=re.S)
            html = re.sub(r'[ \t]*<a class="support-nav"[^>]*>.*?</a>[ \t]*\n?', "", html, flags=re.S)
            html = re.sub(r'[ \t]*<div class="footer-support">\s*</div>[ \t]*\n?', "", html)
            p.write_text(html)
        # Test the actual modules shipped to users as well as their firmware-source equivalents.
        suite = (editor_source / "tests/p25-lists.test.mjs").read_text()
        test_path = tree / "tests/release-lists.test.mjs"
        test_path.write_text(suite)
        write_test = tree / "tests/release-file-write.test.mjs"
        write_test.write_bytes((ASSETS / "file-write.test.mjs").read_bytes())
        auto_test = tree / "tests/auto-digital.test.mjs"
        auto_test.write_bytes((ASSETS / auto_test.name).read_bytes())
        transfer_test = tree / "tests/channel-transfer.test.mjs"
        transfer_test.write_bytes((ASSETS / transfer_test.name).read_bytes())
        tools_test = tree / "tests/signal-tools.test.mjs"
        tools_test.write_bytes((ASSETS / tools_test.name).read_bytes())
        aprs_test = tree / "tests/aprs-symbols.test.mjs"
        aprs_test.write_bytes((ASSETS / aprs_test.name).read_bytes())
        ysf_test = tree / "tests/ysf-deviation.test.mjs"
        ysf_test.write_bytes((editor_source / "tests" / ysf_test.name).read_bytes())
        subprocess.run(["node", "--test", str(test_path), str(write_test), str(auto_test), str(transfer_test), str(ysf_test), str(tools_test),
                        str(tree / "generator/optional-read-pin.test.mjs"), str(tree / "tests/networks.test.mjs"),
                        str(tree / "tests/netdir.test.mjs"), str(tree / "tests/settings-keys.test.mjs"),
                        str(tree / "tests/channel-tabs.test.mjs"), str(tree / "tests/bundled-lists.test.mjs"),
                        str(tree / "tests/dstar-calls.test.mjs"), str(aprs_test), str(tree / "tests/rptlist.test.mjs"),
                        str(tree / "tests/reflists.test.mjs"), str(tree / "tests/link-target.test.mjs")], check=True)
        privacy_tests = []
        for name in ("editor", "csv", "protected-backup"):
            test_path = tree / "tests" / f"privacy-{name}.test.mjs"
            shutil.copyfile(editor_source / "tests" / f"{name}.test.mjs", test_path)
            privacy_tests.append(str(test_path))
        subprocess.run(["node", "--test", "--test-name-pattern", "protected CPS|bulk ARC4|DMR privacy",
                        *privacy_tests], check=True)
        paths = ["LICENSE", "NOTICE", "codeplug/index.html", "en/codeplug/index.html", "manifest.webmanifest"]
        for directory in ("static", "data"):
            paths.extend(p.relative_to(tree).as_posix() for p in sorted((tree / directory).rglob("*")) if p.is_file())
        out.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(out, "w", ZIP_DEFLATED) as z:
            for name in paths:
                z.write(tree / name, name)
            z.writestr("README.txt", INSTRUCTIONS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=URL, help="pinned editor Git repository or local mirror")
    parser.add_argument("--out", type=Path, default=ROOT / "dist/dm32-codeplug-editor.zip")
    parser.add_argument("--firmware-dir", type=Path, default=ROOT / "dist", help="packaged firmware manifests and images")
    args = parser.parse_args()
    package(args.out, args.source, args.firmware_dir)
