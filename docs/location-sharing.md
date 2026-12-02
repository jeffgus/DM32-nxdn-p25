# Location sharing: where a position travels, mode by mode

This page says, for each mode the radio speaks, whether a station's position can travel with or beside its voice,
how, which document defines it, what other equipment can read it, and what has been checked. It is the plain
description. The exact layouts are in the firmware tree's own specifications under `build/current/docs/spec/`
(`position.md`, `dmr-voice.md`, `aprs.md`, `ysf.md`, `m17.md`, `p25.md`).

The standing of each method is one of:

| Standing | Meaning |
|---|---|
| Open standard | A published standard anyone can read |
| Paywalled standard | A published standard that must be bought; not read for this work |
| Public convention | No standard, but described in public and widely followed |
| Vendor-proprietary | A manufacturer's own format, not published |
| Nothing | No way exists |

## Summary

| Mode | Supported | Travels in | Standing | Setting |
|---|---|---|---|---|
| DMR, in the call | Sent and received | GPS Info in the voice call's embedded link control | Open standard (ETSI TS 102 361-2) | Send in calls |
| DMR, to an APRS gateway | Sent; others' reports heard | A data call beside the voice: LRRP, or ETSI UDT | LRRP: vendor-proprietary, widely followed. UDT: open standard | APRS settings |
| Fusion (YSF) | Sent and received | A 20-byte message in the data units of a V/D transmission | Vendor-proprietary (Yaesu), known from gateway software | Send in calls |
| M17 | Sent and received | GNSS data in the link setup frame's META field | Open standard (M17 specification) | Send in calls |
| D-STAR | Sent and received | A D-PRS line in the slow data; NMEA sentences also read | Open standard (JARL) | Send in calls |
| P25, in the call | **Received only**; not sent | A manufacturer-specific link control word in every second LDU1 of the voice call | Vendor-proprietary (Motorola, MFID `0x90`), learned from the owner's own recordings | none (nothing is sent) |
| P25, the standard's way | **Not built** | A data packet beside the voice (Tier 1 Location Service) | Paywalled standard (TIA-102.BAJB) | none |
| NXDN | **Not built** | Standard carrier (a data call inside the voice call), contents not defined | Open standard for the carrier; vendor-proprietary contents | none |

**Send in calls** is Settings > Location > Send in calls, off by default. One switch covers DMR, Fusion, M17 and
D-STAR (the upstream fork's separate D-STAR toggle, "D-PRS on PTT", is folded into it). It does nothing on P25: a P25
caller's position is shown, ours is never sent. Each mode sends all it can carry of the position, course, speed and
altitude. The position sent is the one at PTT, with the position service's ambiguity setting applied.

A position heard shows on Home as distance and bearing ("12.3 km NE"), or as coordinates when the radio has no
position of its own.

### Speed, course and altitude

Some formats carry more than the position. What is sent goes out when the radio's position has it (a GPS or
computer fix; a fixed position has no speed or course). What is read shows on Home in turn with the range, 3 seconds
each: "N0CALL 45 km/h 270° 1250 m". What a station does not send is left out, and a station that sends none of the
three leaves the line as it was.

| Mode | Speed | Course | Altitude |
|---|---|---|---|
| DMR, in the call | not carried | not carried | not carried |
| Fusion (YSF) | sent and read | sent and read | not carried |
| M17 | sent and read | sent and read | sent and read |
| D-STAR, D-PRS | sent and read | sent and read | sent and read |
| D-STAR, NMEA (read only) | read (`$xxRMC`) | read (`$xxRMC`) | read (`$xxGGA`) |
| P25, in the call (read only) | not carried | not carried | not carried |
| NXDN | nothing built | nothing built | nothing built |

- DMR's GPS Info word has room for a position and its error only.
- P25: the link control word has a latitude and a longitude and nothing else. No speed, course or altitude was seen
  anywhere in the recorded calls.
