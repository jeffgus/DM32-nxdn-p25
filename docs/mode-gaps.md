# Feature gaps by mode

Features of each digital mode that this firmware does not have, numbered for reference.

**As of:** 2026-11-23, firmware built from RadioFoundry `e89121e9` plus `integration/current/*.patch`
(branch `research/ysf-wiresx`), including `m17-ysf-interactive.patch`.

**Status column:** "done" means written and host tested in `m17-ysf-interactive.patch`; nothing marked done has been
tried on the air. Blank means still a gap.

**Sources:** the spec tables in the built tree (`build/current/docs/spec/*.md`) and general knowledge of each
protocol. This is not a code audit. The "Basis" column says where each item comes from:

- **spec** — the tree's own spec lists it as not written or not done.
- **inferred** — the protocol has the feature and nothing in the specs or the code read so far implements it; not
  confirmed by a full search.

"Interactive" marks features where the radio talks to a node, reflector or other radios on the user's command,
rather than using fixed codeplug values.

## YSF (System Fusion)

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 1 | Wires-X room categories and favourites | yes | inferred | done (one list) | A category is a list of rooms the radio keeps and names to the node. One list of 8 rooms, kept in the settings; a Yaesu has five lists. Hold OK on a room to keep it |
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
| 21 | AES-128 voice privacy | no | spec |  | Fork issue #47. AES-256 and ARC4 are present |
| 22 | Tier III: short LC reception on modems that do not report it | no | spec |  | Needs the chip's short LC location |
| 23 | Tier III: late veto of a random access whose slot turned busy | no | spec |  | Needs slot-timed transmit in the modem driver |
| 24 | Tier III: leaving a payload slot that carries only idle bursts | no | spec |  | A P_CLEAR sent while the radio is still talking is missed |
| 25 | Tier III: duplex calls | no | spec |  | Not planned: the radio is simplex |

## P25

| # | Gap | Interactive | Basis | Status | Notes |
|---|---|---|---|---|---|
| 26 | Packet data (PDU) | no | spec |  | Not written; the units are refused |
| 27 | Text and location services over packet data | yes | inferred |  | Depends on 26 |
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
| 37 | Data (UDCH, short data messages) | yes | spec |  | Not written |
| 38 | Status and other supplementary messages | yes | spec |  | Not written |
| 39 | Trunking: control channel (RCCH) following and transmit | no | spec |  | The fork only admits voice on a trunked traffic channel for monitoring |

## Modes not supported at all

| # | Gap | Basis | Notes |
|---|---|---|---|
| 40 | D-STAR | inferred | Needs a GMSK modem path and a software codec for the original AMBE; neither exists in the firmware |
| 41 | dPMR | inferred | Likely feasible: same 4FSK waveform as NXDN 4800 and commonly the AMBE+2 codec the radio has; needs a new protocol layer |
| 42 | TETRA | spec | Not possible on this hardware: π/4-DQPSK at 18,000 symbols/s needs a linear transmitter and a faster modem |

## Notes

- Some spec tables in the tree are out of date (the YSF spec still says the radio core and UI are not written, and
  the NXDN spec lists encryption as not written although the fork adds AES-256). Items here were dropped where the
  fork's patches are known to cover them.
- Cost of the items done so far (1, 6, 7, 11, 12, 14, 15): 8.2 KB of flash and 0.9 KB of RAM together. The image is
  782,836 bytes (86.9 % of flash); RAM is 98.9 % used, 2.3 KB free, which is the tighter limit now.
- Next by size, smallest first: 19 (BERT receive), 17 (the scrambler, then AES: the firmware already has AES-256),
  13 (packet mode: the frame layer is small, the message screens are most of it), 8 and 2 (the same kind of work for
  YSF). 16 needs Codec 2's 1600 bit/s mode, which the vendored codec leaves out; 18 needs ECDSA P-256 and SHA-256.
