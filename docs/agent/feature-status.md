<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Our features against the fork: what it has, what it lacks, what is in flight

| Item | Value |
|---|---|
| Branch | `research/network-link-upstream-e11171e` at `158d132`, plus `ui-bubble-lists.patch` (uncommitted, owner to review) |
| Series base | fork (`origin`, donttellmeimcute/DM32-nxdn-p25) main `e11171e`. Fork main has since moved to `c0c3879` (`f4efc17` receive-only ACARS/VDL2/POCSAG for its Phase 2 build, then a flasher language pin); not merged here |
| Written | 2026-12-16, replacing a report lost in a crash |
| PR states | `gh pr list -R donttellmeimcute/DM32-nxdn-p25 --author jeffgus --state all`, fetched 2026-12-16 after the fork's 18:5x UTC merges and closes |
| Sizes | Measured 2026-12-16 at `158d132`: release-config LTO builds before the fork's pack/lossless steps, each patch's flash/RAM over the tree before it (incremental). Not re-measured for this file; one spot check, below |

**Update this file whenever a fork PR changes state** (merged, closed, opened), when a patch joins or leaves the
series, and after a re-fit. The patch order and what each patch does are in [features.md](features.md) and
[state.md](state.md); the wave plan is `research/pr-texts/split-plan.md` in the main checkout.

Spot check (cheap, no rebuild): the existing `build/current` image, built 2026-12-16 11:50 after
`ui-bubble-lists.patch`, is text 887,976 + data 748 = 888,724 of 901,120 B (12,396 B left). That is +904 B over
state.md's 887,820 B without bubble lists; the +888 below was measured on an earlier version of the patch.

Whole series: **+52,172 B** of flash over the fork-only build.

Since 2026-12-16 (`research/tle-fit`): fork PR #510 (by ea1nk, open, not merged) is carried ahead of the fork's merge
(`start-identity-stack`, `gps-integer-math`, `div64`, applied as the PR wires them, after `squelch-level-one` and
before our series) and `repeater-list-series` searches with int32: the release image is **878,172 B** (22,948 B left;
888,724 B before, −10,552 B), RAM unchanged, start task 124 B free (was 68), UI 44 B. The per-patch sizes below were
measured without #510. The satellite TLE store (the fork's, about 30.4 KB) is on hold: with it the image overflows by
7,512 B.

## A. Features the fork does not have at all