- Fusion: speed and course are read as APRS Mic-E reads the same bytes. A speed and a course of 0 together are
  taken as "not said", because that is how a sender without them fills the bytes. Our own sender writes a known
  course of exactly north as 0, which a reader takes as not known.
- D-STAR: the course and speed are the `ccc/sss` behind the symbol of the D-PRS report, the altitude its
  `/A=aaaaaa` in feet (APRS conventions the JARL standard takes over in 6.8). Our own D-PRS line carries all three
  when the radio's position has them.
- Units on the screen are km/h and meters. There is no units setting.
- Host tested only. No other make of radio has sent these values to this firmware or read ours.

Nothing on this page has been checked on the air unless a section says so.

## DMR: in the call

| | |
|---|---|
| Supported | Sent and received |
| How | The GPS Info link control word (FLCO 8) rides in the voice call's embedded signaling, like a talker alias block. Longitude 25 bits, latitude 24 bits, about 1.2 m a step, and a 3-bit error estimate |
| Defined by | ETSI TS 102 361-2, 7.1.1. Open standard, free to read |
| Who can read it | Any DMR radio that decodes GPS Info in the embedded link control. Whether a repeater or network passes embedded link control unchanged depends on the equipment |
| When | With Send in calls on, or on a channel whose codeplug setting asks for it |
| Checked | Host tests both ways. This fork has not checked it on the air |
| Specification | `build/current/docs/spec/dmr-voice.md` 3.1 |

## DMR: to an APRS gateway

| | |
|---|---|
| Supported | Sent. Reports other radios send as NMEA over UDP are heard and listed |
| How | A private data call to the network's APRS gateway (BrandMeister: `<MCC>999`, default 310999), not part of the voice call. Two forms: a Motorola LRRP triggered location report (UDP port 4001, the default) or an ETSI UDT location |
| Defined by | LRRP: Motorola's own protocol, not published as a standard, followed by many radios and by BrandMeister. UDT: ETSI TS 102 361, open standard |
| Who can read it | The network's gateway, which puts the position on APRS-IS. Stations listening on the channel do not see it as a caller's position |
| When | APRS settings (Send via DMR), not Send in calls |
| Checked | The upstream specification records LRRP reports through a hotspot to BrandMeister master 3102 appearing on APRS-IS. Not repeated by this fork |
| Specification | `build/current/docs/spec/aprs.md` 8, `dmr-data.md` 6 |

## Fusion (YSF)

| | |
|---|---|
| Supported | Sent and received, in DN (V/D mode 2) and V/D mode 1. Voice FR (VW) has no data units and carries none |
| How | A 20-byte message in the data units of a voice transmission. Latitude, longitude, speed and course are coded as APRS Mic-E codes them |
| Defined by | Nothing published. No Yaesu document describes the message. The layout follows what the YSFGateway software reads to gate positions to APRS |
| Standing | Vendor-proprietary, known from gateway software |
| Who can read it | Expected: Yaesu radios and YSFGateway. The message names the sender as a Yaesu handheld (model code `0x28`) |
| Checked | Host tests both ways. Nothing checked against a Yaesu radio or a gateway |
| Specification | `build/current/docs/spec/ysf.md` 10 |

## M17

| | |
|---|---|
| Supported | Sent and received |
| How | GNSS data in the META field of the link setup frame: position, altitude, speed, course, and a radius from the position's error |
| Defined by | The M17 specification. Open standard, free to read |
| Who can read it | M17 equipment that decodes GNSS META |
| Checked | Host tests both ways. Nothing on the air |
| Specification | `build/current/docs/spec/m17.md` 9 |

## D-STAR

