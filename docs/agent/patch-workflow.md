<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Changing, building, testing and re-fitting the patch series

The firmware source is not in this repository. `tools/build_current.py` assembles it in the ignored `build/current`:
RadioFoundry at `PIN` (`e89121e9`), then the fork's patches, then ours, all from `integration/current/` in the order
of `prepare()`. D-STAR is not patched: `prepare()` copies `src/dstar/` to `core/dstar` before any patch.

## Adding a change

1. Assemble the tree (`python3 tools/build_current.py`, or call `prepare()` as below) and note the baseline:
   `cd build/current && git add -A && git write-tree`. The baseline of a new patch is the final tree of the series
   ([state.md](state.md)).
2. Edit in `build/current`. A new file needs `git add -N` (or `git add -A`) before it shows in a diff.
3. Make the patch: `git add -A && git diff --cached --binary <baseline> -- . ':(exclude)core/dstar' >
   ../../integration/current/<name>.patch`, and add a `run('git', 'apply', ...)` line at the end of `prepare()`.
4. D-STAR sources: edit `src/dstar/` in the outer repo (and copy into the tree), never in a patch. The fork's
   `issue133-dstar-pcm-preamp.patch` edits `core/dstar/radio_dstar.c` after the copy, so never overwrite the tree copy
   from `src`; apply the src diff on top.
5. Verify: `python3 tools/build_current.py` rebuilds from a clean tree; `git add -A && git write-tree` in
   `build/current` must equal your tree id.

`prepare()` hard-resets `build/current`: work left only there is lost on the next build. Calling it directly needs an
absolute path and `dstar=True`: `b.prepare(pathlib.Path('build/current').resolve(), True)`. Never use `git stash` in
`build/current` to get a baseline: its HEAD is the RadioFoundry pin, so a stash reverts every patch.

## Building

- The firmware without the script (keeps your edits): in `build/current`, first `make BOARD=dm32 CROSS=<repo>/toolchain/bin/csky-elf- registry`, then
  `make -j16 BOARD=dm32 CROSS=... CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_HOTSPOT=n CONFIG_NET_HTTP=y CONFIG_SFR=y all stack-check`.
  `csky-elf-size build/dm32/rfoundry_dm32.elf` gives the sizes.
- Off-switch builds: `make ... CONFIG_X=n BUILD=build/t-x all`, then `rm -rf build/t-x`. A whole-file `#if` guard is
  common: code appended to such a file goes inside it, and a definition is guarded like its callers.
- Toolchain: the ignored `toolchain/` (C-SKY GCC 14.3.0). Rebuilding it on Fedora 45 needs
  `CC='gcc -std=gnu17' CXX='g++ -std=gnu++17' SOURCES_ONLY=research/toolchain sh tools/bootstrap_toolchain.sh`, then
  `sh tools/bootstrap_newlib.sh`.
- Limits: RAM is the tight one (`radio_view_t` is copied five times, so a field costs five times its size); the UI
  task stack has 160 B left. `settings_t` must not start a third page (`settingsTest` hard-codes two); small new
  settings take a spare bit (Units uses `home_flags` 0x08) or a keyed codeplug record (0x8000-0xFFFE, ours 0xD0F0+).

## Testing

- The CI host test list is in `.github/workflows/firmware.yml` (the `tests="..."` lines). Build them with
  `make -C build/current/tests/host -j16 -k <tests>` and run each. Also: `python3 netWriteTest.py`,
  `make check-classic-ui`, `make check-run`, `./uiSim --layout`, `python3 tools/i18n.py --check --allow-pending`.
- UI flows: `uiFlowTest` (with M17 and YSF/Wires-X), `uiFlowTestDstar`, `uiFlowTestM17`, `uiFlowTestReplay` (no
  Wires-X). Make does not rebuild a test when only the Makefile changed: delete the binary.
- A segfault in `uiFlowTest` prints nothing (stdout is buffered): check the exit code, then `gdb -batch -ex run -ex bt`.
- Simulator tokens worth knowing: `dlmode:<mode>`, `csrx:SRC,DST[,meters,bearing|t|v|o]`, `csmove:kmh,course,alt`,
  `csrxend`, `p25rx:src,dst[,u|e|o][,meters,bearing]`, `nxdnrx:ran,dst`, `call:id,tg,g`, `dstarmessage:TEXT`,
  `dstarposition:lat_e7,lon_e7`, `gps:LAT,LON|none`, `rptlist:sample|none`, `units:metric|imperial`, `allmodes`.
  The `mode=` check prints `fm` for M17. Value rows flagged `UI_ITEM_DIM` cannot take the focus.
- Screenshots: `tests/host/uiSim --geom 240x320i10x5 --script "<tokens>" --out f.png` (no YSF/M17/D-STAR in uiSim;
  `uiSimAll` has every mode).
- Web simulator: `make -C build/current/tests/host uiSimAll && sh tools/ui_web/build.sh && sh tools/ui_web/check.sh`.
  It has its own `include/zlib.h` and `crc32` (in `rt.c`), since Fedora's wasi-libc has no zlib.
- Translations: add strings with `TR()`/`TRN()`, run `python3 tools/i18n.py --sync`, fill `msgstr` by `msgctxt`.
  Chinese only with glyphs already in `core/ui/cjk_font_data.c`; `i18n.py --check` is the only reliable test (the
  font to rebuild it is not installed).
- After changing network, channel-editor, loader or Link code, run the `network-logic-verifier` agent
  (`.claude/agents/`).
- Local-only CI gaps: GCC 16 warns in the fork's D-STAR stream tests; `Decode digital TX with MMDVM` needs
  nlohmann-json. CI (Ubuntu GCC 13) has neither problem.

## Re-fitting onto a new fork version

Worked on 2026-12-03 (35 fork commits, 16 of ours):

1. On a new local branch, `git merge --no-ff --no-commit origin/main`; resolve conflicts in our own files
   (`tools/build_current.py` usually merges by itself; the fork's new patches go before ours).
2. Assemble the fork-only tree: import `build_current`, replace `b.run` with a wrapper that skips our patch names,
   call `prepare(abs_tree, True)`, then `git add -A && git write-tree`.
3. For each of our patches in order: `git apply --binary --3way --exclude='core/ui/lang/*' <patch>`, resolve,
   build what it touches, `git add -A`, record `git write-tree`.
4. Catalog steps (`i18n-catalogs`, and the patches after it, which carry their own strings): `i18n.py --sync`, then
   fill empty `msgstr` from the previous final tree by `(msgctxt, msgid)` with `i18n.read_po`, then sync again. Take a
   string from the tree where it last existed (a later patch may have replaced it).
5. Regenerate every patch as `git diff --binary <tree before> <tree after> -- . ':(exclude)core/dstar'`.
6. A fix that belongs in an earlier patch: change the blobs in each later tree through a temporary
   `GIT_INDEX_FILE` (`read-tree`, `hash-object -w`, `update-index --cacheinfo`, `write-tree`); a diff's context
   differs between trees.
7. Full clean `build_current.py`, the full host test list, CI.

Conflicts met so far: the fork's M17 ECD original caller against our META re-read (merged in `call_lsf`); the fork's
Wires-X simulator hook and timers (ours replaces them); spare settings bytes the fork took (`p25_tx_offset_steps`);
the fork's Factory Classic test (builds with `CONFIG_YSF_WIRESX`, uses our Link screen); test target lists in
`tests/host/Makefile`.
