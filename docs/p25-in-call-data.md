# What a P25 radio sends beside the voice: position and name

This is a record of what was seen on the air from a Motorola P25 portable on a conventional (not trunked) Phase 1
channel, directly and through a Motorola repeater, and how far each part is understood. It is the reference for the
firmware's P25 caller position ([location-sharing.md](location-sharing.md)) and for its reading of a caller's name
(section 5.1).

Everything in sections 1 to 6 comes from the owner's own receive-only recordings, read with `tools/p25_sniff`
([p25-capture.md](p25-capture.md)). No standard document, other decoder or other firmware was read. Section 7 is
different: it is what published documents say about other makers and the standard, with nothing recorded to check
it against. The examples
use made-up positions and `ss ss ss` for a radio ID: the recordings themselves hold a real position and real IDs
and are kept out of the repository.

Each statement is marked:

- **Confirmed**: seen repeatedly and checked against something independent (the radio's own display, or the same
  bytes on two paths).
- **Likely**: fits every observation, but there is no independent check.
- **Unknown**: seen, not understood.

## 1. Where the extra data rides

A P25 Phase 1 voice transmission is a header (HDU), then voice units alternating LDU1 and LDU2 (180 ms each), then
a terminator (TDU, or TDULC with link control). Besides the voice:

| Carrier | Size | What this radio put there |
|---|---|---|
| Link control (LC) in every LDU1 | 9 octets, every 360 ms | The normal group call word, alternating with a position word (section 2) |
| Low speed data (LSD) in every LDU1 and LDU2 | 2 octets, every 180 ms | A repeating message: a name, or a short message without one (section 3) |
| Encryption sync in every LDU2 | 12 octets | Clear: algorithm 0x80, key 0, message indicator 0. Nothing else |
| Header (HDU) | 15 octets | Talk group and "clear" only. Nothing else |
| Data packets (PDU) | | **None, ever**: not before, during or after a call |

So the position and the name are both inside the voice transmission. The standard's separate location data packet
(Tier 1) was not seen from this radio in any recording. **Confirmed** (about 1,800 LDU1 over five recordings, with
location and name on).

## 2. Link control

### 2.1 The normal word

```
octet  0   1   2   3   4   5   6   7   8
       00  00  so  00  tg  tg  ss  ss  ss
```

| Octet | Content |
|---|---|
| 0 | Link control format 0x00: group voice |
| 1 | Manufacturer ID 0x00: standard |
| 2 | Service options. `04` from the radio that shares its position, `00` from another radio on the same repeater. What bit 2 says is **unknown** here |
| 3 | 0 |
| 4-5 | Talk group |
| 6-8 | Source radio ID |

This is the standard word and the firmware already reads it.

### 2.2 The position word

```
octet  0   1   2   3   4   5   6   7   8
       06  90  fl  la  la  la  lo  lo  lo
```

| Octet | Content | Standing |
|---|---|---|
| 0 | Link control format 0x06 | Confirmed |
| 1 | Manufacturer ID 0x90 | Confirmed |
| 2 | Flag: `00` or `01` (section 2.3) | Values confirmed, meaning likely |
| 3-5 | Latitude, 24 bits, most significant octet first: degrees x 2^23 / 90 | Confirmed for north |
| 6-8 | Longitude, 24 bits, most significant octet first, two's complement: degrees x 2^23 / 180 | Confirmed for west |

- **Resolution**: one step is 90 / 2^23 degree of latitude, about 1.2 m, and 180 / 2^23 degree of longitude, about
  2.4 m at the equator.
- **Checked against the radio's display**: the decoded position agreed with the radio's own location screen to
  about 2 m in longitude and to the last digit shown (a thousandth of a minute) in latitude.
- **Example** (made up): 40.0 N, 75.0 W is `06 90 00 38 E3 8E CA AA AB`. Latitude 40 x 2^23 / 90 = 3728270 =
  0x38E38E. Longitude -75 x 2^23 / 180 = -3495253, in 24 bits 0xCAAAAB.
- **South and east**: not seen. Latitude is assumed to be two's complement like longitude. **Unknown** until a
  recording from the southern hemisphere, or one from east of Greenwich, says otherwise.
