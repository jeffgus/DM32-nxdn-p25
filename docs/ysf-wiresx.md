<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# YSF WIRES-X node control (list and join rooms)

Status, 2026-11-22, branch `research/ysf-wiresx`: written in the firmware
(`integration/current/link-wiresx.patch`) and host tested against a simulated
node. Not built for the radio here (no C-SKY toolchain on this machine), not
flashed, nothing sent on the air.

## What is built

| Piece | State |
|---|---|
| Messages: requests, their Data FR frames, reassembly and parsing of replies | `core/ysf/ysf_wiresx.c` (the host prototype is `src/ysf/ysf_wiresx.c`) |
| Engine: a transmission of prepared frames that ends by itself; every Data FR frame to a hook, before the DG-ID squelch | `ysf_engine_tx_prepare_frames`, `rx_frame` |
| Radio core: a request keyed without PTT, refused where PTT would be or the channel is in use | `RREQ_YSF_WX`, `ysf_wx_key` in `radio_sm.c`; `radio_ysf_wx_*` |
| Screens: node status, rooms by page, search, connect by room or by ID, disconnect | `core/ui/ui_wiresx.c`; Quick tile 3 and a Tools row on a YSF channel |
| Switch | `CONFIG_YSF_WIRESX`, on with `CONFIG_YSF` |
| Spec and user text | `docs/spec/ysf.md` 9 and `docs/user/07-channels-zones-vfo.md` in the patched tree; `docs/user-guide.md` here |
| Agreement with YSFGateway's own `CWiresX` | Test written (`tests/ysf/test_ysf_wiresx_gw.cc`), **not yet run** |
| Firmware image for the radio | **Not built here.** `python3 tools/build_current.py` needs the C-SKY toolchain; its `stack-check` step has not seen the new code |
| On air against a hotspot | Not done. YSF TX/RX itself is not air-validated yet (`docs/ysf-c4fm.md`) |
| Against a real Yaesu node | Recorded 2026-12-18 on one repeater: it answers this radio's status, list and connect. Its replies carry `0x29` in byte 4 (YSFGateway `0x26`) and state `5` in a room (YSFGateway `3`); the radio read neither until the fix of that date |

## Using it

On a YSF channel: **Quick menu, 3 (Wires-X)**, or **Tools, Wires-X**.
Opening the screen sends nothing. Each row sends one request: the radio
keys itself for about 0.6 s (200 ms lead-in, then 4 or 5 frames) and waits
up to 8 s for the answer.

| Row | Does |
|---|---|
| 1 Status | asks the node for its call sign and the room it is in |
| 2 Rooms | lists the rooms, 20 a page; OK on a room connects; Previous page / Next page at the end |
| 3 Search rooms | the same for rooms whose name has the text typed |
| 4 Connect by ID | a room's 5-digit ID |
| 5 Disconnect | takes the node out of its room |

A request is not sent while a call comes in, PTT is held, a scan or dual
watch runs, or where PTT would be refused. PTT pressed during a request
starts talking when the request ends.

## Where the protocol comes from

MMDVMHost itself does not implement Wires-X. It repeats Data FR frames
between RF and the network unchanged (`YSFControl.cpp`, `processFRData`): a
header moves it to its data state, each communication frame is passed on,
the terminator ends it. The node logic is in **YSFGateway**
(`g4klx/YSFClients`, `YSFGateway/WiresX.cpp`), which sits behind MMDVMHost
on a hotspot or repeater. That file is the reference used here. Yaesu's
"Amateur Radio Digital Standards" defines the Data FR frame but says nothing
about these messages.

License: YSFGateway is GPL-2.0-or-later; this fork is GPL-3.0-or-later and
already carries code ported from MMDVMHost, so the layouts can be used here.
They could not go upstream: RadioFoundry is MIT with a clean-room rule that
names MMDVMHost and GPL code.

## The exchange

A message is a byte string carried in the DT units of one Data FR
transmission.

| Frame | DCH-1 (20 bytes) | DCH-2 (20 bytes) |
|---|---|---|
| Header | CSD1: Dest + Source | CSD2: Downlink + Uplink |
| FN0 | CSD1 | CSD2 |
| FN1 | CSD3 | message bytes 0..19 |
| FN2..FN7 | next 20 | next 20 |
| Terminator | CSD1 | CSD2 |

FICH FT is the last FN of the block, and the message is complete when
FN = FT. A message over 260 bytes continues in further blocks (BN 1..BT),
each starting again at FN0; in those, FN1's unit starts with a 0 that is not
part of the message, so a later block carries 259 bytes.

