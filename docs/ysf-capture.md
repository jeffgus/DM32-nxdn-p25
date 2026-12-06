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

The narrow deviation is the firmware's design (`docs/spec/ysf.md` in the patched tree: V/D-1 and DN use Narrow);
changing it is an open decision.
