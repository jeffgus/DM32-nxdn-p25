<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# YSF WIRES-X node control (list and join rooms): feasibility

Status: research, branch `research/ysf-wiresx`, 2026-11-22. Host prototype of
the message layer written and self-tested. Nothing in the firmware patches
changed. Nothing checked on a radio or against a hotspot on the air.

## Verdict

It can be added. The radio already sends and receives every frame type the
exchange uses; what is missing is the message layer on top (now prototyped
on the host), a transmit path that is not driven by PTT and the microphone,
and the screens.

| Piece | State |
|---|---|
| Data FR frames (FICH, two DCH per frame, CRC, FEC), both ways | In the firmware today (`core/ysf/ysf_frame.c`, `ysf_tx.c`, `ysf_rx.c`) |
| Wires-X messages: build requests, reassemble and parse replies | Prototyped here: `src/ysf/ysf_wiresx.c`, 658 host checks pass |
| Agreement with the node side (YSFGateway's `CWiresX`) | Test written (`tests/ysf/test_ysf_wiresx_gw.cc`), **not yet run** (see Validation) |
| Engine: send a short data transmission without PTT; hand Data FR frames to a sink | Not written. Small, contained (below) |
| Radio core: key a data burst from a menu action | Not written. The FM tone burst is a precedent for keying without PTT held |
| UI: node status, room list, search, connect, disconnect | Not written |
| On air against a hotspot | Not done. The underlying YSF TX/RX is itself not air-validated yet (`docs/ysf-c4fm.md`) |
| Against a real Yaesu HRI-200 node | Unknown. Every public description is reverse engineered |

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
| DX | `5D 51 5F 26` | 129 bytes, 7 frames | node id, callsign, name; state; room id, name, member count; frequency |
| CONNECT / DISCONNECT | `5D 41 5F 26` | 91 bytes, 6 frames | the same fields; state `3` linked, `2` idle, `0` refused |
| ALL / SEARCH | `5D 46 5F 26` | 1031 bytes, about 37 frames, 3.7 s | 29 bytes of head (rooms in all), then twenty 50-byte records: id, name, members, description |
| SEARCH, nothing found | `5D 46 5F 26` + `01` | 31 bytes | |

The node pages the list twenty rooms at a time; the radio asks for the next
page with ALL and a new start number.

Details that matter, found in the reference code:

- YSFGateway looks for the 0x03 marker from the back of the request. A
  checksum that is itself 0x03 would be taken for the marker and the request
  dropped. The prototype moves the sequence number on by one in that case.
- In a full list, YSFGateway numbers the trailing padding as block 4 while
  announcing BT = 3. The message is complete at block 3, FN7; the receiver
  must not wait for more or treat block 4 as an error.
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

## What the firmware needs

Read from the assembled tree (`python3 tools/build_current.py` prepares
`build/current`), files under `core/`.

**Receive.** `ysf_engine.c` already tracks a Data FR call and has an
`rx_data` hook, but `radio_ysf.c` leaves it unset ("Data units have no sink
yet"), and the hook passes a unit index that drops BN, FT and BT. Add a hook
that hands over the frame's FICH and both DCHs, and point it at
`ysf_wx_rx_frame`. `ysf_rx.c` already discards a Data FR frame whose DCH
fails, which is what the hole handling expects. A Data FR call asks for no
voice path (`path_for_dt` returns none), so nothing plays.

**Transmit.** This is the real work. Today a transmission exists only while
PTT is held and is built around the voice ring:

- `ysf_tx_frame_build` always sends FT = 7 and repeats the 8-frame cycle;
  a request needs FT = 1 or 2, one pass, then the terminator.
- `radio_ysf.c` `ysf_tx_prepare` / `ysf_tx_go` start the microphone and the
  vocoder, and refuse when the voice path is not the channel's.
- `radio_sm.c` keys an air mode from PTT only (`air_key`).

Needed: an engine entry that queues a prepared message (header, the
`ysf_wx_tx_frame` frames, terminator, then `air_session_tx_finish` on its
own); a branch in `radio_ysf.c` that skips the voice start for it; and a
radio-core request that keys, waits for `AIR_TX_DONE` and returns to receive
without PTT. The request must respect the same refusals as PTT (RX-only,
out of band, busy lockout). The channel's own voice mode (DN, VW) does not
matter: the burst is Data FR whatever the channel is set to, at the
channel's deviation.

**UI.** One entry on a YSF channel (the quick menu already has YSF rows from
`quick-digital-selectors.patch`): node status from DX; "Rooms" paging through
ALL; "Search" with text entry; "Connect by number" with five digits;
"Disconnect". Each action sends one request and waits about 5 s for the
reply (1 s node delay plus up to 3.7 s of list), with one retry.

**RAM and flash.** The default DM-32UV image has about 11 KB of main RAM
free (`docs/feature-matrix.md`, "Whole images"); 742 bytes fits, and it
could share storage with the voice staging buffers since a list is never
received while transmitting voice. Code size is small (no tables). It should
sit behind its own `CONFIG_` switch under `CONFIG_YSF`.

## Risks

| Risk | Why | What settles it |
|---|---|---|
| YSF TX itself unproven on air | `docs/ysf-c4fm.md`: deviation, pulse shape and PA timing on the native 4FSK route are unmeasured | The planned YSF air validation; Wires-X adds nothing new at the modem |
| First frame lost | No preamble; MMDVMHost ignores a Data FR transmission whose header it did not decode | The 200-symbol lead-in `ysf_tx_prepare` already queues; measure on a hotspot; possibly send the header twice |
| Real Yaesu nodes | Layouts are from YSFGateway, not Yaesu. An HRI-200 may want a real model code, the radio id in CSD3, or other fields | A capture of a Yaesu radio's DX and CONNECT on the air (an SDR and the existing demodulator would do) |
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

| Test | Result |
|---|---|
| `tests/ysf/test_ysf_wiresx.c`: request layouts, request frames through our decoder, reassembly of one- and four-block replies, every single-frame loss of a full list, missed header/terminator, corrupt byte | 658 checks, 0 failures (clang, ASan/UBSan) |
| `tests/ysf/test_ysf_wiresx_gw.cc`: our request frames into YSFGateway's own `CWiresX::process()`; its reply packets through our decoder and parser; DX, ALL pages, SEARCH, CONNECT, DISCONNECT, refused CONNECT, a lost frame, all 256 sequence numbers | Written, **not run**: the build step was blocked in the session that wrote it. May need fixes on first run |

Run them:

```sh
sh tools/build_validators.sh          # fetches YSFClients at its pin (and the other oracles)
python3 tools/test_ysf.py wiresx      # both Wires-X tests; the oracle is skipped without the checkout
```

`python3 tools/test_ysf.py` with no argument currently stops earlier, at
`tests/ysf/test_ysf_modem.c`, on newer clang (23.1 here)
(`-Wunterminated-string-initialization` on the 10-character callsign
arrays). That is older than this branch and untouched by it.

## Suggested order

1. Run the YSFGateway oracle and fix what it finds.
2. Engine data burst and frame-level receive hook, with host tests in the
   firmware tree (`tests/host/ysfEngineTest.c`).
3. Radio-core request and a debug-link command to send DX, so a hotspot can
   be exercised before any UI exists.
4. On air against a Pi-Star / WPSD hotspot: DX first (shortest round trip).
5. Screens.
6. A capture of a Yaesu radio against a real node, if HRI-200 nodes matter.
