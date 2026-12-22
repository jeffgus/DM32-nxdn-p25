<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Changing, building, testing and re-fitting the patch series

The firmware source is not in this repository. `tools/build_current.py` assembles it in the ignored `build/current`:
RadioFoundry at `PIN` (`e89121e9`), then the fork's patches, then ours, all from `integration/current/`. The fork's
patches are applied in two places: `prepare()`, then about 40 more in `main()` (weak-uhf-rx through
squelch-level-one, the opt-in `--extension` overlays among them; then the three of the fork's open PR #510 by ea1nk,
`start-identity-stack`, `gps-integer-math` and `div64`, which this branch carries ahead of the fork's merge). Ours are in `apply_branch_series()`, called in `main()`
after the last of the fork's, so a new fork patch added to either place goes before ours. It starts with
`i18n.py --sync` (the fork syncs only after its last patch, so our patches carry only their own strings). After ours
the fork's last steps run: `i18n.py --sync` (then a no-op), `tools/pack_ui_assets.py` (packs the Latin fonts and the
splash) and `lossless-ui-decode.patch`. Since 11fd0ff the fork's own full image is linked with LTO (`LTO=1` for the full
variant, and the DM-32's `config.mk` defaults to it), so ours is too. D-STAR: `prepare()` copies `src/dstar/` (the fork's D-STAR sources, unchanged) to `core/dstar` before
any patch; this branch's D-STAR edits are `dstar-series.patch`, applied after the fork's patches and before ours.

## Adding a change

1. Assemble the tree (`python3 tools/build_current.py`, or call `prepare()` as below) and note the baseline:
   `cd build/current && git add -A && git write-tree`. The baseline of a new patch is the final tree of the series
   ([state.md](state.md)).
2. Edit in `build/current`. A new file needs `git add -N` (or `git add -A`) before it shows in a diff.
3. Make the patch: `git add -A && git diff --cached --binary <baseline> -- . ':(exclude)core/dstar' >
   ../../integration/current/<name>.patch`, and add a `run('git', 'apply', ...)` line at the end of `apply_branch_series()`.
4. D-STAR sources: `src/dstar/` stays as the fork has it. Our edits to `core/dstar` go in `dstar-series.patch`
   (regenerate it as the diff of `core/dstar` between the tree before it and after it); every other patch of ours
   excludes `core/dstar`. The CI's D-STAR checks in `.github/workflows/firmware.yml` compile from
   `build/current/core/dstar` (the patched copy), never from `src/dstar`; the fork's workflow uses `src/dstar`, so
   keep ours on a merge.
5. Verify: `python3 tools/build_current.py` rebuilds from a clean tree; `git add -A && git write-tree` in
   `build/current` must equal your tree id.

`prepare()` hard-resets `build/current`: work left only there is lost on the next build. Calling it directly needs an
absolute path and `dstar=True`: `b.prepare(pathlib.Path('build/current').resolve(), True)`. Never use `git stash` in
`build/current` to get a baseline: its HEAD is the RadioFoundry pin, so a stash reverts every patch.

## Building

- The firmware without the script (keeps your edits): in `build/current`, first `make BOARD=dm32 CROSS=<repo>/toolchain/bin/csky-elf- registry`, then
  `make -j16 BOARD=dm32 CROSS=... LTO=1 CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_MONITOR_SCAN=y CONFIG_CW=y CONFIG_SATELLITE_TLE=n CONFIG_HOTSPOT=n CONFIG_NET_HTTP=n CONFIG_SFR=n CONFIG_UI_KAWAII=y all stack-check`
  (the release's options: the HTTP status page has been off since 2026-12-08, its flash went to D-STAR call routing;
  SFR since 2026-12-12, when the fork's f899bdb work left the image 45 KB over flash. The fork's Kawaii UI layer, which
  turns on its Bubble UI, was off from 2026-12-12 and is on again since the re-fit onto 11fd0ff (with LTO; about 53 KB);
  `--no-ui-kawaii` builds without it. The fork's satellite TLE store (about 30 KB, in the fork's own Full image since
  11fd0ff) does not fit beside it. Built without `pack_ui_assets.py` and `lossless-ui-decode.patch` the image is about
  17 KB bigger than the release's).
  `csky-elf-size build/dm32/rfoundry_dm32.elf` gives the sizes.
