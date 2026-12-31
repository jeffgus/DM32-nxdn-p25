<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Recording YSF radios and comparing them

How to record System Fusion (YSF) transmissions with an RTL-SDR and compare a Yaesu radio with this firmware, frame by
frame, using `tools/ysf_sniff`. The tool is ours: it demodulates the recording with `tools/p25_sniff`'s front end and
decodes every frame with the firmware's own YSF code, so it reads YSF exactly as the radio does.

## Recording

- An RTL-SDR and `rtl_sdr` (the `rtl-sdr` package). It only receives.
- Tune 100 kHz below the channel so the dongle's center spike is clear of the signal, and fix the gain low:

```
rtl_sdr -f 445900000 -s 240000 -g 0.9 02-yaesu.iq      # a channel on 446.000 MHz, 60 s per run
```

- `-g 0` means automatic gain on `rtl_sdr`, not the lowest: use `0.9`, the lowest fixed step.
- Keep the radios a few meters from the dongle, at low power, so no sample clips. Record each radio in its own run,
  with the same channel, DG-ID and voice mode, and a few seconds between presses.
- Recordings hold the operator's call sign and radio ID: keep them under `research/` (ignored by git), never in the
  tracked tree.

## Decoding

```
make -C tools/ysf_sniff check                             # build and the self-test
tools/ysf_sniff/ysf_sniff --offset 100000 02-yaesu.iq > 02.txt
tools/ysf_sniff/ysf_sniff --offset 100000 --summary 02-yaesu.iq
tools/ysf_sniff/ysf_diff.py 02.txt:2 03.txt:1             # every difference between two transmissions
```

Per frame: the FICH (frame type, call mode, block and frame numbers, data type, DG-ID, the Dev bit, SQL, VoIP), the
call-sign fields of the header, terminator and voice frames with their padding shown, data units in hex, the voice
FEC corrections, bit errors against a re-encoding, and the signal (offset, the four levels in Hz, sync fit). Per
transmission: a summary including the deviation at the symbol centre and a pulse-shape fit. `--bits` shows where the
data bits differ.

The self-test builds transmissions with the firmware's transmit code (Q-prefix call signs), writes them as clean,
shifted, clipped, pulse-shaped and FM-audio recordings, and checks every expected line and the deviation to 2%. It
proves the tool against the firmware's own reading of YSF, not against a real radio.

## What the first comparison found (2026-12-05, a Yaesu handheld against the DM-32UV, DN mode, simplex)

| | Yaesu | This firmware |
|---|---|---|
| Dev bit, deviation | Wide, outer ±2650 Hz, inner ±890 Hz | Narrow, outer ±1330 Hz, inner ±440 Hz (half) |
| Call mode, destination | Radio-ID; five asterisks and the radio's 5-character ID | Group; ten asterisks |
| Source call sign | 10 characters: the call sign followed by the start of the operator's name | The call sign, space padded |
| Remarks 4 | The radio ID | Spaces |
| Frame cycle | FN 0-6; FN 6 carries a data unit with no coordinates | FN 0-5; no data unit without a GPS fix |
| Key-up to the header | About 100 ms | About 330 ms |
| After the terminator | Carrier about 20 ms more | Carrier ends at or just before the terminator's end (its last symbols damaged in 2 of 3) |

Both decode with essentially no bit errors, and the Yaesu shows this firmware's call sign. No separate name field is
sent: a name a Yaesu shows is either packed into the 10-character source field or comes from its own memory. While
idle, the Yaesu sent a short Data FR burst about every 16 s (likely its group monitor), which can collide with another
radio's key-up.

The narrow deviation was the firmware's design (`docs/spec/ysf.md` in the patched tree: V/D-1 and DN used Narrow).
The fork changed it in `46a4e9c`; the second comparison below checks the change on the air.

## What the second comparison found (2026-12-11, a Yaesu FT2D against the DM-32UV, simplex)

Four recordings, kept in `research/ysf-capture/` (04 to 07). Nothing in the firmware was changed for them.

**Deviation is normal now.** The DM-32UV sends Wide (Dev 0). Its outer symbols are at about ±2620 Hz, against the
FT2D's ±2510 Hz. Both decode with almost no bit errors, and every header arrived.

