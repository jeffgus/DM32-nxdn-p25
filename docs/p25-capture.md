# Recording a P25 radio that sends its position

This page is the procedure for learning how a P25 radio sends its position: record the radio on the air with an
RTL-SDR, run the recording through `tools/p25_sniff`, and compare what is on the air with location on and with
location off. It was written before the format was known, and the questions below are left as they were asked.

The procedure has since been run. What it found is next; the firmware now reads that format (the P25
section of [location-sharing.md](location-sharing.md)). The procedure stays for the next radio: another model,
another maker, or a radio that sends a data packet.

## What was found

From the owner's own over-the-air recordings of a Motorola radio, some of them through a repeater. No recording,
position or radio ID is kept in the repository.

| Question | Answer |
|---|---|
| A data packet, or inside the voice? | Inside the voice. No packet (PDU) was seen in any recording |
| Where in the voice? | The link control of LDU1. A manufacturer-specific word, format `0x06` with manufacturer ID `0x90`, takes turns with the call's own word: every second LDU1, a position every 0.72 s for the whole transmission |
| The layout | Octet 2 a flag (`0x00` or `0x01`). Octets 3 to 5 the latitude, degrees x 2^23 / 90. Octets 6 to 8 the longitude, degrees x 2^23 / 180, two's complement. 24 bits each, most significant octet first, about 1.2 m a step |
| How it was confirmed | The decoded position against the radio's own display: the same to about 2 m. West longitudes are negative |
| Whose position? | The word has no sender ID: the sender is the source in the call's own word |
| A radio not sharing its location | Only the call's own word, in every LDU1 |
| Through the repeater | The word came through unchanged |
| Speed, course, altitude | None, anywhere |
| Still open | The flag octet (it changed between transmissions, no pattern found). South latitudes (none recorded; assumed two's complement). What is sent without a fix. A second word of the same manufacturer in the repeater's terminator: `0F 90 10 00 00 xx` and the source ID, `xx` varying |

The tool now names the word in its dump ("position of the sender", with the flag and the place in degrees and
decimal minutes), using the firmware's own decoder. The firmware side: `CONFIG_P25_GPS`, `build/current/docs/spec/p25.md` 4.1.

## What is not known

Say these out loud before starting, so a recording that shows nothing is not a surprise:

- Whether the radio sends a data packet at all, or hides the position inside the voice (in the link control words
  or the low speed data), or both.
- If it is a packet: which Service Access Point (SAP) it uses, whether the payload is NMEA text, and whether it is
  sent before the voice, after it, or on its own.
- Whether the repeater passes data packets on to its output. It may regenerate the voice and drop everything else.
  That is why the radio is recorded directly as well.
- Whether the tool reads a real radio's signal as well as it reads its own test signal.

## What is needed

- An RTL-SDR and a computer with `rtl_sdr` (the `rtl-sdr` package). It only receives.
- The radio that sends location, set up for the repeater, and its programming software or a printout of its
  settings.
- A second way to know the true position: a phone or a GPS receiver showing latitude and longitude.
- Distance or attenuation between the radio and the RTL-SDR. A hand-held a meter away overloads the receiver, and
  an overloaded recording does not decode. Use the radio's low power, stand 10 m or more away, and take the antenna
  off the RTL-SDR or use a short piece of wire. Never connect the radio's antenna socket to the RTL-SDR without
  60 dB or more of attenuators rated for the power: it can destroy the receiver.
- A notebook, or a text file `notes.txt` next to the recordings.

Transmit only where the license and the repeater's owner allow it. Record your own transmissions; stop the
recording when others are talking.

## Recording

Record I/Q, not audio: I/Q keeps everything, and the tool can be run again on it with other settings.

```
rtl_sdr -f 445500000 -s 240000 -g 20 01-off-out.iq
```

- `-f` is the frequency in Hz: the repeater's output, or its input (what the radio transmits on) for the direct
  recordings. Put the signal at the center. If the dongle's frequency error is known, add `-p` with it in ppm.
- `-s 240000` is what the tool expects by default. 1200000 also works. Tell the tool the same number.
- `-g` is the gain in dB. Give a number; without `-g` the gain is automatic and may pump. Start at 20. After a
  first try, the tool's last lines say how much of the input was at full scale: it should be 0.0%. If it is not,
  lower the gain or add distance. If the tool finds nothing, raise it.
- Stop with Ctrl-C.
- Size: 480 kB a second, about 29 MB a minute. Keep each recording to a minute or two.

The alternative, when I/Q is not possible, is `rtl_fm`:

```
rtl_fm -f 445500000 -M fm -s 48000 -g 20 01-off-out.s16
```

That is 96 kB a second, about 6 MB a minute. Do not add squelch (`-l`), de-emphasis (`-E deemp`) or a resample
rate (`-r`): each of them changes the signal the tool needs.

## The recordings to make

Each one twice where it can be done: once on the repeater's **output** frequency (file name ends `-out`) and once
on the repeater's **input** frequency, hearing the radio directly (`-in`). Two RTL-SDRs do both at once; with one,
do the set twice. If the radio can talk direct without the repeater (talkaround), one extra `-direct` recording of
number 2 is worth having.

Leave 5 seconds of nothing at the start, 10 seconds between transmissions and 15 seconds after the last one: a
packet may come late.

| File | What to do | Why |
|---|---|---|
| `01-off` | Location sending off in the radio. Three transmissions of about 5 seconds | The baseline: everything in it is not position |
| `02-on-a` | Location on. Stand still at position A with a GPS fix. Five transmissions of about 5 seconds | What is new compared with `01-off` is the candidate. Five copies show what is constant |
| `03-on-b` | The same at position B, a known distance and direction from A (500 m or more, straight north or east is easiest) | The bytes that change between A and B are the position, and the known distance says how they are scaled |
| `04-moving` | Walking or driving, a transmission every 15 seconds, for two minutes | Speed and course, if they are sent, and how often the position updates |
| `05-long` | One transmission of 60 to 90 seconds | Whether the position repeats during a call, and how often |
| `06-release` | Transmissions of 1, 5 and 15 seconds, with 15 seconds of silence after each | The standard's packet is said to go out when the PTT is released: this shows what follows the voice, and when |
| `07-manual` | If the radio has a "send location" or status function: use it three times without talking | A position with no voice call around it |
| `08-emergency` | If the radio has an emergency button, and only with the repeater owner's consent | It may send the position in another form. An emergency alarm can alert other people: do not press it without asking |

So with both frequencies the files are `01-off-out.iq`, `01-off-in.iq`, `02-on-a-out.iq` and so on.

## What to write down

For the whole session, once:

- The radio's make, model and firmware version.
- How location is set up in it, word for word from the programming software: the trigger (on PTT, on PTT release,
  interval), the target ID it sends to, any "tier" or "format" setting, and anything else on that page.
- The radio's unit ID, the talk group, the NAC, and the repeater's input and output frequencies.
- The RTL-SDR command used.

For each recording:

- The file name and the time it started (UTC, to the second if possible).
- The true position from the second GPS, in the form it shows (and say which form: decimal degrees, or degrees and
  minutes).
- Whether the radio showed a GPS fix. Without a fix a radio may send nothing, or zeros.
- When each PTT was pressed and released, in seconds from the start of the recording, roughly.

## Running the tool

Build it once (it needs the firmware tree in `build/current`):

```
make -C tools/p25_sniff
make -C tools/p25_sniff check
```

Then, for each recording:

```
tools/p25_sniff/p25_sniff --iq-u8 --rate 240000 02-on-a-out.iq > 02-on-a-out.txt
tools/p25_sniff/p25_sniff --iq-u8 --rate 240000 --summary 02-on-a-out.iq > 02-on-a-out.summary.txt
```

For an `rtl_fm` file use `--fm-s16 --rate 48000` instead.

The dump has one record for each data unit, with its time in seconds from the start of the file. The last lines
are totals. Check them first:

- `units:` should show an HDU, LDUs and a TDU or TDULC for each transmission.
- `signal:` the deviation should be near 1800 Hz and the sync fit under about 0.3 (smaller is cleaner). The offset
  is how far the signal was from the center; up to about 4 kHz is fine.
- `values at full scale` should be 0.0%.
- If nothing was decoded, the tool says where the strongest signal sits. If that is more than a few kHz from the
  center, run it again with `--offset` and that number.

What to look for, comparing `02-on-a` with `01-off` (the two `--summary` files side by side, or `diff`):

- Any `PDU` record. Its header, every data block in hex and as text, and a line starting `NMEA sentence` if the
  payload holds one with a valid checksum.
- Lines marked `** LCO NOT KNOWN TO THE FIRMWARE **` or `** MFID ..: MANUFACTURER-SPECIFIC **`: link control words
  the firmware does not read. A position inside the voice would be one of these.
- Lines that say `position of the sender`: the word found with this procedure, read by the firmware's decoder.
  Compare the place it prints with the second GPS.
- `LSD` values other than `00 00`, and lines that say `LSD name "..."`: a name read from them by the firmware's
  collector, printed where a whole copy of the name message came in with its check octets right
  ([p25-in-call-data.md](p25-in-call-data.md) 3.1).
- `TSDU` records and records with an unknown DUID.

## What to send back

- `notes.txt`.
- For every recording: the dump, the `--summary` output, and a third run with `--raw` (it adds every unit's
  symbols, so a unit can be read again by hand).
- The recordings themselves if they are small (I/Q is mostly noise and compresses poorly). The ones that matter
  most are `01-off`, `02-on-a`, `03-on-b` and `06-release`.

## Limits of the tool

- Its self-test uses only signals built by the firmware's own P25 code: it proves the two agree with each other,
  not that either agrees with a real radio. It has since read real recordings, some of them through a repeater.
- A packet's header fields beyond format, SAP, manufacturer ID and block count, and the CRC-32 it tries, are from
  memory of the standard and marked as unverified in the dump. The raw octets are always printed, so nothing is
  lost if a guess is wrong.
- It reads P25 Phase 1 (FDMA, C4FM) only, one channel at a time, and does not follow a trunked system.
- It does not decode the voice or decrypt anything. If the radio encrypts, the packet's payload may be encrypted
  too.
