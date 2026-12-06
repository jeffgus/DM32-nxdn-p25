# Feature gaps by mode

Features of each digital mode that this firmware did not have when the list was made, numbered for reference, and
which of them have been added since.

**As of:** 2026-11-25, firmware built from RadioFoundry `e89121e9` plus `integration/current/*.patch`
(branch `research/network-link`, on the fork's `main` at `fc02ae9`), including `m17-ysf-interactive.patch`.

**Fork update of 2026-11-25:** the fork added D-STAR, DMR AES-128, P25 DES, an NXDN scrambler and NXDN trunked
receive, among others. Items those cover are marked "fork". Our two patches were re-fitted on top; the changes that
made are in the Completed section. Sizes and what fits together: [ram-report.md](ram-report.md).

**Status column:** "done" means written and host tested in `m17-ysf-interactive.patch`; nothing marked done has been
tried on the air. Blank means still a gap.

**Sources:** the spec tables in the built tree (`build/current/docs/spec/*.md`) and general knowledge of each
protocol. This is not a code audit. The "Basis" column says where each item comes from:

- **spec** — the tree's own spec lists it as not written or not done.
- **inferred** — the protocol has the feature and nothing in the specs or the code read so far implements it; not
  confirmed by a full search.

"Interactive" marks features where the radio talks to a node, reflector or other radios on the user's command,
rather than using fixed codeplug values.

## Completed

Seven of the 42 items are done, one is blocked, 34 are open. All seven are in
`integration/current/m17-ysf-interactive.patch`, built into the DM-32UV image
(`build/current/build/dm32/rfoundry_dm32.bin`, 804,432 bytes with the fork's additions and the hotspot off). They are host tested only: none has been tried on
the air or on a radio.

| # | Item | Done | How to use it | Left out |
|---|---|---|---|---|
| 12 | M17: CAN from the Quick menu | 2026-11-23 | On an M17 channel: Quick menu, tile 2 | |
| 11 | M17: reflector control | 2026-11-23 | Quick menu, tile 8: Destination, Call everyone, Echo test, Link reflector, Gateway info, Unlink. Link, Info and Unlink transmit by themselves, about a third of a second | Not tried against M17Gateway |
| 15 | M17: position in the META field | 2026-11-23 | Settings > Location > Send in calls. A caller's position shows on Home as distance and bearing | Our position is the one at PTT; it is not renewed during a transmission |
| 14 | M17: text in the META field | 2026-11-23 | A caller's text shows on Home ("N0CALL: text") | Receive only, and the first 26 characters. Sending text is not written |
| 6 | YSF: position sent | 2026-11-23 | Settings > Location > Send in calls, on a DN or V/D mode 1 channel | VW cannot carry it. The message names the radio as a Yaesu handheld (model code 0x28) |
| 7 | YSF: caller's position shown | 2026-11-23 | Home: "N0CALL > ALL 12.3 km NE", or coordinates when the radio has no position of its own | |
| 1 | YSF: Wires-X favourites | 2026-11-23 | Hold OK on a room in a room list to keep it or let it go; Wires-X, row 6 Favorites asks the node about the rooms kept | One list of 7 rooms, not a Yaesu's five categories. Bytes 5-9 of the request are a guess |

Done with them, though not items of this list:

- Home shows who is calling on a YSF or M17 channel (caller and destination; on M17 the reflector, as "via"). Before,
  it showed nothing about the caller.
- "Send in DMR calls" is now "Send in calls" and covers DMR, YSF and M17. It is off by default.
- Earlier, in `link-wiresx.patch` (named `ysf-wiresx.patch` until the fork added its own patch of that name): Wires-X node status, room list, search, connect by room or ID,
  and disconnect.

Changed by the re-fit on the fork's update (2026-11-25):

- Favorites are 7 rooms, not 8. Their ids are in a keyed codeplug record of their own (`0xD0F2`) since the re-fit of 2026-12-01: the fork filled the settings page they were in.
- In the YSF VFO, Wires-X is on Quick tile 9. The fork put the voice format on the VFO's tile 3. A stored channel
  keeps Wires-X on tile 3.
- The fork added its own caller line on Home for YSF (call sign only). Ours replaces it: caller, destination and
  range.

| # | Item | State | Why |
|---|---|---|---|
| 5 | YSF: GM (Group Monitor) | blocked | No description of its messages was found; YSFGateway and MMDVMHost do not implement it |

Checks run on the completed items:

| Check | Result |
|---|---|
| Protocol tests (`m17Test`, `ysfGpsTest`, `ysfWiresxTest`, `ysfEngineTest`) | pass |
| Radio core tests (`radioCoreTestM17`, `radioCoreTestYsf`, `radioCoreTestAirInterop`, and the DMR, P25 and NXDN builds) | pass |
| UI flows (`uiFlowTest`, `uiFlowTestM17`, `uiFlowTestNoColor`, `uiFlowTestMdc`) and the layout check | pass |
| Firmware image, with every switch on and with M17 and Wires-X off | builds without warnings; stack check passes |
| Host tests that failed before these changes (`aprsRadioTest`, `aprsRadioMdcTest`, `radioFeaturesTest`, `radioFeaturesTestNoDual`, `roamTest`) | still fail, with the same counts |
| On the air, against a Yaesu radio, a hotspot or a reflector | not done |

Screen renders: `build/m17-ysf-screens/` (not in the repository).

### Since then: the Link work (2026-11-26)

Not items of the list above, but they close gaps in it. All host tested only. Design and results:
[network-link-spec.md](network-link-spec.md) sections 0 and 11.3 to 11.5.

| Mode | Added | Patch |
|---|---|---|
| DMR | Repeaters on a network: talkgroups and reflectors by name from a directory, the node's commands sent by the radio, the Link screen | `dmr-networks.patch` |
| YSF | Wires-X on the common Link screen (tile 9), rooms kept by name without a transmission | `link-fusion.patch` |
| P25, NXDN | A hotspot's reflectors by name, Disconnect sent by the radio as silence | `link-p25-nxdn.patch` |
| D-STAR | Link, unlink and status commands; the gateway's 20-character answer decoded and shown; a reflector and module directory | `link-dstar.patch`, `src/dstar/dv_slow.c` |

### Position with voice (2026-11-28)

Which modes carry a caller's position, by which standard, and what is not built: [location-sharing.md](location-sharing.md).

| Mode | Added | Where |
|---|---|---|
| YSF, M17, D-STAR | A caller's speed, course and altitude (YSF: speed and course) read and shown on Home in turn with the range. Host tested only | `position.md` 6.1 in the tree |
| D-STAR | A caller's position read from its slow data (D-PRS lines and NMEA sentences) and shown on Home as distance and bearing. Since 2026-12-02 the reading and the sending are the upstream fork's D-STAR data code (ours, `dv_dprs.c`, was retired in its favor); ours keeps the Home call line. Ours is sent as a D-PRS line, with course, speed and altitude, under the shared Send in calls (the fork's own toggle folded into it). A D-PRS gateway may forward it to the public APRS network. Host tested only | `src/dstar/dv_data.c`, `CONFIG_DSTAR_GPS` |
| P25 (2026-11-29) | A caller's position read from a manufacturer-specific link control word (MFID `0x90`, observed from a Motorola radio) that alternates with the call's own in LDU1, and shown on Home as distance and bearing. Learned from the owner's recordings; receive only, nothing sent. Host tested only. The standard way (Tier 1, TIA-102.BAJB) is a paywalled document and a data packet beside the voice: not built, and not seen on the air | `p25.md` 4.1 in the tree, `CONFIG_P25_GPS`; gap 27 |
| NXDN | Nothing. The standard defines a data call inside the voice call but not its contents; the makers' formats are not published | gap 37 |

### A caller's name on P25 (2026-11-30)

A caller's name read from a message some Motorola radios repeat in the low speed data of the voice (12 octets: `02 08`, eight ASCII characters, two check octets, Reed-Solomon parity), and shown on Home before the caller's ID. Accepted from one copy whose check octets are right. Learned from the owner's recordings ([p25-in-call-data.md](p25-in-call-data.md)). Our own radio name is sent the same way on a stored P25 channel whose talker alias bit is set (off by default, never in encrypted calls). Host tested only. In the tree: `p25.md` 4.2, `CONFIG_P25_ALIAS`.

## YSF (System Fusion)

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 1 | Wires-X room categories and favourites | yes | inferred | done (one list) | A category is a list of rooms the radio keeps and names to the node. One list of 7 rooms, kept in the settings; a Yaesu has five lists. Hold OK on a room to keep it |
| 2 | Wires-X news station: text upload and download | yes | inferred |  | Needs multi-block Data FR transmit; today only single-block requests are sent |
| 3 | Wires-X news station: voice messages | yes | inferred |  | |
| 4 | Wires-X news station: pictures | yes | inferred |  | Large transfers; storage and display on the radio are open questions |
| 5 | GM (Group Monitor) | yes | inferred | blocked | No description of the GM messages was found: YSFGateway and MMDVMHost do not implement it. Needs captures from two Yaesu radios, or a document |
| 6 | GPS position sent in voice frames | no | inferred | done | DN and V/D mode 1, when "Send in calls" is on. The position at PTT. VW has no data units |
| 7 | GPS position of the other station shown | no | inferred | done | Home shows the caller with distance and bearing. Before this the caller's call sign was not shown at all |
| 8 | Text messages between radios (Data FR) | yes | inferred |  | The Wires-X work added a Data FR receive hook and a PTT-less transmit burst that this could reuse |
| 9 | Picture transfer between radios (Data FR) | yes | inferred |  | |
| 10 | On-air confirmation of YSF with a Yaesu radio or Pi-Star | no | spec |  | Open in the fork's issue #64; Wires-X itself has only been run against a simulated node |

## M17

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 11 | Reflector control from the Quick menu (link, unlink, echo, info) | yes | spec | done | Quick tile 8 opens the destination and the gateway commands; Link, Info and Unlink are sent without PTT |
| 12 | CAN change from the Quick menu | no | spec | done | Quick tile 2 |
| 13 | Packet mode (text messages) | yes | spec |  | Not written; packet sync is not listed by the receiver |
| 14 | META field: text | no | spec | done (receive) | A caller's text is shown, its first 26 characters. Ours is not sent: there is nowhere to set one |
| 15 | META field: GNSS position | no | spec | done | Sent when "Send in calls" is on; a caller's shown with range. A gateway's extended call signs are read too (the reflector, shown as "via") |
| 16 | 1600 bit/s voice + data | no | spec |  | Such a call is shown and stays silent |
| 17 | Encryption | no | spec |  | Not written |
| 18 | Signed streams | no | spec |  | Not written |
| 19 | BERT (bit error rate test mode) | no | spec |  | Not written |

## DMR

DMR is the most complete mode: voice, SMS/TMS, talker alias, GPS, emergency, roaming, Tier III trunking and dialling
an arbitrary talkgroup or ID by hand are all present.

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 20 | Fragmentation of long data packets | no | spec |  | One packet per datagram; a datagram longer than the air MTU is not sent |
| 21 | AES-128 voice privacy | no | spec | fork | Added by the fork (`issue47-dmr-aes128.patch`) |
| 22 | Tier III: short LC reception on modems that do not report it | no | spec |  | Needs the chip's short LC location |
| 23 | Tier III: late veto of a random access whose slot turned busy | no | spec |  | Needs slot-timed transmit in the modem driver |
| 24 | Tier III: leaving a payload slot that carries only idle bursts | no | spec |  | A P_CLEAR sent while the radio is still talking is missed |
| 25 | Tier III: duplex calls | no | spec |  | Not planned: the radio is simplex |
| 43 | Group monitor: who of a hand-picked group is in range | yes | inferred | planned | Not a DMR standard feature; built from radio check, simplex only. Added to the list on 2026-11-23, so it is not among the 42. Plan: [dmr-group-monitor-plan.md](dmr-group-monitor-plan.md) |

## Across modes

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 44 | Reflector control with one experience in YSF, M17, D-STAR and DMR hotspots: named reflectors, commands sent without PTT | yes | inferred | DMR built, untested on air | D-STAR and DMR have no link commands in the UI at all. Added to the list on 2026-11-25. Plan: [reflector-control-plan.md](reflector-control-plan.md). Specification: [network-link-spec.md](network-link-spec.md), DMR first |
| 45 | Repeaters stored once with their network; talkgroups and reflectors chosen from the network's directory | yes | inferred | DMR built, untested on air | Replaces one channel per repeater and talkgroup. Would absorb most of 44. Added 2026-11-25. Analysis and open questions: [repeater-network-plan.md](repeater-network-plan.md). Specification: [network-link-spec.md](network-link-spec.md), DMR first |

## P25

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 26 | Packet data (PDU) | no | spec |  | Not written; the units are refused |
| 27 | Text and location services over packet data | yes | inferred |  | Depends on 26. Location: Tier 1 (TIA-102.BAJB) needs the standard, which was not read. A position inside the voice exists only in vendor formats: one of them, a link control word, is received (`CONFIG_P25_GPS`), none is sent. [location-sharing.md](location-sharing.md) |
| 28 | Over-the-air rekeying (OTAR) | no | inferred |  | Depends on 26 |
| 29 | Trunking: unit-to-unit calls out | yes | spec |  | |
| 30 | Trunking: emergency | yes | spec |  | |
| 31 | Trunking: deregistration and location registration | no | spec |  | |
| 32 | Trunking: roaming by signal level | no | spec |  | |
| 33 | Trunking: multi-block message bodies | no | spec |  | Only the header of a multi-block trunking packet is taken |
| 34 | Trunking on a live system | no | spec |  | Receive and transmit have only run against a bench-generated control channel |
| 35 | Phase 2 (TDMA) | no | spec |  | Not possible on this hardware: the baseband chip cannot send or receive H-CPM or H-DQPSK |

## NXDN

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 36 | 9600 bit/s full-rate voice (EFR) | no | spec |  | Half-rate voice works at both 4800 and 9600 bit/s |
| 37 | Data (UDCH, short data messages) | yes | spec |  | Not written. A position with voice would ride in a short data call in FACCH1, whose contents the standard does not define ([location-sharing.md](location-sharing.md)) |
| 38 | Status and other supplementary messages | yes | spec |  | Not written |
| 39 | Trunking: control channel (RCCH) following and transmit | no | spec | fork (receive) | The fork's `nxdn-trunking.patch` follows NXDN48/96 Type-C control channels, listen only. Transmit is open |

## Modes not supported at all

| # | Gap | Basis | Notes |
|---|---|---|---|
| 40 | D-STAR | inferred | Added by the fork on 2026-11-24 (`dstar-*.patch`, `src/dstar`): DV voice on the VFO and stored channels. Its build script calls it experimental, RF unverified. This list was wrong to call it out of reach |
| 41 | dPMR | inferred | Likely feasible: same 4FSK waveform as NXDN 4800 and commonly the AMBE+2 codec the radio has; needs a new protocol layer |
| 42 | TETRA | spec | Not possible on this hardware: π/4-DQPSK at 18,000 symbols/s needs a linear transmitter and a faster modem |

## Notes

- Some spec tables in the tree are out of date (the YSF spec still says the radio core and UI are not written, and
  the NXDN spec lists encryption as not written although the fork adds AES-256). Items here were dropped where the
  fork's patches are known to cover them.
- Cost of the items done so far (1, 6, 7, 11, 12, 14, 15): 8.2 KB of flash and 0.9 KB of RAM together, measured
  before the fork's update. This branch's image leaves the hotspot mode out and is 804,432 bytes (89.3 % of flash);
  RAM is 95.2 % used, 10 KB free. [ram-report.md](ram-report.md) has each switch's cost.
- Next by size, smallest first: 19 (BERT receive), 17 (the scrambler, then AES: the firmware already has AES-256),
  13 (packet mode: the frame layer is small, the message screens are most of it), 8 and 2 (the same kind of work for
  YSF). 16 needs Codec 2's 1600 bit/s mode, which the vendored codec leaves out; 18 needs ECDSA P-256 and SHA-256.