| Feature (what the user gets) | Our patch(es) | Flash / RAM | Fork PR | Tests | Depends on | Standalone overlay or default patch? |
|---|---|---|---|---|---|---|
| Wires-X node control from the common Link screen; favorite rooms | `link-wiresx`, `link-fusion` | +1,916 / +1,000; +1,200 / +64 (off switch YSF_WIRESX −6,532) | #439 closed (bundled with M17 gateway and Parrot) | ysfWiresxTest, ysfEngineTest, airSoftmodemTest, radioCoreTest, uiFlowTest | Link screen (`dmr-networks`); replaces the fork's own Wires-X screen and reply path | Possible on the `networks` overlay; wave 3, ask the author first (it replaces his screen) |
| M17 gateway on Link (ECHO, INFO, UNLINK, link a reflector), M17 Quick CAN/destination, META text/GNSS/ECD, our position sent; YSF Quick data | `m17-ysf-interactive` | +6,332 / +888 | #439 closed | m17Test, ysfGpsTest, ysfWiresxTest, radioCoreTest, uiFlowTest | Link screen | Yes, on `networks`; wave 3 |
| Parrot (echo test) on every mode's Link | `parrot-recent` (Parrot half) | +880 for the whole patch (with Recent) | #439 closed | radioCoreTest, uiFlowTest, netWriteTest | Link screen; `link-wiresx` for YSF's row | Yes, on `networks`: wave 2 #9 (DMR/D-STAR/P25/NXDN only) |
| Recent on every digital mode, own transmissions included | `parrot-recent` (Recent half) | in the +880 above | #515 open (separate implementation, see E) | radioCoreTest, uiFlowTest | none in #515 | Done as a default-on patch in #515 |
| 96 radio-wide settings as codeplug keys 0xD900-0xD9FF | `settings-keys` | +5,824 / +416 | #455 closed | radioKeysTest, radioCoreTest, uiFlowTest, netWriteTest | `networks` in the #455 form | Overlay possible but the largest; wave 3, ask first |
| D-STAR TX tone key's fourth value (0 Treble ... 3 Normal) | `dstar-tone-key` | −4 | never sent | (key table only) | `settings-keys`; the fork's own `dstar-voice-tone` | Only with settings-keys |
| SmartBeaconing with Kenwood's seven settings and defaults | `smartbeaconing` | +1,708 | #409 closed (no comment), #483 closed | aprsTest, aprsRadioTest, radioKeysTest, uiFlowTest | `settings-keys` for its key (0xD970) | Wave 3: rework as firmware standalone, then the editor |
| D-STAR call routing: one call list (kind 3 "calls") for every D-STAR channel | `dstar-calls` | +1,580 | never sent | radioCoreTest, uiFlowTest, netWriteTest | networks, `link-dstar`, `parrot-recent` | Wave 3; needs networks merged |
| A talkgroup's timeslot in lists (`columns.slot`) | `tg-slot` | 0 (loader only, `net_write.py`) | never sent | netWriteTest | networks loader | Yes, small; not planned yet |
| Line-by-line import log for lists | `list-import-log` | 0 (loader only) | was inside #451 (closed) | netWriteTest | networks loader | Yes: wave 2 #7 (`net_write.py` only) |
| Live UI simulator (`uiSim --live`, `tools/ui_live.py` window) | `sim-live` | 0 (host only) | #516 open | (is a host tool) | none | Yes, #516 |
| Bubble UI for lists with a body or header (Link, Repeaters, Find, message view, Roaming) | `ui-bubble-lists` (uncommitted) | +888 (spot check +904) | #514 open | uiFlowTest | the fork's Bubble UI | Yes, #514 |
| More start-task stack (and UI task, heap) for LTO builds | `lto-stacks` | RAM: UI task +32 words, start task +16, heap as much more | #512 open | stack check in the build | fork's LTO | Yes, #512 |
| RadioFoundry PR #1377 DM-32UV TX signal fixes (four deletable sections) | `pr1377-dm32-tx` | +192 / +8 | never sent to the fork | fd6818Test, hrc7000DmrTest | none | Belongs upstream in RadioFoundry, not the fork |

Off-switch savings measured on our image (what each CONFIG costs, everything it carries):

| Off | Saves |
|---|---|
| CONFIG_DMR_NETWORKS | −14,556 |
| CONFIG_REPEATER_LIST | −8,992 |
| CONFIG_YSF_WIRESX | −6,532 |
| CONFIG_DSTAR_GPS | −1,340 |
| CONFIG_P25_ALIAS | −1,172 |
| CONFIG_P25_GPS | −384 |

## B. Features the fork has as opt-in `--extension` overlays (our PRs, merged), built into ours

The fork builds one overlay family at a time (caller, networks/repeaters, units: `build_current.py` refuses two);
its release images include none of them. Ours builds them all in, from our own `-series` versions, and rejects
those `--extension` names ("this branch builds it in already"); only `saver` is the fork's own.

