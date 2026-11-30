# What a P25 radio sends beside the voice: position and name

This is a record of what was seen on the air from a Motorola P25 portable on a conventional (not trunked) Phase 1
channel, directly and through a Motorola repeater, and how far each part is understood. It is the reference for the
firmware's P25 caller position ([location-sharing.md](location-sharing.md)) and for its reading of a caller's name
(section 5.1).

Everything here comes from the owner's own receive-only recordings, read with `tools/p25_sniff`
([p25-capture.md](p25-capture.md)). No standard document, other decoder or other firmware was read. The examples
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
could have been the last fix before a dropout. It is not proven: a recording of the two states back to back, with
the radio's GPS indicator written down, would settle it. Other values of the octet were never seen.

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
| 10-11 | Two check octets that depend on the text | Unknown formula |

- **Period**: 12 octets is six LDUs, so the name repeats every 1.08 s, with no gap between copies. A receiver needs
  a little over one second of voice for one whole copy. Transmissions shorter than that deliver only pieces.
- **Alignment**: the message begins in the first LDU1 after the header.
- **A blank name** is sent as eight spaces: `02 08 20 20 20 20 20 20 20 20 81 FA`.
- **Through the repeater**: the octets come out unchanged. **Confirmed** on pieces of the message (the
  transmissions of that test were too short for a whole copy).
- **Which channels**: the name message was sent on a direct (talkaround) channel. Whether it is a setting of the
  channel, of the radio's personality or of the radio as a whole is **unknown**.

**The check octets.** Two text values are known: eight spaces give `81 FA`, and one six-character name (in the
private notes) gives its own pair. Two samples leave two 16-bit polynomial codes that both fit (polynomial 0x39F5
with the octets taken as they are, and 0x6611 with the result bit-reversed and byte-swapped), and neither is a
well-known one, so both are probably coincidences. Simple sums do not fit. One more recording with a third text
would decide between candidates or rule both out. **Unknown.**

What can be done without them: read a name and show it, accepting it only when two successive copies agree.
What cannot: send a name another radio would accept.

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
| Sending a name | Not built. It needs the check octets |
| Short message (3.2), terminator word (2.5) | Ignored, as before. The short message is told apart from the name message by its first octets and gives no name |

### 5.1 How the name is read

The firmware's side is specified in the tree's `docs/spec/p25.md` 4.2. In short:

| Point | What the firmware does |
|---|---|
| Collector | `core/p25/p25_lsd.c`, 13 bytes of state. It takes the two low speed data octets of each LDU in order and looks for `02 08`, eight characters and two check octets, starting at any octet (a late entry, or a repeater's output that starts in the middle of a copy) |
| Acceptance | All eight characters printable ASCII (`0x20` to `0x7E`), not all spaces, and two whole copies directly one after the other the same in all their octets, check octets included. Agreement of two copies stands in for the check formula, which is unknown |
| Time to a name | Two copies are 12 LDUs: 2.16 s from the header, up to 3.2 s after a late entry. A shorter transmission shows no name |
| Bad or missing octets | Low speed data that failed their own code are not used. They, and a lost LDU (seen as two LDUs of one kind in a row), drop what was collected, and the search starts again. A name already accepted stays |
| Whose name | The current call's source, as with the position: held until the call's own link control named the source, cleared when the next call starts, kept with the last call heard |
| Blank name (eight spaces), zeros, the short message | No name |
| Encrypted and trunked calls | The same: the low speed data are in the clear and the call layer is shared. An encrypted call that is not played shows why on the screen, not who; the name is still in the radio's view of the call |
| On the screen | Before the ID: "N0CALL ID 3101234 > TG 7", with a position "N0CALL ID 1234 > TG 7 12.3 km NE". Where the line is too narrow for all of it, its forms take turns of 3 s (the name first, then the ID, then where the call goes if neither had room), so nothing is dropped for good. Settings > Talk & listen > Show talker alias turns it off |
| Contact names | This firmware does not look P25 unit IDs up in the contact list, so the heard name has nothing stored to rank against. On DMR the contact names the caller and the talker alias is shown beside it; a stored P25 name would be treated the same way |
| `tools/p25_sniff` | Prints `LSD name "..."` with the check octets at the LDU where the firmware's collector accepts a name, and lists each name once under `LSD name` in `--summary` |

Not verified on the air: the collector was tested with made-up names and check octets. The first check against a
real radio is to run a recording with a name through `tools/p25_sniff` and compare the line it prints with the
name programmed in the radio.

## 6. What would close the open points

| Open point | The recording that would settle it |
|---|---|
| Check octets of the name message | The same radio with a different name, one transmission of five seconds, direct |
| The flag octet | Two transmissions a minute apart: one with a GPS fix shown on the radio, one without |
| Position latched at key-up or not | One transmission of 30 seconds from a moving vehicle |
| Speed and course | The same recording: anything in any carrier that changes with speed |
| South and east | A recording from there, or the format's owner |
| Terminator octet 5 | The same radio keyed at low and at high power from one place |
| What a radio without any fix since power-up sends | Power the radio up indoors and key it |
| Service options bit 2 | The same radio with location sharing switched off |
| Whether other makes read these | A second make of radio listening on the channel |