- Off-switch builds: `make ... CONFIG_X=n BUILD=build/t-x all`, then `rm -rf build/t-x`. A whole-file `#if` guard is
  common: code appended to such a file goes inside it, and a definition is guarded like its callers.
- Toolchain: the ignored `toolchain/` (C-SKY GCC 14.3.0). Rebuilding it on Fedora 45 needs
  `CC='gcc -std=gnu17' CXX='g++ -std=gnu++17' SOURCES_ONLY=research/toolchain sh tools/bootstrap_toolchain.sh`, then
  `sh tools/bootstrap_newlib.sh`.
- Limits: RAM is the tight one (`radio_view_t` is copied five times, so a field costs five times its size); the UI
  task stack has little left (see [state.md](state.md)). `settings_t` must not start a third page (`settingsTest`
  hard-codes two; the record is 488 bytes since the fork's f899bdb fields); small new settings take a spare bit (Units uses
  `home_flags` 0x20; the fork's black/orange theme has 0x08, its night green 0x10) or a keyed codeplug record (0x8000-0xFFFE, ours 0xD0F0+;
  the fork's NXDN trunk tables use 0x0B00-0x0FFF).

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

Worked on 2026-12-03 (35 fork commits, 16 of ours) and 2026-12-06 (34 fork commits, 21 of ours). On 2026-12-12
(fork f899bdb, 34 of ours) a commit chain was quicker than the tree-by-tree steps below: in `build/current`, commit
the fork-only tree (every fork patch, including those of `main()`), then one commit per patch of ours on the old
fork tree, `git rebase --onto <new fork commit> <old fork commit>`, resolve each stop, fix earlier patches with
`fixup!` commits and `git rebase -i --autosquash` (`GIT_SEQUENCE_EDITOR=true`), and regenerate each patch as
`git diff --binary --abbrev=8 <commit>^ <commit>`. When a later patch rewrote the same lines, resolve it with the
later version plus the fix, never by taking the whole file (that drops the fixups of the patches in between). The
steps:

1. On a new local branch, `git merge --no-ff --no-commit origin/main`; resolve conflicts in our own files
   (`tools/build_current.py` usually merges by itself; the fork's new patches go before ours).
2. Assemble the fork-only tree: import `build_current`, replace `b.run` with a wrapper that skips our patch names,
   call `prepare(abs_tree, True)`, then `git add -A && git write-tree`.
3. For each of our patches in order: `git apply --binary --3way --exclude='core/ui/lang/*' <patch>`, resolve,
   build what it touches, `git add -A`, record `git write-tree`.
4. Catalog steps (`i18n-catalogs`, and the patches after it, which carry their own strings): `i18n.py --sync`, then
   fill empty `msgstr` from the previous final tree by `(msgctxt, msgid)` with `i18n.read_po`, then sync again. Take a
   string from the tree where it last existed (a later patch may have replaced it).
5. Regenerate every patch as `git diff --binary <tree before> <tree after> -- . ':(exclude)core/dstar'`, except
   `pr1377-dm32-tx.patch`: it is a header and four sections (`=== Section N` lines), each the diff between its section
   trees. Rebuild it from the four section diffs and check that each section can still be dropped (`git apply
   --check` of the rest on the tree before it).
6. A fix that belongs in an earlier patch: change the blobs in each later tree through a temporary
   `GIT_INDEX_FILE` (`read-tree`, `hash-object -w`, `update-index --cacheinfo`, `write-tree`); a diff's context
   differs between trees.
7. Full clean `build_current.py`, the full host test list, CI.

On 2026-12-21 (fork 1d8c812, 9 new fork patches incl. its own WIRES-X engine): the trees were made a commit chain
instead (tag `fork-old`/`fork-new` the fork-only trees, branch `old-chain` one commit per patch, then `git rebase --onto
fork-new fork-old`), so conflicts resolve as ordinary merges; `.po` conflicts take HEAD and the catalogs are redone at
the end. Scripts (durable, `pr-work/refit-1d8c812/scripts/`): `catalogs.py` (patches before `i18n-catalogs` keep the
fork's catalogs; from it on: sync, fill by key and English from the fork's and the old chain's catalogs, sync),
`regen.py` (each patch as the diff of its tree and the one before; pr1377 section by section), `fixtrees.py` (one
literal change in every tree from a patch on), `ci_host.sh` (the CI host list). `build_current.py` needs
`build/current` at the pin: `git checkout -f --detach <pin>` there after working in it. A fork patch applied after our
series (`voice-mic-agc`) needs a fitted copy.

Conflicts met so far: the fork's M17 ECD original caller against our META re-read (merged in `call_lsf`); the fork's
Wires-X simulator hook and timers (ours replaces them); spare settings bytes the fork took (`p25_tx_offset_steps`);
the fork's Factory Classic test (builds with `CONFIG_YSF_WIRESX`, uses our Link screen); test target lists in
`tests/host/Makefile`. On 2026-12-06: the fork's new `settings_t` fields (`dstar_tx_eq`, `vfo_dmr_type`, digital
bass/treble) against `m17-ysf-interactive`'s Wires-X favorites (still in `settings_t` until `link-fusion` moves them to
0xD0F2: three pages in between); `home_flags` 0x08 taken by the black/orange theme (Units moved to 0x10); the fork's
new monitor loop calling `air_poll(sm)` (ours takes `now_ms`); the fork's `T_NXDN_CHMAP`/`SCR_NXDN_CHMAP` and
`CONFIG_DSTAR_TX_EQ` beside our tool and screen ids and `CONFIG_DSTAR_GPS`; the fork's D-STAR RX moved from Tools to
Quick tile 9, which is our Link tile on D-STAR (`caller-details` removes `QT_DSTAR_RX`; Caller details stays in Tools);
the fork's YSF VFO default now Wide (the simulator keeps it without `fit`/`RADIO_YSF_ON`, which `link-wiresx` backs
out); the fork's YSF channel header line on Home against our `vfo_word`; the fork's `rx_tune` full set-up on a split
channel against PR #1377's `dmr_r40` (both conditions kept). On 2026-12-12: the fork's late patches (applied in `main()`) had to move
below ours; key ids (the fork's `KEYFN_BCAST_FM` 26, so Link 27 and Timeslot 28); `home_flags` 0x10 taken by the
fork's green theme (Units moved to 0x20); the fork's Wires-X reply path (ours kept, its receiver fixes kept); the
fork's YSF station record (its transmit kept, driven by our "Send in calls"; its own YSF row removed); the fork's
`draw_air_last_heard` (kept as the small-screen fallback beside our Recent); the fork's `cipher` call field (was
`des`); the fork's `dst_name` (set to "" for the modes with call signs, or Home crashes).

