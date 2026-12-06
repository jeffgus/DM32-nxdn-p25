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