**The data type follows the channel.** One stored channel had been saved as V/D-1 (DT 0) and sent V/D mode 1, with an
FN 0-2 cycle. Changing the channel's data type to DN (Channels > Edit channel > Data type, or Quick > 3 DT) gave DN
(DT 2). The VFO defaults to DN.

**The source call sign:**
- On a stored channel, the source comes from the radio-wide YSF identity record in the codeplug. When that is empty,
  it comes from Radio name, which holds at most 8 characters (`ysf_identity_load` in `core/ysf/ysf_codeplug.c`).
- The debug link's `radio ysf src=` changes the source in RAM, and only the VFO uses it. `params_channel` in
  `core/radio/radio_ysf.c` passes no settings to a stored channel's call signs.
- There is no setting for it on the radio or in the web editor. So a stored channel can't send a 10-character source
  like a Yaesu's call sign followed by a name.

**The name.** In the VFO, with the source set over the debug link to the same 10 characters the FT2D sends (call sign
followed by the operator's name), the DM-32UV sent exactly the FT2D's source field. The FT2D still showed nothing under
"Name". So the FT2D does not take its Name from the source field. What it does use is not known. The candidates are
the parts only the Yaesu sends:
- the Radio-ID call mode;
- the radio ID in Remarks 4;
- the FN 6 data unit, whose first byte counts up from one transmission to the next and whose other four bytes stay the
  same.

There was no second Yaesu radio to check whether a Yaesu shows another Yaesu's name at all.

**The call mode.** `params_channel` always sets `YSF_CM_GROUP`, and no setting changes it. A group call's destination
is ten asterisks.

A Yaesu radio sends a Radio-ID call: five asterisks followed by its own 5-character radio ID, with the same ID in
Remarks 4. Both are calls to everyone on the channel; the Radio-ID call also names the sender's radio.

The DM-32UV has no Yaesu radio ID. Yaesu assigns one to each radio, and how it is formed is not known here. Making one
up could clash with a real radio's.

The group call works: the FT2D plays the audio and shows the call sign, and hotspots accept it. Features that rely on
the radio ID might not work with it: possibly Group Monitor and the Name display. That is not tested.

**On receive, the DM-32UV shows the packed field as it came** (call sign and name run together, 10 characters) in
Home and Recent.

**Wires-X on a multimode hotspot.** This was seen with MMDVMHost and YSFGateway on a simplex MMDVM_HS hat with D-Star
and YSF both enabled, and again on a duplex hat with DMR and YSF:
- The first YSF transmission after a quiet spell loses its start. Voice is logged as "late entry".
- A Wires-X request lasts about 0.4 s and is lost entirely, so the radio reports "No answer from the node".
- The radio does transmit: its `ysf.tx_calls` counter rises.
- A request sent within the hotspot's mode hang (20 s) after any YSF transmission is answered.
- The FT2D's Wires-X button behaves the same way. After a quiet spell it was lost once, and arrived garbled once
  ("Unknown Wires-X command").
- This was not tested on a hotspot with only YSF enabled.

### Open decisions (owner's; nothing is changed until then)

- **A YSF source call sign setting** on the radio and in the web editor, which stored channels use too. 10 characters,
  so a Yaesu-style call sign plus name can be sent.
- **Splitting a received packed source** into call sign and name for display. Take the longest call-sign-shaped prefix
  and show the rest as the name. Use the ID database to settle ambiguous splits where there is one.
- **A Yaesu-style radio ID** with Radio-ID calls: done 2026-12-30 (`ysf-radio-id.patch`, the owner's choice). The ID is
  made as RadioFoundry makes it, from the chip's factory ID, and sent as the FT2D sends one in every recording here:
  call mode Radio-ID, five asterisks and the ID as the destination, the ID in Remarks 4. The FN 6 status record was
  already sent (the fork's, model code 0x2B, kept). Whether the FT2D then shows a name is still to be tried on air.
- **A longer lead-in before a Wires-X request** (for example 0.5 to 1 s of frames before the request), so that a
  multimode hotspot locks on before the request ends.