On 2026-12-15 (fork 11fd0ff, 36 commits past 8e31ba4; done as a merge into `research/network-link`, our files taken
from the uncommitted 8e31ba4 re-fit by a per-file three-way merge, base 8e31ba4): the series now goes after the fork's
`squelch-level-one`, before its sync, `pack_ui_assets.py` and `lossless-ui-decode`; the fork's catalogs are synced
first in `apply_branch_series()`. Conflicts: easy-controls' Quick title (`EASY_MENU_TITLE`) against our `vfo_word`;
fast-keys-home's "Prev zone/VFO" key default against `settings-keys`' `key_default_fn` (both kept: `key_default_vfo`);
my-radio-digital-identity's My radio rows and uiFlowTest defines beside ours; aprs-symbol-comment's APRS rows beside
SmartBeaconing's; the fork's `gps:on` sim token against our `gps:LAT,LON` (ours now leaves on/off to it); the fork's
zone/VFO stop checks before our `caller_checks()`. A key whose English a patch changes keeps the old translation in
`i18n.py --sync`: check for stale `msgstr` after each patch with catalogs (M17_ROW_ECHO, SET_LABEL_SEND_IN_DMR_CALLS).

On 2026-12-16 (fork e11171e, which merged several of our PRs): the per-patch `git apply --3way --exclude='core/ui/lang/*'`
loop, with `i18n.py --sync` after each patch and every catalog entry the patch had added or changed taken from the old
tree after it (by key and English), was enough; then each patch whose original no longer gives its tree byte for byte
was regenerated. A fork patch that is one of ours merged (`afsk-twist`) leaves our series; a fork overlay with the same
name as ours (`caller-details`) makes ours `*-series`. The editor's patches were re-fitted as a commit chain in a
scratch clone of the pinned editor (cherry-pick of ours onto the fork's merged `networks` and `channel-tabs`). Conflicts:
the fork's MGRS position format against Units (`ui_svc.h`) and against settings-keys' 17-settings.md rows; the
positionFormat key (0xD961) now goes to 4.