- **No sender**: the word has no radio ID. The sender is the source of the normal word of the same transmission.
- **No speed, course, altitude or time**: nothing that could be one of them was seen in any carrier.

### 2.3 The flag octet

| Value | Seen when |
|---|---|
| `00` | Outdoors. The position differed by a few meters from one transmission to the next |
| `01` | Indoors with no GPS fix, where the radio is known to send its last position. Also in some outdoor transmissions |

**Likely**: `00` is a current fix and `01` is the last known position. Every `01` observation fits "the fix was
not current when the transmission began", including the outdoor ones, where the position sent was a new one but
could have been the last fix before a dropout. A later session added weight: two radios side by side indoors, their
owner stating that neither had a current fix, both sent `01` in every word of every transmission (five recordings),
each with a position that did not move. It is still not proven: the two states have not been recorded back to back
from one radio. Other values of the octet were never seen.

The firmware ignores the flag, so it shows a last known position as if it were current. Once the meaning is
settled the call line should say so (or leave the range out).

### 2.4 Cadence

- LDU1 link control **strictly alternates**: normal word, position word, normal word, and so on, starting with the
  normal word. A position goes out every 720 ms for the whole transmission. **Confirmed** (158 intervals of
  0.720 s in one recording).
- The position **does not change within a transmission**, in transmissions up to 59 s. Whether the radio latches
  it at key-up or simply was not moving is **unknown**.
- A radio that does not share its position sends the normal word in every LDU1. **Confirmed** (a second radio on
  the same repeater).

### 2.5 The repeater's terminator word

The portable ends a transmission with a plain TDU. The repeater ends what it repeats with a TDULC carrying:

```
octet  0   1   2   3   4   5   6   7   8
       0F  90  10  00  00  xx  ss  ss  ss
```

| Octet | Content | Standing |
|---|---|---|
| 0 | Link control format 0x0F | Confirmed |
| 1 | Manufacturer ID 0x90 | Confirmed |
| 2-4 | `10 00 00` in every sample | Unknown |
| 5 | Varies from one transmission to the next | Unknown, see below |
| 6-8 | Radio ID of the station that was talking | Confirmed |

Octet 5: `F9` and `FA`, and once `CA`, for the portable under test, and `B9`, `C9`, `D8`, `D9`, `E8`, `E9`, `F8`
for another station. The radio under test usually had the highest values, so a received signal reading at the
repeater is a guess. The low nibble was only ever 8, 9 or A, which a plain signal reading would not explain.
**Unknown**.

The word is added by the repeater: it is not in the portable's own transmission. **Confirmed** (recorded on the
repeater's input and on a direct channel).

## 3. Low speed data

Two octets in each LDU, in the order sent (LDU1, LDU2, LDU1, ...), form a byte stream. The radio that shares its
position sends a repeating message in it. A radio that does not sends `00 00` in every LDU. **Confirmed.**

### 3.1 The name message

```
02  08  c1  c2  c3  c4  c5  c6  c7  c8  k1  k2
```

| Octet | Content | Standing |
|---|---|---|
| 0 | `02` | Seen in every name message. Read as a message type: likely |
| 1 | `08` | Read as the number of characters: likely (no other length seen) |
| 2-9 | Eight characters, plain 8-bit ASCII, padded on the right with spaces (0x20) | Confirmed: a six-character name programmed in the radio was read back letter for letter |
| 10-11 | Two check octets: Reed-Solomon parity over octets 1 to 9 (below) | Confirmed |

- **Period**: 12 octets is six LDUs, so the name repeats every 1.08 s, with no gap between copies. A receiver needs
  a little over one second of voice for one whole copy. Transmissions shorter than that deliver only pieces.
- **Alignment**: the message begins in the first LDU1 after the header.
- **A blank name** is sent as eight spaces: `02 08 20 20 20 20 20 20 20 20 81 FA`.
- **Through the repeater**: the octets come out unchanged. **Confirmed** on pieces of the message (the
  transmissions of that test were too short for a whole copy).
- **Which channels**: the name message was sent on a direct (talkaround) channel. Whether it is a setting of the
  channel, of the radio's personality or of the radio as a whole is **unknown**.

**The check octets. Solved** (seven samples from two radios; the names themselves are in the private notes).
They are Reed-Solomon parity:

