<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# State (as of 2026-12-06)

## Branches and builds

| Item | Value |
|---|---|
| Working branch | `research/network-link-upstream-46a4e9c`: an uncommitted merge of the fork's `46a4e9c` with the series re-fitted (not committed or pushed). The last pushed one is `research/network-link-upstream-f72c12b` (fast-forwarded into `research/network-link`) |
| Last commits | `0090133` PR #977 review, `cfe4ac1` Caller details, `2d1fe37` merge of fork `f72c12b`, `be1f237` Units |
| Fork base | origin/main `46a4e9c` (34 commits merged 2026-12-06; before that `f72c12b`, 2026-12-03). The fork still pins RadioFoundry `e89121e9`, 197 commits behind RadioFoundry main |
| D-STAR sources | `src/dstar` now equals the fork's; this branch's D-STAR edits are `integration/current/dstar-series.patch`, applied after the fork's patches, before ours |
| Final patched tree | `cca7263afa419be2ef4618a363c75b3209eaecb2` after `hotspot-prefix` (clean `prepare()` reproduces it). Its first version was `727d3828`; the verifier then found Sends using 16777215 instead of the radio's 16776415, fixed with three importer warnings (BOM, prefix past the largest ID, channel name over 16). Before it, `6722b2b4` (`network-mode-guard` as changed after `ac8d241d`, its first version); before `network-mode-guard` it was `7b369d1f`; on fork `f72c12b` it was `223ed708` |
| Tree after each patch | fork only `1c904bab`, after dstar-series `263af853`, link-wiresx `b6ba92e8`, m17-ysf-interactive `6c0ec20e`, dmr-networks `f5390bed`, link-fusion `e8bbf5a6`, link-p25-nxdn `579547e0`, link-dstar `38370ec2`, sim-live `28f83781`, channel-network `df271c54`, network-fixes `cb22d649`, call-position `23495a70`, p25-position `8b49e871`, p25-alias `eb89be01`, upstream-refit `a2d15c13`, i18n-catalogs `aff88fb5`, repeater-list `1d950436`, units-setting `7c27f263`, caller-details `fd105a5d`, p25-alias-tx `fec80e8c`, network-bugfixes `4d912dc6`, network-followups `10c9dc1c`, pr1377-dm32-tx `7b369d1f` (its sections: 1 `57897493`, 2 `0949019a`, 3 `60d1f4e2`), network-mode-guard `6722b2b4` (first version `ac8d241d`), hotspot-prefix `cca7263a`. A new patch's baseline is the last of these |
| Image | After `hotspot-prefix`: 891,668 B text (first version 891,624), 740 B data, 201,408 B bss (the patch: +396 B text, no RAM; the changed guard +16 B). Before it: 891,212 B text, 740 B data, 201,408 B bss: flash 891,952 of 901,120 B (9.2 KB left), RAM 201,688 of 211,456 B. The fork alone: 845,028 B text, 197,940 B bss. UI task stack 136 B free, idle task 124 B (keep UI code stack-light). Built with zero new warnings; also with `CONFIG_DSTAR=n`, `CONFIG_DSTAR_TX_EQ=n`, `CONFIG_HOTSPOT=y`, `CONFIG_P25_ALIAS=n` and the Makefile defaults. Images: `../firmware-builds/fork-ours-cca7263a-fork46a4e9c_dm32{,_codec}.bin` (the guard alone: `fork-ours-ac8d241d-fork46a4e9c-guard_*`, first version; before it: `fork-ours-7b369d1f-fork46a4e9c_*`) |
| Web flasher and editor | Fork `jeffgus/dm32-web-cps-flasher` (clone `../dm32-web-cps-flasher`; `upstream` push disabled), live at https://jeffgus.github.io/dm32-web-cps-flasher/, English by default. Its Sync firmware workflow (every 30 min) installs the newest jeffgus/DM32-nxdn-p25 release, pre-releases included, then `tools/debrand.py` (no donation links or counters, fork notice, jeffgus links). The editor it serves is this repo's `tools/package_cps.py` output: editor work goes in `integration/cps/` (networks: `networks.patch`) |
| CI | `.github/workflows/firmware.yml`, run by hand: `gh workflow run firmware.yml -R jeffgus/DM32-nxdn-p25 --ref research/network-link`. Publishes a pre-release and deploys the web simulator to GitHub Pages |
| Simulator | https://jeffgus.github.io/DM32-nxdn-p25/ (setups include repeaters near Boston, repeaters in miles, Caller details) |

## Our patches, in order (applied after all of the fork's)

`link-wiresx`, `m17-ysf-interactive`, `dmr-networks`, `link-fusion`, `link-p25-nxdn`, `link-dstar`, `sim-live`,
`channel-network`, `network-fixes`, `call-position`, `p25-position`, `p25-alias`, `upstream-refit`,
`i18n-catalogs`, `repeater-list`, `units-setting`, `caller-details`, `p25-alias-tx`, `network-bugfixes`,
`network-followups`, `pr1377-dm32-tx`, `network-mode-guard`, `hotspot-prefix`. What each adds:
[features.md](features.md).

## Open work