Every message is `[seq][command 3 bytes][...][0x03][sum]`: the sum is the
8-bit sum of everything up to and including the 0x03.

Radio to node (20 bytes, 4 frames, 0.4 s on air; SEARCH is 60 bytes, 5 frames):

| Request | Command | Byte 4 | Bytes 5.. |
|---|---|---|---|
| DX (node status) | `5D 71 5F` | radio model code | spaces |
| CONNECT | `5D 23 5F` | " | room id, 5 characters |
| DISCONNECT | `5D 2A 5F` | " | spaces |
| ALL (list page) | `5D 66 5F` | " | `01` + first room wanted, 3 digits from 001 |
| SEARCH | `5D 66 5F` | " | `11` + start, 3 digits + 16 characters of name |
| CATEGORY | `5D 67 5F` | " | count + room ids (not prototyped) |

Node to radio, about 1 s after the request:

| Reply | Command | Length | Carries |
|---|---|---|---|
| DX | `5D 51 5F` + model code | 129 bytes, 7 frames | node id, callsign, name; state; room id, name, member count; frequency |
| CONNECT / DISCONNECT | `5D 41 5F` + model code | 91 bytes, 6 frames | the same fields; state `3` linked (a Yaesu node: `5`), `2` idle, `1` busy, `0` refused |
| ALL / SEARCH | `5D 46 5F` + model code | 1031 bytes, about 37 frames, 3.7 s | 29 bytes of head (rooms in all), then twenty 50-byte records: id, name, members, description |
| SEARCH, nothing found | `5D 46 5F` + model code + `01` | 31 bytes | |

The node pages the list twenty rooms at a time; the radio asks for the next
page with ALL and a new start number.

Details that matter, found in the reference code:

- YSFGateway looks for the 0x03 marker from the back of the request. A
  checksum that is itself 0x03 would be taken for the marker and the request
  dropped. The prototype moves the sequence number on by one in that case.
- After a full list, YSFGateway sends a fifth block of padding while
  announcing BT = 3. BN is two bits, so it arrives as block 0 again and
  looks like the start of a new message. The receiver ignores what follows
  a complete multi-block message up to the terminator. (The engine test
  found this: the first version reported the padding as a second message.)