| | |
|---|---|
| Supported | Sent (D-PRS) and received (D-PRS and NMEA). Reading and sending are the upstream fork's D-STAR data code (`src/dstar/dv_stream.c`, `dv_data.c`, `radio_dstar.c`); ours adds the caller's range, speed, course and altitude on Home (build switch `CONFIG_DSTAR_GPS`) |
| How | Text lines in the slow data that travels with the voice, as "simple data" blocks. Sent: a D-PRS line, an APRS position report behind a CRC, repeated through the transmission beside its message. Received: D-PRS lines of the caller's own call sign, and `$xxRMC` / `$xxGGA` sentences, each checked |
| Defined by | JARL, "Digitalization Technology Standard for Amateur Radio, D-STAR", version 6.0a (January 2019): 6.1 to 6.3 (blocks), 6.7 (NMEA form), 6.8 (D-PRS), appendices 2 to 4. Open standard, free to read: <https://www.jarl.org/English/7_dstar/STD6_0_E.pdf> |
| Also used | P. Loveall AE5PL, "APRS and D-STAR = D-PRS", TAPR/ARRL DCC 2007, for the range the CRC covers and an example line to check against: <https://files.tapr.org/meetings/DCC_2007/DCC2007-D-PRS-AE5PL.pdf> |
| Who can read it | Expected: D-STAR radios that show received D-PRS positions, and D-PRS gateways. The NMEA form is what radios without D-PRS send, which is why it is read |
| Specification | `build/current/docs/spec/position.md` 8 |

**It can leave the channel.** A repeater or hotspot gateway with D-PRS that hears the radio may forward the line to
APRS-IS, the public APRS network, where sites such as aprs.fi show the call sign and position to anyone. Send in
Send in calls on a D-STAR channel is therefore not limited to the stations on the channel.

The standard carries this note on chapter 6, quoted as written: "Note: Icom holds a patent (in Japan only) on the
selection of code squelch and GPS messages, but Icom has kindly agreed to make this information available to the
public. However, it is necessary to conclude a contract with Icom for the use of these patents. (See attached
sheet)".

Choices made, each easy to change:

| Choice | Value | Where to change it |
|---|---|---|
| Setting | Send in calls, shared with the other modes | `heard_pos_tx` in `core/radio/radio_sm.c` |
| Destination call | `APRS` | `dstar_dprs_packet` in `src/dstar/dv_frame.c` |
| Repeat | Through the transmission, beside its message | `dstar_slow_tx` in `src/dstar/dv_frame.c` |
| Symbol | Primary table `[`, a person | `dstar_dprs_report` in `src/dstar/dv_data.c` |

Checked: host tests of the reader (`tests/test_dstar_data.c`, with the speed, course and altitude cases) and of the
radio core both ways: nothing sent with Send in calls off, our line with it on, and our line with course, speed and
altitude read back by the reader.

Not checked:

- Anything on the air: the slow data from this radio's transmitter, an Icom or Kenwood radio showing the position,
  or reading theirs.
- Whether gateways and other radios accept the destination call `APRS` the sender uses.
- Whether a position reaches the radio through a reflector and a hotspot. The firmware already reads a gateway's
  20-character message that way.
- The example in the standard itself (6.8.1, CRC `EF2E`) uses a placeholder call sign and could not be reproduced.
- Whether a version of the standard later than 6.0a changes chapter 6.

## P25

**Receive is built. Send is not.** Build switch `CONFIG_P25_GPS`.

| | |
|---|---|
| Supported | Received: a caller's position shows on Home as distance and bearing. Nothing is sent |
| How | A link control word in the voice call itself. A radio that shares its location sends, in every second LDU1, a manufacturer-specific word in place of the call's own. No data packet is involved |
| Defined by | Nothing published. The word carries Motorola's manufacturer ID (`0x90`) and was observed from a Motorola radio. The layout was learned from the owner's own over-the-air recordings ([p25-capture.md](p25-capture.md)), with no outside source. Every octet seen, and what is still unknown: [p25-in-call-data.md](p25-in-call-data.md) |
| Standing | Vendor-proprietary, learned from the air |
| Who sends it | The radio that was recorded, with location sharing on. Whether other models, other firmware versions or other makers send the same word is not known |
| Checked | The decoded position against the sending radio's own display: the same to about 2 m. Host tests of the receive path. The firmware itself has not yet received such a call on a radio |
| Specification | `build/current/docs/spec/p25.md` 4.1, `position.md` 6.1 |

