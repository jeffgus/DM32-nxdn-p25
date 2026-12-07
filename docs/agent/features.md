<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# What this branch adds, and the owner's design rules

## Design rules from the owner

- **One setting across modes.** A setting that exists per mode becomes one setting for every mode (Send in calls
  covers DMR, YSF, M17, D-STAR and P25). Send the most location detail each mode carries (course, speed, altitude).
- **The repeater list is not programming.** It is its own Tools item: find repeaters by GPS or text, try (key) one,
  then add it to the channels.
- **Screens are mode-independent where the data allows** (Caller details replaced the D-STAR-only D-STAR RX).
- Usability first; the hotspot and M17 are low priority and are the first to go when flash or RAM is short.

## The patches

| Patch | What it adds |
|---|---|
| `link-wiresx`, `link-fusion` | Wires-X node control behind the common Link screen; favorite rooms in keyed record 0xD0F2. Replaces the fork's own Wires-X screen and sim hook |
| `m17-ysf-interactive` | M17 Quick CAN/destination, gateway commands (ECHO, INFO, UNLINK, link a reflector), META text/GNSS/ECD read and our position sent; YSF Quick data |
| `dmr-networks` | DMR repeaters on a network (BrandMeister, TGIF and others): network definitions, talkgroup directories, link/unlink/status. Design in `docs/network-link-spec.md` |
| `link-p25-nxdn`, `link-dstar` | The same Link screen for P25 and NXDN reflectors and D-STAR (`radio_dstar_set_tx_repeater`) |
| `sim-live` | `uiSim --live`, `--list KIND=FILE`, `uiSimAll` (host only; `tools/ui_live.py` is its window) |
| `channel-network`, `network-fixes` | The channel editor's Network row; networks offered by mode; loader fixes |
| `call-position`, `p25-position` | A caller's position, range, speed, course and altitude on Home for YSF, M17, D-STAR and P25 (MFID 0x90 LCF 0x06) |
| `p25-alias` | The P25 caller name from the low speed data (Soft ID), `CONFIG_P25_ALIAS`. See [p25-soft-id.md](p25-soft-id.md) |
| `upstream-refit` | Fixes the re-fit needed (key function numbers 23 Link, 24 Timeslot; Classic test via Link) |
| `i18n-catalogs` | Every string of the patches above, translated (es, fr, it, zh) |
| `repeater-list` | Tools > Repeaters (`CONFIG_REPEATER_LIST`): the RLst file, nearby and searched repeaters, Try and Add. Format `docs/repeater-list-spec.md`, sources `docs/repeater-sources.md`, tools `tools/repeaters/` |
| `units-setting` | Settings > Display > Units: metric or imperial for every distance, speed and altitude (`fmt.c`: `sb_distance`, `sb_speed`, `sb_altitude`, `fmt_radius_m`) |
| `caller-details` | Tools > Caller details (`ui_caller.c`): the last station heard in any mode, with its text, position, distance and movement |
| `p25-alias-tx` | P25 Soft ID: a name from one RS-checked copy (1.08 s), and our radio name sent in the LDUs' low speed data on a stored P25 channel whose **Talker alias** row is on (the record's TS1 talker alias bit; off by default, never encrypted). Fixes the `CONFIG_P25_ALIAS=n` build (`ui_caller.c`). See [p25-soft-id.md](p25-soft-id.md) |
| `network-bugfixes` | Fixes from tester reports (issues #1, #2): the channel editor's network binding waits for its channel's write (one storage job at a time) and is dropped if that write fails; stored P25/NXDN channels get Link and the directory, also in the radio core; a changed binding of the channel in use is taken once (`net_seen`); Copy here never copies a binding; `net_write.py` keeps one list separator per file and warns about lines it leaves out |
| `network-followups` | The verifier's follow-ups to `network-bugfixes`: the editor hands the binding over before it posts the channel's write (`ui_svc_net_bind` no longer posts; the poll does), so a channel job that fails before the editor's call returns still drops it; `net_write.py` ignores whitespace at a line's ends when it picks the separator and warns about every line of data it leaves out (`unread`: no separator, a bad or out-of-range number); the DMR VFO ends a channel's network state (`net_load` from `dmr_load_channel`'s VFO branch; the UI's Link tile and slot lock check `vfo` too); the Wires-X favorites and their names are written by one storage job posted once the slot is free (`ui_svc_wx_poll`) |
| `pr1377-dm32-tx` | RadioFoundry PR #1377 (MIT, open upstream): four sections, one per PR commit, any one deletable. 1 `e3c1caba` modem DAC_CONTROL 0x80000000 (every mode); 2 `db694c8c` LNA off between DMR bursts unless the transmission listens; 3 `7fea3a2a` FD6818 0x40 TX word at key-up (set-up A); 4 `f9e48644` 0x50 TX audio muted through the transmission (set-up A). Fitted to the fork's key-up (no #1049). Sections 3 and 4 also reach P25, NXDN, YSF, M17 and D-STAR (the PR says they don't): the radio core runs the board in DMR mode for every HR_C7000 air mode, which keys through `tx()`'s DMR branch. Section 2 touches them only at their one burst's end |
| `network-mode-guard` | The radio core clears the DMR network state (`net_on`, `net_seen`, the directory names, the view's `net`, `net_link`, `net_tg`) when it tunes a channel or VFO in any mode but DMR, or a DMR channel parked in FM (`net_off` from `tune`; DMR keeps `net_load` from `dmr_load_channel`), so an FM channel or VFO after a bound DMR channel is on no network (`dmr-networks.md` 1.2). `net_cmd_start` keys only on a DMR channel (not the VFO) with the stack running and a live binding: a command request queued before a change keys nothing. P25 and NXDN network state is not touched: their Link is the UI's and `air_net_cmd_start` already refuses outside a conventional P25/NXDN channel |
| `hotspot-prefix` | The channel editor's **Width** row (digits after the prefix, 1 to 7, shown with a prefix; 6 for a new one; written with the binding: `net_bind_set` takes the width, 1-7 written, anything else keeps the stored one) and a read-only **Sends** line on a direct network (the default talkgroup, or the contact's, as it goes out with the prefix; "Too long" when it can't be sent). Another network or a mode step resets the width to 6; a width step keeps the default. `net_write.py --from-dmrgateway FILE [--definitions DEFS] [--channel-template T] [-o OUT]`: `[[repeater]]` tables to review from a Pi-Star DMRGateway file (prefix and width from `TGRewrite` range rules; known hosts BrandMeister, TGIF, SystemX, FreeDMR; never reads Password/Options; never touches the radio) |
| `nxdn-ids` | NXDN unit IDs are 16-bit and numbered apart from DMR: `find_name_text_in` (radio_sm.c) names an NXDN caller from contacts then the directory tagged `NXDNID` (spec dmr-networks.md 4.1), never `dmr_iddb_lookup`; the lookup cache carries an nxdn flag. `net_write.py` `nxdn_ids = "nxdn.csv"` builds it from radioid.net's CSV (call sign + first name); unknown top-level keys and the tag NXDNID on a network are refused |
| `settings-keys` | 96 radio-wide settings as codeplug keys 0xD900-0xD9FF (this branch's range; contract `docs/plans/settings-keys.json`, spec `docs/spec/settings-keys.md`): tables `radio_set_rows`/`radio_map_rows` (radio core), `ui_key_rows` (UI), records; one sync `ui_svc_setkeys_sync` on the housekeeping task writes a key for any change on the radio and applies keys when the codeplug serial moves. Settings fixes: Send position and Voice prompts removed; unbuilt rows hidden; one Talk permit list; Reply window's Codeplug hang time; a VOX row; SK1/SK2 Default spelled out; label renames in 5 languages. net_write.py reads list files with utf-8-sig |
| `integration/cps/networks.patch` (web editor, not firmware) | The packaged codeplug editor's channel networks: `static/js/codeplug/networks.js` (definition and binding records 0xD100+n, 0xD400+ch-1, byte for byte as `net_write.py`; unedited codeplugs round-trip; stale bindings and the state record 0xD0F0 kept; a renamed channel's binding follows it, a deleted channel's is removed), `netimport.js` (TOML definitions file and DMRGateway import, the loader's rules), `editor/networksview.js` (Networks tab and form, channel columns and form rows, Sends). Tests `tests/networks.test.mjs`, run by `tools/package_cps.py`. Directories (names) are not written by the editor. `package_cps.py` also strips the original site's donation links and counters from the zip |
| `integration/cps/channel-tabs.patch` (web editor) | The Channels table's mode tabs (`editor/channeltabs.js`): All (number, name, mode, RX/TX, network; the only place to move, insert, paste or renumber) and DMR, P25, NXDN, YSF, M17, D-STAR, FM (Other when a channel is AM, Tier III or dPMR), each the channels of that mode with the mode's own columns from its module's fields; Add on a mode tab makes a channel of that mode; Show in All. Adds P25 Send my name (Soft ID: the talker alias TS1 text bit) and NXDN Type-C trunking (byte 5 bits 0-1: off, the channel's group, every group) to the form and the tabs. Test `tests/channel-tabs.test.mjs`. Owner's design 2026-12-06 |
| `integration/cps/lists.patch` (web editor) | One-click BrandMeister and TGIF talkgroup lists (`codeplug/bundled.js`; the files from `docs/data/dmr` packaged into `static/js/codeplug/lists/` by `package_cps.py`), adding the network (BM: disconnect 4000, echo 9990; TGIF) when none has the tag; RadioID's `nxdn.csv` downloaded (`RadioIdApi.text`: direct, else the public CORS proxies the DMR source uses). Monthly refresh: `tools/refresh_tglists.py` + `.github/workflows/talkgroups.yml` (commits, then starts the Firmware workflow). Test `tests/bundled-lists.test.mjs` |
| `tools/package_pctools.py` (release asset) | `dm32-pc-tools.zip` in every release: `net_write.py` and the helpers it imports from the built tree (`cps_fast`, `cps_client`, `rfoundry_debug`, `stub/stubtool`+`f4stub`, RadioFoundry's `tools/rfoundry` package, MIT), `tools/repeaters/`, `docs/data` lists, an example `my-networks.toml` and a README. Its self-test unpacks the zip and runs the tools from it (build, `--help`, `rptlist.py show`, helper imports). Added after a user could not find `net_write.py`: it exists only in the built tree |

## Repeater list

- RLst v1: 64-byte header, a band table per degree of latitude, 24-byte records (position, output frequency, split,
  base-40 call sign, mode bits, tone, colour code/NAC/CAN, flags, name index), a call sign index and a name pool.
- Stored in the top 128 KB of the 512 KB `NET_DIR` flash area; loaded with `tools/net_write.py repeaters FILE`.
- Importers: `tools/repeaters/icom.py` (Icom CSV/zip), `brandmeister.py` (the public `/v2/device` API),
  `repeaterbook.py` (exports only: RepeaterBook data is for personal use, the tools never download it).
  RepeaterBook Connect (paid, Android) is noted as a possible companion-app path.
- Try tunes the VFO for now (`radio_req_try`) and keeps the VFO settings aside; Add writes a channel into the current
  zone. Sample data: `docs/data/repeaters/sample.csv` (Q-prefix calls around Boston).

## Caller details

Updated every UI tick from the radio view (`ui_caller_update`); the same station again (mode plus unit ID, or mode
plus call sign) keeps what it sent, another starts afresh. Rows show only what was sent. D-STAR's retained
`radio_dstar_received` record is merged in when drawn. The hub's "Last caller" entry is a different thing (DMR call
back actions) and was left alone.
