<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# State (as of 2026-12-05)

## Branches and builds

| Item | Value |
|---|---|
| Working branch | `research/network-link-upstream-f72c12b`, pushed to `jeffgus` and fast-forwarded into `research/network-link` |
| Last commits | `0090133` PR #977 review, `cfe4ac1` Caller details, `2d1fe37` merge of fork `f72c12b`, `be1f237` Units |
| Fork base | origin/main `f72c12b` (35 commits merged 2026-12-03). The fork still pins RadioFoundry `e89121e9`, 197 commits behind RadioFoundry main |
| Final patched tree | `a419774d5a898660d057b65b0741f80ce5f59dc2` (clean `tools/build_current.py` reproduces it) |
| Tree after each patch | fork only `f76ce01c`, link-wiresx `7bf49b8d`, m17-ysf-interactive `22c3d50c`, dmr-networks `d8c7f7cf`, link-fusion `f44ab3f8`, link-p25-nxdn `8243c000`, link-dstar `0c710d67`, sim-live `970e4f74`, channel-network `09f0d49d`, network-fixes `3242c27f`, call-position `6c8d4da6`, p25-position `c4ff97f3`, p25-alias `713f77c7`, upstream-refit `867c596a`, i18n-catalogs `6546483b`, repeater-list `b7b9b060`, units-setting `a22913c6`, caller-details `2f6454aa`, p25-alias-tx `e443dd30`, network-bugfixes `a419774d`. A new patch's baseline is the last of these |
| Image | 860,584 B text, 728 B data, 198,896 B bss; UI task stack 160 B free (keep UI code stack-light) |
| CI | `.github/workflows/firmware.yml`, run by hand: `gh workflow run firmware.yml -R jeffgus/DM32-nxdn-p25 --ref research/network-link`. Publishes a pre-release and deploys the web simulator to GitHub Pages |
| Simulator | https://jeffgus.github.io/DM32-nxdn-p25/ (setups include repeaters near Boston, repeaters in miles, Caller details) |

## Our patches, in order (applied after all of the fork's)

`link-wiresx`, `m17-ysf-interactive`, `dmr-networks`, `link-fusion`, `link-p25-nxdn`, `link-dstar`, `sim-live`,
`channel-network`, `network-fixes`, `call-position`, `p25-position`, `p25-alias`, `upstream-refit`,
`i18n-catalogs`, `repeater-list`, `units-setting`, `caller-details`, `p25-alias-tx`, `network-bugfixes`. What each adds:
[features.md](features.md).

## Open work

| Task | State |
|---|---|
| P25 Soft ID transmit | Built and host tested (`p25-alias-tx.patch`). The on-air test uses RadioFoundry main plus Soft ID only (branch `feat/p25-soft-id` in `../RadioFoundry`, commit 86388380, `CONFIG_P25_SOFT_ID`); then a PR there. See [p25-soft-id.md](p25-soft-id.md) |
| Network fixes (GitHub issues #1, #2 on jeffgus/DM32-nxdn-p25, from a tester) | `network-bugfixes.patch`, verified twice by network-logic-verifier. Follow-ups wanted by the owner: queue the binding before the channel write (failure race); a first list line with a trailing tab dropped silently; the DMR VFO keeps the last bound channel's network state (`dmr_load_channel` returns before `net_load`); Wires-X favorites/names back-to-back write |
| RadioFoundry PR #1377 port | The owner wants it carried as a patch with the follow-ups above. It does not fix YSF deviation (see below) |
| YSF transmit vs a real Yaesu | `tools/ysf_sniff` comparison ([../ysf-capture.md](../ysf-capture.md)): the fork sends DN/V-D1 in Narrow (half a Yaesu's deviation) by design; also call mode, 10-character source, key-up length, clipped tail. Waiting for the owner's choices |
| RadioFoundry PR 1: Units setting | Committed on local branch `settings-units` (`2d6adedd`, on RadioFoundry main `a8941a69`) in the sibling `../RadioFoundry` checkout. Stored as `settings_t.pos_format` bit 7. `tools/ci.sh` fails twice: the MD-UV380 maximal build overflows flash by 460 B (main has only 184 B free; the owner or maintainers decide how to make room), and `gfxFbEdgeTest` needs libasan, which isn't installed here. All other checks pass. zh "Imperial" is 美制 because the font lacks 英. Nothing pushed; the owner sees the PR text before anything is opened. See [upstream-radiofoundry.md](upstream-radiofoundry.md) |
| Watch RadioFoundry PR #1377 (DM-32UV digital TX signal fixes) | Check three times a day until 2026-12-16 or until it merges; report changes. Applies cleanly to the HRC7000 driver, conflicts in `radio_dm32.c` and the FD6818 files |
| Caller details from Recent | Idea, not started: OK on a Recent entry opens Caller details for that caller (needs per-entry storage; RAM is tight) |
| P25 doc cleanup | Done with `p25-alias-tx`. The README's stored-contact claim was true (the code looks P25 IDs up in the contacts); the spec, user guide and `p25-in-call-data.md` that denied it were fixed |

## Reminders for the owner

- **Ask for the models and firmware versions of the two Motorola HTs** that showed each other's Soft ID on direct
  simplex. Record models and firmware only (no IDs or call signs) in `docs/p25-in-call-data.md` 3.1 (the
  paragraph "A receiving radio shows it" has a placeholder for them).
- The owner has a DM-32UV since 2026-12-05 and flashes test images (kept in `../firmware-builds/`, outside the repo).

## Known harmless warnings

`p25_engine.c:167` missing initializer (fork); the `_open` link warning from the fork's `codec2.c` `fopen`;
`radioCoreTest` `scan_holds_on`. `uiSim --layout` reports about 50 problems, all in the fork's emergency, RSSI graph
and settings screens.