The word, nine octets, as every P25 link control word:

| Octet | Content |
|---|---|
| 0 | `0x06`, the format |
| 1 | `0x90`, the manufacturer ID |
| 2 | a flag, seen as `0x00` and `0x01` |
| 3 to 5 | latitude, 24 bits, most significant octet first: degrees x 2^23 / 90 |
| 6 to 8 | longitude, 24 bits, most significant octet first, two's complement: degrees x 2^23 / 180 |

A step is about 1.2 m of latitude. A made-up example by the formula: 40 N is `38 E3 8E`, 75 W is `CA AA AB`.

What was seen on the air:

- The call's own word (group call, talk group, source ID) and the position word strictly in turn, so a position
  every 0.72 s for the whole transmission.
- The position word has no sender ID. The sender is the source of the call it comes in.
- The value did not change within a transmission.
- A repeater passed the word through unchanged.
- A radio not sharing its location sent only the call's own word.
- No speed, course or altitude, and no data packet (PDU), anywhere in the recordings.

Confirmed, assumed, unknown:

| | |
|---|---|
| Confirmed | The marker octets, the scale of both fields, north latitude, west longitude (negative, two's complement) |
| Assumed | South latitude as two's complement, as the longitude is. Only northern positions were recorded. If it is wrong, a southern caller shows in the wrong place |
| Unknown | The flag octet: it changed between transmissions with no pattern found, and positions were right with either value. The receiver ignores it |
| Unknown | What the radio sends without a GPS fix |
| Unknown | A second word of the same manufacturer, in the repeater's terminator (TDULC): `0F 90 10 00 00 xx` then the source ID, `xx` varying by transmission. The receiver does not read it |

What the firmware does with it:

- The caller of the call gets the position. Home shows "ID 3101234 > TG 7 12.3 km NE"; on a narrow screen the range
  takes the place of the talk group. Without a position of our own it shows the coordinates.
- A position that arrives before the call has named its caller (the position word came first, or a late entry) is
  held until the caller is known.
- It stays with the last call heard and is forgotten when the next call starts.
- The link control is not encrypted in P25 Phase 1, so an encrypted call's position is read too.
- The call's talk group, source and squelch are untouched by the word. This was already so before the change: the
  firmware refused every manufacturer-specific word, so a radio sharing its location was received normally, without
  its position. Host tests now hold that, with the switch on and off.
- Cost: about 570 bytes of flash and 8 bytes of RAM on the DM-32. `CONFIG_P25_GPS=n` leaves it out.

Not built:

| Method | Standing | What is known |
|---|---|---|
| Sending our own position in the voice | Vendor-proprietary | The word above could be sent. It is not: it would put another maker's ID on our transmissions, with a flag octet whose meaning is not known. The owner decides |
| Tier 1 Location Service | Paywalled standard: TIA-102.BAJB (current revision BAJB-B). Not read | From public abstracts: it "utilizes a dedicated Service Access Point on the P25 Common Air Interface to transport location information formatted as described in NMEA 0183", radio to radio, direct or through a conventional repeater, without IP. It is a data packet sent beside the voice, not inside it. **Not seen on the air** in the recordings: the recorded radio sent no packet |
| Tier 2 Location Service | Paywalled standard: TIA-102.BAJC. Not read | A request and response protocol over UDP/IP, for conventional or trunked data systems with a host |

What "on PTT" and "on PTT release" mean for Tier 1, from vendor manuals: a packet is sent to a configured target
unit ID when the PTT is released (Kenwood NX-5000 P25 function reference: "Tier 1 Location Service compliant with
TIA-102.BAJB", "GPS data can be sent when the PTT switch is released"), or before the voice (a BK programming option,
"Send PTT Trigger Pre-Tx"). Reading or sending it needs the standard and conventional packet data, which the
firmware does not have (gap 26 in [mode-gaps.md](mode-gaps.md)).

Not confirmed:

- Anything inside TIA-102.BAJB, BAJC, AABF (link control words) or BAAC (reserved values).
- Any other maker's in-voice format. A 2024 CISA/SAFECOM paper calls location in the voice "currently vendor
  proprietary"; one maker says it sends location "along the low-speed data channel", which is not what was recorded
  here.
- What amateur P25 hotspots and reflectors pass. A hotspot that rebuilds the link control from the call's talk group
  and source would drop the position word.
- Trunked systems. The voice channel's link control goes through the same code, but no trunked call with the word
  was recorded.

Sources for the standards and manuals: <https://standards.globalspec.com/std/1168223/tia-102-bajb>,
<https://standards.tiaonline.org/node/1870>,
<https://cisa.gov/sites/default/files/2024-08/safecom_ncswic_gps_for_public_safety_24_0814_final_508c.pdf>,
<https://portal.au.jvckenwood.com/cdn/shop/files/NX-5x00_P25_FUNC_K_Ver530_1.pdf>,
<https://www.bktechnologies.com/service-portal/edu_details/8>.

## NXDN

**Nothing is built.**

What exists:

| Part | Standing | What is known |
|---|---|---|
| The carrier | Open standard: NXDN TS 1-A version 1.3, free to read | A "simultaneous data call" inside a voice call: a short data call request (header, then user data) in FACCH1 on the traffic channel (6.4.1.9 to 6.4.1.12). Up to 8 octets of user data in each FACCH1. A FACCH1 takes the place of two voice frames (40 ms) |
| What the user data means | Not defined by the standard | There is no position message or element. "Location ID" in the standard is a trunked site's identity |
| A manufacturer's own message | Open standard for the container | "Proprietary Form" (message type `11 1111`): a manufacturer number, then anything (6.4.4.1) |
| Kenwood | Vendor-proprietary | The NX-5000 NXDN function reference describes GPS data added to a voice call ("GPS Combination") and multiplexed on the audio ("Data with Voice"), in a full or short message. The encoding is not given |
| Icom | Vendor-proprietary | One second-hand report (a 2018 user group post) says position goes as a text message. Not confirmed |

Options:

| Option | What it gives | What it needs |
|---|---|---|
| 1. Nothing | | |
| 2. The makers' form, received then sent | What Kenwood or Icom radios send, and what a hotspot's gateway may gate to APRS | The contents' format from a source the project may use: a maker's document, the owner's own capture from such a radio, or a decision to read the gateway software's reader |
| 3. A private Proprietary Form message in the call's header frame | Range and bearing between radios running this firmware only, with no voice lost | About 0.5 KB of flash (estimate). The project has no manufacturer number |
| 4. Private contents in a standard short data call | | Not advised: another maker's radio may show it as a garbled message |

Recommended: option 1 now, option 2 when the format is available. The owner decides.

Not confirmed:

- The contents Kenwood and Icom send, and that Kenwood's voice combination is a short data call in FACCH1 (an
  inference from the standard, the manual does not say).
- What amateur NXDN hotspots and reflectors pass.

Sources: <https://www.qsl.net/k/kb9mwr/projects/dv/nxdn/NXDN-TS-1-A_v0103.pdf>,
<https://portal.au.jvckenwood.com/cdn/shop/files/NX-5x00_NXDN_FUNC_K_F_Ver530.pdf>,
<https://groups.google.com/g/ni4ce-nxdn-users/c/E0f8h0zRBww>.

## How this was researched

From published standards, manufacturers' manuals and descriptive articles only. No other firmware's source, no
gateway or decoder source and no disassembly was read for the D-STAR, P25 and NXDN sections. The P25 in-voice format
is from the owner's own over-the-air recordings, read with `tools/p25_sniff`; no recording, position or radio ID
is in the repository.