| Feature | Our patch(es) | Flash / RAM | Fork overlay, PR | Tests |
|---|---|---|---|---|
| Networks: repeaters and hotspots on a network, directories, Link/unlink/status on DMR, P25, NXDN and D-STAR; channel editor Network row, hotspot prefix width, NXDN caller names, XLX over DMR import, refusals | `dmr-networks`, `link-p25-nxdn`, `link-dstar`, `channel-network`, `network-fixes`, `network-bugfixes`, `network-followups`, `network-mode-guard`, `hotspot-prefix`, `nxdn-ids`, `xlx-dmr`, `net-cmd-refusal` (+116) | about 14.5 KB together (DMR_NETWORKS off saves −14,556) | `--extension networks` = `repeater-networks.patch`, #426 merged; build fix #454 merged | netCfgTest, netWriteTest, radioCoreTest, uiFlowTest, keyassignTest |
| Tools > Repeaters: repeater list, nearby/search, Try, Add | `repeater-list-series` | +9,996 / +904 (before the int32 search of 2026-12-16, which saves its share of libgcc's int64/float code) | `--extension repeaters` = `repeater-list.patch`, #427 merged | rptListTest, netWriteTest, radioCoreTest, uiFlowTest |
| Settings > Display > Units (miles, mph, feet) | `units-setting-series` | +920 / +8 | `--extension units` = `units-setting.patch`, #408 merged | gfxTest, uiFlowTest |
| Caller position, range, speed, course, altitude on Home (YSF, M17, D-STAR, P25) | `call-position`, `p25-position` | +1,716 / +40; +480 / +8 | caller family: #410 (P25), #419 (D-STAR), #421 (YSF), #423 (M17) merged; their build fix #472 merged | ysfGpsTest, p25Test, radioCoreTest, uiFlowTest |
| P25 Soft ID: caller name from low speed data, our name sent | `p25-alias`, `p25-alias-tx` | +660 / +48; +348 / +8 | caller family: #411, #412 merged | p25Test, radioCoreTest, uiFlowTest |
| Tools > Caller details: last station heard, any mode | `caller-details-series` | +1,712 / +96 | `--extension caller-details` = `caller-details.patch`, #440 merged | uiFlowTest |

## C. Codeplug editor features not in the fork

Editor patches are in `integration/cps/`, applied by `tools/package_cps.py` after the fork's `networks` and
`channel-tabs`. Lines are the patch files' lines.

| Feature | Patch | Lines | Fork PR | Tests | Depends on |
|---|---|---|---|---|---|
| Talkgroup and reflector directories, with import log | `directories` | 2,473 | #451 closed | netdir.test.mjs | fork's `networks.patch` (#450) |
| NXDN ID list (caller names for NXDN; ID databases tab) | inside `directories` | (in the 2,473) | #452 closed (+4,450 lines, 7 files); wave 2 #6 in preparation | netdir.test.mjs | networks; firmware `nxdn-ids` (in the fork's networks overlay) |
| Settings area for the radio-wide settings | `settings-editor` | 1,570 | #456 closed | settings-keys.test.mjs | firmware `settings-keys` |
| One-click BrandMeister and TGIF lists, RadioID `nxdn.csv` download | `lists` | 316 | never sent | bundled-lists.test.mjs | `directories` |
| D-STAR call list | `dstar-calls` | 249 | never sent | dstar-calls.test.mjs | `directories`, firmware `dstar-calls` |
| APRS symbol picker (146 symbols) | `aprs-symbols` | 2,120 | never sent | aprs-symbols.test.mjs | `settings-editor` (Settings > APRS details) |
| SmartBeaconing settings | `aprs-smart` | 135 | #484 closed | settings-keys.test.mjs | `settings-editor`, firmware `smartbeaconing` |
| Repeater list into the radio (Icom list, common CSV) | `repeater-list` | 2,507 | #497 closed | rptlist.test.mjs | firmware repeater list |
| Reflector lists (D-STAR, XLX, YSF, M17, P25, NXDN) | `reflector-lists` | 1,770 | never sent (branch `pr/cps-reflector-lists` not opened) | reflists.test.mjs | `directories` (wave 2 #8) |
| De-branding (inert support.js, no supporter list or counter, Tux images) | `package_cps.py` steps | n/a | ours only | package step | none |

## D. Ours that the fork now has, and what our series does about it

| Item | Fork has it since | Our series |
|---|---|---|
| `afsk-twist` (APRS AFSK tone balance) | #333 merged, dropped by the merge; restored by #441, merged; applied in the fork's `prepare()` | Dropped from our series in the e11171e re-fit (`test_build_current.py` checks it is not applied twice) |
| Editor `networks.patch`, `channel-tabs.patch` | #450, #453 merged (same code, the fork's copyright line) | Replaced by the fork's files; our editor patches re-fitted after them |
| `registry-make-env` (caller GPS extensions build) | #472 merged; applied by the fork's `prepare()` | Not carried by us |
| Overlay build fix | #454 merged | Not needed by us (we build the `-series` versions) |
| Caller details | #440 merged as `caller-details.patch` overlay | Kept built in as `caller-details-series`, since the fork's overlay is not in its release |
| Networks, repeater list, units, caller positions, P25 Soft ID | merged as overlays (section B) | Kept built in as our own patches / `-series` versions |
| D-STAR muffled TX fix | the fork's `dstar-voice-tone` since de87681, ported from our b50da3a8 | Ours keeps only `dstar-tone-key` (the fourth value of key 0xD941) |
| D-STAR transmit update (GMSK, RF-B, late header, suffix) | the fork's own patches | Our D-STAR edits on top are `dstar-series` (+56 / +24) |

## E. Open PRs in flight

Each wave-1 PR is a standalone branch off fork main `f4efc17` (no stacks), a separate implementation from our series'
patch where the two differ. States from `gh pr list`, 2026-12-16.

| PR | Branch | State | Diff | Notes |
|---|---|---|---|---|
| #512 More start-task stack for LTO builds | `pr/lto-stacks` | open | 2 files, +27 | `dm32-lto-start-stack.patch`; ours is `lto-stacks`. Separate from the fork's #510 (ea1nk), which saves start-task stack use rather than sizing the stack: both can merge |
| #513 Docs: codeplug keys 0x000A, 0x000B, 0x1E00, 0x1F00 | `pr/dstar-suffix-key-doc` | open | 2 files, +25 | `codeplug-key-docs.patch`; ours is `dstar-suffix-key-doc` |
| #514 Bubble UI: lists with a body or header as bubbles | `pr/ui-bubble-lists` | open | 2 files, +351 | same feature as our uncommitted `ui-bubble-lists` |
| #515 Recent on every digital mode, own calls included | `pr/recent-all-modes` | open | 2 files, +640 | `recent-all-modes.patch`, `CONFIG_RECENT_ALL_MODES` default on, no networks needed; ours is the Recent half of `parrot-recent`. Flash 0 to +728 B per image, RAM 0 to −56 B |
| #516 Live UI simulator | `pr/sim-live` | open | 5 files, +321 | `sim-live.patch` + `tools/ui_live.py` |
| Wave 2 #6: editor NXDN IDs only (replaces #452) | `pr/cps-nxdn-ids-only` | in preparation, not opened | branch at fork `c0c3879`, no commits yet | Body to note: fewer lines than #452 and more focused. Opening needs the owner's go-ahead |

Wave 2 after #6, not started: #7 list import log (`net_write.py` only), #8 editor directories (split of #451 if over
1,500 lines), #9 Parrot on the networks overlay's Link. Wave 3 only if the author wants them (see the plan).

## E2. Others' fork PRs we carry ahead of the fork's merge

| PR | Author | State | Our copy | Notes |
|---|---|---|---|---|
| #510 Free 10.2 KB of flash: GPS in integers, one 64-bit division, start-up stack | ea1nk | open (head 7421f66e) | `start-identity-stack.patch`, `gps-integer-math.patch`, `div64.patch`, `experimental/sonde/imet.h`, byte for byte the PR's; the same three `run()` lines after `squelch-level-one` | On our image −4.6 KB (integer GPS/iMet), −2.8 KB (division), +32 B (start stack; 56 B more start stack free). Carried since 2026-12-16 for the flash (owner's choice); when the fork merges it unchanged, nothing to re-fit |

## F. Stays ours only

| Item | Why |
|---|---|
| `keyfn-migrate` (+36) | Reads key layout 2 from our earlier releases; the fork never had it |
| `upstream-refit` (+580), `i18n-catalogs` (+1,800), `dstar-series` glue | Re-fit glue and our strings' translations |
| Editor de-branding in `package_cps.py` | For our web flasher fork only |
| `tools/reflectors.py` | Sources state no reuse terms; output not shipped |
| PC tools zip (`tools/package_pctools.py`) | Our release asset |
| `pr1377-dm32-tx` | RadioFoundry's PR #1377; belongs upstream, not in a fork PR |