- Replies come with DG-ID 0. The engine's DG-ID squelch already passes 0.
- YSFGateway ignores byte 4 and the callsign fields of a request beyond the
  source. Yaesu radios put a model code in byte 4 (`2B` FT-70D, `29`
  FTM-100D, `28` FT2D per the reference's comment). The prototype sends a
  space by default, as YSFGateway itself does when it forwards a DX.

## What the host prototype does

`src/ysf/ysf_wiresx.h` / `.c`, integer only, no allocation:

- `ysf_wx_req_dx / _connect / _disconnect / _all / _search`: the requests.
- `ysf_wx_tx_frame`: a request as its 4 or 5 Data FR frames, through the
  existing `ysf_frame_build`.
- `ysf_wx_rx_frame` + `ysf_wx_rx_reply`: reassembly and parsing from decoded
  frames.

The receiver does not buffer the 1031-byte list. Each byte's offset in the
message follows from the frame's BN and FN alone, so it keeps the first 132
bytes (every fixed field of every reply) and pulls each room's id, name and
member count out as the bytes arrive. State is **742 bytes**. A frame lost to
a CRC failure leaves a hole: rooms outside the hole are still good (each DCH
has its own CRC-16), the page is cut at the first damaged room, and the reply
is marked unchecked because the whole-message sum can't be confirmed. A
missed header or a missed terminator does not lose the message.

## How the firmware does it

The details are in `docs/spec/ysf.md` section 9 of the patched tree
(`python3 tools/build_current.py` prepares `build/current`).

**Receive.** The engine hands every Data FR frame whose FICH checks to
`rx_frame`, before the DG-ID squelch (a node answers with DG-ID 0, and a
message is no call to play). `radio_ysf.c` feeds them to the reassembly
only while a request waits for its answer. A complete message that is not a
reply (our own request repeated by a duplex node) is dropped.

**Transmit.** `ysf_engine_tx_prepare_frames` queues a fixed number of
frames from a builder and ends the transmission after the last. The voice
path is put aside and taken back exactly as for a voice transmission, but
the microphone and encoder never start. `radio_sm.c` keys it the way a
trunked P25 channel's inbound block is keyed: the view stays idle and
`air_tick` switches off at the end. The request is Data FR whatever the
channel's voice mode is, at the channel's deviation, power and DG-ID.

**RAM.** About 750 bytes static for the answer being received, a dozen in
the engine. The DM-32UV default image has about 11 KB free.

## Risks

| Risk | Why | What settles it |
|---|---|---|
| YSF TX itself unproven on air | `docs/ysf-c4fm.md`: deviation, pulse shape and PA timing on the native 4FSK route are unmeasured | The planned YSF air validation; Wires-X adds nothing new at the modem |
| First frame lost | MMDVMHost ignores a Data FR transmission whose header it did not decode | The 200 ms lead-in `ysf_tx_prepare` already queues; measure on a hotspot; possibly send the header twice |
| Image does not build or fit | Not compiled for the C-SKY target here. The stack check has not seen the new indirect call (an edge is declared in `tools/stack_check_edges.txt`) | `python3 tools/build_current.py` with the toolchain |
| A UI crawl on a real radio transmits | The rows transmit when selected. Opening the screens does not | Keep HIL crawls off the Wires-X rows without `--allow-rf` |
| Real Yaesu nodes | Layouts are from YSFGateway. One Yaesu repeater's node took a space as the model code and no radio id; it differed in byte 4 and the linked state (handled) | Not seen yet: a connect a node carries out, disconnect, search |
| Reflector with Wires-X passthrough | YSFGateway can forward commands to the reflector instead of answering | Works the same from the radio's side; untested |
| List lost to one bad frame | 37 frames, no retransmission in the protocol | Handled: partial pages are shown; ask again |

## Alternatives that need no new protocol

- **DG-ID.** With DGIdGateway on the hotspot, each DG-ID is mapped to a
  room. The firmware already sets the TX DG-ID per channel and from the quick
  menu. Works today, but no list and no status on the radio.
- **DTMF.** YSFGateway also links from DTMF heard in DN voice (`DTMF.cpp`:
  `#` disconnects, digits select a room). The radio would have to put DTMF
  through the AMBE encoder or send canned AMBE DTMF frames. Joins only, no
  list. More fragile than the data messages; not recommended.

## Validation

Host tests in the patched tree (`make -C tests/host <name>`, gcc):

| Test | Covers | Result |
|---|---|---|
| `ysfWiresxTest` | request layouts, request frames through the frame decoder, one- and four-block replies, every single-frame loss, missed header or terminator, corrupt byte, the padding block | 639 checks, 0 failed |
| `ysfEngineTest` | two engines over simulated providers: a request with no key held (and a key release that must change nothing), a DX answer, a search, a 37-frame page of rooms, voice afterwards | 657 checks, 0 failed |
| `radioCoreTestYsf` | the radio core: refusals (not YSF, inhibit, PTT held, bad room id), keyed once without PTT with the view idle, off by itself, no microphone stream, timeout, PTT during a request, leaving the channel mid-request | 6264 checks, passed |
| `radioCoreTestAirInterop` | the same against a node (a second engine): the request it hears, DX, a page of rooms, connect, refusal while a call comes in, the call still plays, PTT still talks | 7055 checks, passed |
| `uiFlowTest` | the screens on every simulated display: open from Quick 3 and Tools, nothing sent on opening, status, pages, connect, disconnect, a silent node, a refusal, no Tools row off YSF | passed |
| Whole `tests/host` suite | everything else | 6 tests fail, all identically on the tree before this patch (`aprsRadioTest`, `aprsRadioMdcTest`, `radioFeaturesTest`, `radioFeaturesTestNoDual`, `roamTest`, and `check-run` over `radioCoreTestAirInterop` having no run group) |

Also: the patch series applied to a pristine checkout reproduces the tested
tree exactly, and `radio_task.c` (RTOS glue, in no host test) passes a
syntax-only compile with the feature on.

Not run:

- `tests/ysf/test_ysf_wiresx_gw.cc`, the test against YSFGateway's own
  `CWiresX`. Its build was blocked in the session that wrote it.
  `sh tools/build_validators.sh` then `python3 tools/test_ysf.py wiresx`.
- The firmware build and its stack check.
- `tools/ci.sh`. The translation check already failed before this patch
  (catalogs out of date); the new strings are translated for es, fr and it
  and left in English for zh, whose glyph table lacks the characters.
- The UI gallery was not regenerated.

`python3 tools/test_ysf.py` with no argument stops at
`tests/ysf/test_ysf_modem.c` on newer clang (23.1 here), on
`-Wunterminated-string-initialization`. That is older than this branch.

## Next

1. Build the image (`python3 tools/build_current.py`) and fix whatever the
   compiler or the stack check reports.
2. Run the YSFGateway oracle.
3. On air against a Pi-Star / WPSD hotspot: Status first (the shortest
   round trip), then Rooms.
4. Done 2026-12-18: a Yaesu radio and this radio against a repeater's node, recorded (see the table above).