| Point | Value |
|---|---|
| Symbols | The octets, as elements of GF(256) with field polynomial `0x11D` (x^8 + x^4 + x^3 + x^2 + 1) |
| Data | The nine octets `08 c1 ... c8`, the first the highest power. Octet 0 (`02`) is not covered |
| Generator | x^2 + 6x + 8 = (x + 2)(x + 4): the two-parity-symbol code with roots at the field's generator and its square |
| Parity | The remainder of data(x) * x^2 divided by the generator: two octets |
| On the air | That remainder as it is: octet 10 the first of them, octet 11 the second. Octets 1 to 11 are then a codeword: evaluated at 2 and at 4 it gives zero |

Worked example: `08` and `N0CALL` and two spaces give the remainder `63 B7`, so the message is
`02 08 4E 30 43 41 4C 4C 20 20 63 B7`. Eight spaces give `81 FA`, as recorded.

How it was found: names one and two bits apart in the last character changed the check by `06 08` and `0C 10`; a
high bit apart, by `9D 3A`, which is `06` and `08` each multiplied by x^6 in that field; the character before it
weighs `1C 30`, which is x^3 reduced by the generator above. Three samples fix the parameters. The other four
agree, among them the blank name and a name from the second radio, so the check does not depend on the radio.

A first form of this result covered all ten octets and added a constant, `F5 3A`. That constant is exactly what
the octet `02` would contribute to the remainder, so adding it only took octet 0 out again. There is no constant.

| Still open | |
|---|---|
| Why octet 0 is left out | Unknown. It reads as a message type in front of a protected body (length, text, parity), but only the value `02` was seen |
| Whether the radio corrects errors with it or only checks | Unknown. Two parity symbols can correct one bad octet or detect two |
| Other lengths | Only `08` was seen: the formula is confirmed for the 12-octet message only |

What this allows: accept a name from one copy whose check holds, correct one bad octet, and send a name another
radio accepts. The first and the third are built (section 5); correcting is not: a copy with a bad octet is
dropped and the next one is used.

**A receiving radio shows it.** The owner saw two Motorola portables show each other's name on a direct (simplex)
channel. **Confirmed** by the owner, by eye; models and firmware versions are still to be added here. That the name
came from this message is **likely**, not checked on those calls: on a direct channel there is no infrastructure to
add a name, and the recordings above, also on a direct channel, carried the name only here.

### 3.2 The short message

On the repeater channel the same radio sent a different stream, with a period of seven octets:

```
82  88  F1  70  AA  AA  AA
```

| Octet | Content | Standing |
|---|---|---|
| 0-1 | `82 88`: the name message's `02 08` with the top bit of each octet set | Unknown. A guess: the same message type with "no text follows" |
| 2-3 | `F1 70`, the same in every copy | Unknown. By position they would be check octets |
| 4-6 | `AA AA AA` | Likely filler |

- The period is odd, so the message does not stay lined up with LDU pairs: successive LDUs carry `82 88`, `F1 70`,
  `AA AA`, `AA 82`, `88 F1`, `70 AA`, `AA AA`, and again.
- It passed through the repeater unchanged. **Confirmed** (several hundred LDUs).
- It carries no name in any text encoding tried (8-bit, 7-bit and 6-bit characters, either bit order, inverted).

## 4. Other observations

| What | Seen | Standing |
|---|---|---|
| Network access code | The portable sent one NAC on the repeater's input and the repeater sent a different one on its output; on the direct channel the portable sent the repeater's output NAC | Confirmed. A receiver set to one NAC for both directions would miss one of them |
| Deviation | The portable measured at the nominal 1.8 kHz; the repeater's output measured about 1.4 times wider on the same receiver and tool | Measured with an uncalibrated receiver: likely |
| Start of a repeated transmission | The repeater's output often begins with an LDU, the header having gone by before its transmitter came up | Confirmed. A receiver must enter late |
| Repeater hang time | Several seconds of plain TDUs after each transmission, about 67 a second | Confirmed |

## 5. What the firmware does with this