| Task | State |
|---|---|
| Re-fit onto fork `46a4e9c` | Done and committed 2026-12-06. Choices to confirm with the owner: the fork moved D-STAR RX to Quick tile 9, which is our Link tile on D-STAR, so `caller-details` removes the fork's tile (`QT_DSTAR_RX`) and Caller details stays in Tools (after Trunk table); Units moved to `home_flags` 0x10 (the fork's black/orange theme took 0x08), so a radio set to imperial on one of our earlier images comes up metric with the black/orange theme after the update (set Units and the theme again). `build_current.py --no-dstar` does not apply our series (it did not before the re-fit either). The network-logic-verifier passed on the re-fitted tree (`7b369d1f`). It also found the fork's `CONFIG_CHANNEL_EDIT=n` build broken (`ui_app.c` calls `ui_channel_wants_star`, defined only with the channel editor; from the fork's `channel-privacy-keys.patch`): tell the fork's author |
| P25 Soft ID transmit | Built and host tested (`p25-alias-tx.patch`). The on-air test uses RadioFoundry main plus Soft ID only (branch `feat/p25-soft-id` in `../RadioFoundry`, commit 86388380, `CONFIG_P25_SOFT_ID`); then a PR there. See [p25-soft-id.md](p25-soft-id.md) |
| Network fixes (GitHub issues #1, #2 on jeffgus/DM32-nxdn-p25, from a tester) | `network-bugfixes.patch`, verified twice by network-logic-verifier. The four follow-ups are in `network-followups.patch` (verified, committed 2026-12-06) |
| Network mode guard | `network-mode-guard.patch`: a verifier's probe found a bound DMR channel's network state left on in the radio core after a change to an FM channel or the FM VFO, so a queued `RREQ_DMR_NET_CMD` keyed the FM transmitter until the time-out. Fixed, host tested (`radioCoreTest`), verified. Its first version (`ac8d241d`) dropped a command call asked in dual watch while the receiver was on the other channel; `for_selected()` now lists the network requests. Older, not fixed: in dual watch a talkgroup pick ends at the first hop to the other channel (`net_load` sees another channel number); spec 1.2 says a pick lasts while the channel is selected, so code or spec should change |
| Hotspot prefix | `hotspot-prefix.patch` (2026-12-06): the channel editor's Width row and Sends line; `net_write.py --from-dmrgateway`. Host tested (full CI list, netWriteTest, check-classic-ui, check-run, i18n), DM-32 image built (stack check passes, no new warnings), verified, committed. The import was run on the owner's real DMRGateway file (output not kept): BrandMeister no prefix, TGIF prefix 5 width 6. Left from the verifier, small: the loader takes `width = true` as 1 and `width = "4"` as 4; a default's "is not a DMR ID" error doesn't name the repeater |
| RadioFoundry PR #1377 port | `pr1377-dm32-tx.patch` (PR head f9e48644), four deletable sections, host tested, committed. Images to A/B on the air in `../firmware-builds/`: `fork-ours-223ed708-followups-1377_*` and `fork-ours-a1bfb9b3-followups_*` (without the PR). Sections 3 and 4 also reach P25, NXDN, YSF, M17, D-STAR here; section 2 keeps the LNA off after a burst in a CONFIG_HOTSPOT=y build (the hotspot stays keyed and doesn't ask to listen): see features.md. It does not fix YSF deviation (see below) |
| YSF transmit vs a real Yaesu | `tools/ysf_sniff` comparison ([../ysf-capture.md](../ysf-capture.md)): the fork sent DN/V-D1 in Narrow (half a Yaesu's deviation); since `46a4e9c` it sends normal (Wide) C4FM and derives a stored channel's deviation from its data type (`ysf-auto-channel-deviation`, `ysf-hotspot-deviation`, `ysf-hotspot-channel`; kept by our series), not yet checked on the air; also call mode, 10-character source, key-up length, clipped tail. Waiting for the owner's choices |
| RadioFoundry PR 1: Units setting | Committed on local branch `settings-units` (`2d6adedd`, on RadioFoundry main `a8941a69`) in the sibling `../RadioFoundry` checkout. Stored as `settings_t.pos_format` bit 7. `tools/ci.sh` fails twice: the MD-UV380 maximal build overflows flash by 460 B (main has only 184 B free; the owner or maintainers decide how to make room), and `gfxFbEdgeTest` needs libasan, which isn't installed here. All other checks pass. zh "Imperial" is 美制 because the font lacks 英. Nothing pushed; the owner sees the PR text before anything is opened. See [upstream-radiofoundry.md](upstream-radiofoundry.md) |
| Watch RadioFoundry PR #1377 (DM-32UV digital TX signal fixes) | Check three times a day until 2026-12-16 or until it merges; report changes. Applies cleanly to the HRC7000 driver, conflicts in `radio_dm32.c` and the FD6818 files |
| Web editor networks (`integration/cps/networks.patch`) | Verified by network-logic-verifier 2026-12-06: record bytes equal net_write.py's and the firmware reads them back; its 9 findings fixed with tests (stored states the radio allows are warnings; a write to a radio whose network numbers differ replaces the whole family; paste keeps the network link; short records as net_cfg.c reads them; a deleted channel's stale binding removed; import number/text rules as the loader). Left: a mode change keeps the binding (warned); listen-band DMR and trunked NXDN channels are offered networks; spec 2.2/2.3/6 should say a definition needs 18 octets, a binding 4, and which tag characters the loader takes; the directories (names) are not written by the editor |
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