| Part | Firmware |
|---|---|
| Position word (2.2) | Read, behind `CONFIG_P25_GPS`: the caller's distance and bearing on the call line. The flag is ignored. Host tested; not yet tried on a radio |
| Sending a position | Not built. The format is known well enough; which flag value to send, and service options bit 2, are open |
| Name message (3.1) | Read, behind `CONFIG_P25_ALIAS` (section 5.1): the caller's name on the call line. Host tested; not yet tried on a radio |
| Sending a name | Built, behind `CONFIG_P25_ALIAS`: the radio name in this message, on a stored conventional channel whose talker alias bit is set, off by default, never in an encrypted call (tree's `docs/spec/p25.md` 4.2). Host tested; not yet tried on the air |
| Short message (3.2), terminator word (2.5) | Ignored, as before. The short message is told apart from the name message by its first octets and gives no name |

### 5.1 How the name is read

The firmware's side is specified in the tree's `docs/spec/p25.md` 4.2. In short:

| Point | What the firmware does |
|---|---|
| Collector | `core/p25/p25_lsd.c`, 11 bytes of state. It takes the two low speed data octets of each LDU in order and looks for `02 08`, eight characters and two check octets, starting at any octet (a late entry, or a repeater's output that starts in the middle of a copy) |
| Acceptance | All eight characters printable ASCII (`0x20` to `0x7E`), not all spaces, and one whole copy whose check octets are right (computed again from octets 1 to 9 as in 3.1: a zero syndrome). Until 2026-12 it took two agreeing copies instead |
| Time to a name | One copy is 6 LDUs: 1.08 s from the header, up to 2.1 s after a late entry. A shorter transmission shows no name |
| Bad or missing octets | Low speed data that failed their own code are not used. They, and a lost LDU (seen as two LDUs of one kind in a row), drop what was collected, and the search starts again. A name already accepted stays |
| Whose name | The current call's source, as with the position: held until the call's own link control named the source, cleared when the next call starts, kept with the last call heard |
| Blank name (eight spaces), zeros, the short message | No name |
| Encrypted and trunked calls | The same: the low speed data are in the clear and the call layer is shared. An encrypted call that is not played shows why on the screen, not who; the name is still in the radio's view of the call |
| On the screen | Before the ID: "N0CALL ID 3101234 > TG 7", with a position "N0CALL ID 1234 > TG 7 12.3 km NE". Where the line is too narrow for all of it, its forms take turns of 3 s (the name first, then the ID, then where the call goes if neither had room), so nothing is dropped for good. Settings > Talk & listen > Show talker alias turns it off |
| Contact names | The caller's unit ID is also looked up in the contact list. With both, the line shows the sent name first and the contact's name in the ID's place ("N0CALL Joe > TG 7"), as DMR shows a talker alias beside the contact; with no name sent, or Show talker alias off, the contact alone |
| `tools/p25_sniff` | Prints `LSD name "..."` with the check octets at the LDU where the firmware's collector accepts a name, and lists each name once under `LSD name` in `--summary` |

Not verified on the air: the collector was tested with made-up names and their computed check octets. The first
check against a real radio is to run a recording with a name through `tools/p25_sniff` and compare the line it
prints with the name programmed in the radio. For sending, the check is the reverse: a Motorola radio on the
channel shows our name.

## 6. What would close the open points

| Open point | The recording that would settle it |
|---|---|
| Whether octet 0 is a message type outside the name check | Another message type in the low speed data, or a name of another length |
| The flag octet | One radio, two transmissions a minute apart: one with a GPS fix shown on the radio, one without (indoors both radios sent `01`: 2.3) |
| Position latched at key-up or not | One transmission of 30 seconds from a moving vehicle |
| Speed and course | The same recording: anything in any carrier that changes with speed |
| South and east | A recording from there, or the format's owner |
| Terminator octet 5 | The same radio keyed at low and at high power from one place |
| What a radio without any fix since power-up sends | Power the radio up indoors and key it |
| Service options bit 2 | The same radio with location sharing switched off |
| Whether other makes read these | A second make of radio listening on the channel |
| An L3Harris name or position (section 7.2) | An L3Harris radio with in-band alias on, one transmission of ten seconds on a conventional channel, recorded directly. Then the same with a second name |
| The standard location packet (section 7.3) | A Kenwood radio with "PTT Release (GPS Report)" on and a target ID set: record 15 seconds past the end of the voice |

## 7. Other makers and the standard

Nothing in this section was recorded. It was collected in November 2026 from makers' manuals and service notices,
from the standards body's announcements, and from what people who write receivers for these signals say in public
prose. No decoder or firmware source was opened, and the standard's text (it is sold, not published) was not read.
The marks used here:

- **Documented**: a maker's or the standards body's own document says it.
- **Reported**: said by a third party, not checked. Good enough to know where to look in a recording; **not** good
  enough to build from. Under this project's rules the firmware reads a format only after the owner's own
  recordings show it.
- **Not found**: looked for, nothing usable.

### 7.1 Summary

| Maker | Name | Position | Readable by the firmware today |
|---|---|---|---|
| Motorola, conventional | Low speed data message (section 3.1) | Link control word `06 90` (section 2.2) | Yes, both |
| Motorola, trunked ("talker alias") | Link control words under manufacturer ID `0x90`, several per name, text not in the clear (7.4) | The same `06 90` word is reported on trunked voice channels | Name no. Position likely, never tried |
| L3Harris ("in-band alias", "in-band GPS") | Link control words under manufacturer ID `0xA4`, up to 14 characters (7.2) | Link control words under `0xA4` (7.2) | No |
| Kenwood NX-5000 series | None of its own on P25 found (7.3) | The standard's location data packet after the voice, not inside it (7.3) | No. The firmware has no P25 data packet receive |
| Kenwood Viking (EF Johnson) | None of its own. Reads the L3Harris one on trunked systems (7.3) | Reads Motorola's and L3Harris's on trunked Phase 1 (7.3) | |
| The standard | "User Alias", added in 2023 (7.5) | "Location on PTT", added in 2023 (7.5); and the older Tier 1 data packet | No |

### 7.2 L3Harris

| Point | What is known | Standing | From |
|---|---|---|---|
| The feature exists on conventional channels | "If an in-band alias for the transmitting radio/console is sent to the receiving radios, the receiving radios display that alias instead of the Unit ID". The name takes turns on the display with the talk group name | Documented | XL Converge portable operator's manual, rev. AG, "Receive a Group Call" |
| Manufacturer ID | `0xA4` | Documented (Kenwood's manuals and service notices name it "MFID A4 [Harris]") | Kenwood NX-5000 function reference; Viking 24.1 notice |
| Length of a name | Up to 14 characters | Documented, by a second maker that reads it | Viking 24.1 notice |
| Where it rides, Phase 1 | Manufacturer-specific link control words, a "header" word and "text" words, the name split over several | Reported | Receiver authors' forum posts and package notes |
| Link control opcodes, Phase 1 | Name: "50 to 53". Position: "42/43". Probably decimal, which would be `0x32` to `0x35` and `0x2A`, `0x2B`. Which of the four name opcodes is the header, and how the text is cut, is not stated | Reported, and the number base is a guess | One receiver package's notes |
| The same on Phase 2 (TDMA) | A MAC message, opcode `0x28` under `0xA4`. One example seen in a forum post: `A8 A4 11` then the characters as plain 8-bit ASCII (`54 52 45 4E 2D 33 34 33` = "TREN-343"). `A8` would be `0x80` + `0x28`; `11` (17) is probably the message length | Reported; the reading of `A8` and `11` is ours | Forum posts |
| Character coding on Phase 1 | | Not found. The Phase 2 example is plain ASCII, which suggests the same |
| Check value on the name | | Not found |
| Layout of the position words | Two opcodes suggests one word is too small for what is sent (latitude, longitude and more, or finer steps than Motorola's 24 + 24 bits) | Not found; the suggestion is ours |
| Position as a separate product feature | "In-Band GPS", a licensed option on the XL series; the same manual's feature table has a separate "Radio-to-Radio GPS Updates using P25 Tier 1 Location Services" | Documented | XL operator's manuals |
| Whether a Motorola radio reads these, or an L3Harris radio reads Motorola's | | Not found |

What this means for a recording: an L3Harris radio on the repeater would show in `tools/p25_sniff` as LDU1 link
control lines marked `** MFID A4: MANUFACTURER-SPECIFIC **`, their first octet most likely one of the values above,
taking turns with the normal word as Motorola's position word does. The steps of
[p25-capture.md](p25-capture.md) apply unchanged: two names and two known places are enough to read the layout.

### 7.3 Kenwood

Kenwood sells two P25 lines, and they differ.

**NX-5000 series** (function reference for P25, firmware 5.30):

| Point | What the manual says | Standing |
|---|---|---|
| A name sent over the air on P25 | Nothing. The words "talker alias", "over-the-air alias" and "Soft ID" do not occur in the P25 function reference. The radio shows a caller's name from its own programmed list. (Kenwood's brochures list "Over-the-Air Alias" for the series without saying for which mode; it is a known feature of its NXDN mode.) | Documented by absence |
| Position on a conventional channel | Sent "using Tier 1 Location Service compliant with TIA-102.BAJB and the P25 CAI": the standard's data packet, to a programmed target ID ("If GPS Target ID is not configured, no GPS data will be sent") | Documented |
| When | On a key, on a timer, on power on and off, in an emergency, by distance traveled, and "when the PTT switch is released after the communication ends" | Documented |
| So where is it on the air | After the voice transmission has ended, as a packet of its own. Nothing is added to the voice | Follows from the above |
| No fix | "GPS data is not sent in the non-positioning state" | Documented |
| Encryption | The position packet "will not be encrypted" even on an encrypted channel | Documented |
| Other makers' formats | Only for trunked group regrouping: "Super Group Call (MFID90)" and "Super Group Call (MFIDA4)". Nothing for names or positions | Documented |
| Trunked systems | Position by the Tier 2 service, through the system's data channel | Documented |

**Viking series** (EF Johnson; subscriber software 24.1, May 2024):

| Point | What the notice says | Standing |
|---|---|---|
| Name | "Radios can receive 14-character user aliases during voice calls on MFID A4 [Harris] Phase 1 and Phase 2 P25 systems that support this feature." Listed under P25 trunking. The radio stores the name in its call list | Documented. Receive only as worded |
| Position | "Location on PTT for P25 Phase I systems with MFIDs 90 [Motorola] and A4 [Harris] is now supported." Listed under P25 trunking. The 25.1 release (March 2025) is reported to extend it to Phase 2 | Documented; 25.1 reported |
| Motorola's names | Not mentioned. A forum post says the Viking does not read Motorola's and that Motorola's is called "Soft ID" | Reported |
| On conventional channels | Not mentioned for either feature | Not found |

So Kenwood has no in-call name or position format of its own on P25. The Viking reads the two big makers' formats;
the NX-5000 uses the standard packet. Two things follow for this project:

- "Location on PTT" with "MFID 90" is very likely the maker's name for the word of section 2.2. That is the first
  outside sign that the word is one others read too.
- A Kenwood NX-5000 near the receiver would send exactly the packet [p25-capture.md](p25-capture.md) was first
  written to look for, and `tools/p25_sniff` already dumps packets. The firmware cannot receive one.

### 7.4 Motorola on trunked systems

For contrast with section 3.1. All of it **reported**, from receiver authors' write-ups; none of it was seen in the
owner's recordings, which were conventional.

| Point | Reported |
|---|---|
| Carrier | Link control under manufacturer ID `0x90`: opcode `0x15` a header (talk group, a sequence number, the count of blocks to follow, a format), then opcode `0x17` data blocks of 44 bits each |
| Where | Mostly in the terminator's link control (TDULC), not in LDU1. On Phase 2 in a MAC message during the hang time |
| Content | The sender's full ID (system and unit), then the name as 16-bit characters, then a 16-bit check value |
| In the clear? | No. The name's octets are scrambled; write-ups disagree on whether the scrambling is fully worked out |
| Relation to section 3.1 | A different mechanism. The owner's radio put its 8-character name in the low speed data in plain ASCII. Whether one radio can send both, and which a given radio setting selects, is unknown |

The repeater's terminator word of section 2.5 (`0F 90 ...`) is not one of these opcodes.

### 7.5 The standard

**Doubtful (2026-12).** RadioFoundry pull request #977 decodes link control `0x15` and `0x17` under manufacturer ID
`0x90` as the Motorola multi-block alias of 7.4, and treats as "the standard" alias a two-part form under `0xA4`
(opcodes `0x32` to `0x35`), not anything under a standard manufacturer ID. That contradicts the "Opcodes of the
standard alias" row below. Neither side has read the standard's text. See
[p25-soft-id-pr977-review.md](p25-soft-id-pr977-review.md) 3.

| Document | What it is | Standing |
|---|---|---|
| TIA-102.AABF-D-2, "Link Control Word Formats and Messages, Addendum 2, User Alias" (2023, 14 pages) | "Adds new messages in support of the User Alias functionality": a standard name in link control. A companion addendum adds the trunking procedures | Documented that it exists. Its content was not read |
| TIA-102.AABF-D-1, "... Addendum 1", Location on PTT (2023) | "Adds new messages in support of the Location on PTT" | The same |
| TIA-102.AABF-E | A new edition of the link control standard, announced as started in January 2026 | Documented |
| TIA-102.BAJB | Tier 1 location service: the data packet Kenwood's NX-5000 sends | Documented by Kenwood's manual |
| Opcodes of the standard alias | One write-up gives `0x15` (header: character set and length), `0x16` and `0x17` (two fragments) under the standard manufacturer ID, and another says Motorola systems do not use the standard form | Reported, and the sources do not agree with each other. **Doubtful**: #977 reads `0x15`/`0x17` under `0x90`, not a standard ID (see above) |
| Whether any radio sends the standard forms | | Not found. No maker's document read here claims it |

Before 2023 the standard had no in-call name or position at all, which is why each maker has its own. The
standard forms are the ones a firmware like this should prefer to send, once their content is known from a
lawful source or from a radio that sends them.

### 7.6 Manufacturer IDs

The manufacturer ID is octet 1 of a link control word when octet 0 says the word is not a standard one, and it
appears in a few other places (the header's MFID field, data packets, trunking messages). Only the IDs below are
written here, each with a source this project may use.

| ID | Owner | Standing | From |
|---|---|---|---|
| `0x00` | Standard format | Documented | Zetron P25 training guide TG-001, printed page 28 ([protocol.md](protocol.md)) |
| `0x01` | Standard format (a second standard value) | Documented | The same page |
| `0x90` | Motorola | Documented ("MFIDs 90 [Motorola] and A4 [Harris]"); also the ID on the words of 2.2 and 2.5, recorded from Motorola radios | Viking 24.1 notice; owner's recordings |
| `0xA4` | Harris, now L3Harris | Documented, the same sentence; Kenwood's NX-5000 manual names `MFIDA4` too | Viking 24.1 notice; NX-5000 function reference |

- **The full list** is in TIA-102.BAAC, "Common Air Interface Reserved Values". The current revision, BAAC-D, is
  on the Project 25 Steering Committee's list of standards accepted in April 2025. It is sold by TIA and was not
  read here. No public copy of its table was found.
- **Other lists exist** but are not used here. Some are inside the source code of GPL decoders, which this project's
  clean-room rule forbids reading (`AGENTS.md` rule 1 in the tree); others are third-party pages not checked
  against the standard. An ID from such a list goes into this table only after it is confirmed from a usable
  source, or from a recording of a radio of that maker.
- **What the firmware does with the ID**: in the header and in trunking blocks it takes `0x00` and `0x01` as
  standard. In link control it reads a standard word only under `0x00`, and of the manufacturers' words only the
  position word of 2.2 (`06 90`); every other word is passed over, `0x01` included. `tools/p25_sniff` prints every
  manufacturer-specific word with its ID, whatever the ID.

### 7.7 Sources

Read in November 2026. Makers' documents: Kenwood "NX-5000 series function reference, P25" (version 5.30);
EF Johnson field software notice FSN-0524-VIKING-33 "Viking Subscriber Software 24.1 General Release"; L3Harris
"XL Converge Series Portable Radios Operator's Manual" 14221-1800-2000 rev. AG. Standards body: TIA's
announcements of the two addenda and the Project 25 lists of approved standards (among them P25 SC 25-04-001,
April 2025, for TIA-102.BAAC-D); the Zetron P25 training guide TG-001 rev. 5-0-0 for the standard IDs. Third parties: forum posts at
forums.radioreference.com and prose write-ups by receiver authors, used only for the rows marked "reported".
The forum threads themselves could not be opened by the tools used; what is quoted from them comes from search
excerpts, which is one more reason those rows are not to be built from.
