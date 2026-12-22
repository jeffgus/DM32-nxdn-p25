<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# The repeater list file

Status: version 1, built. The tools are in `tools/repeaters/`; the firmware reads the file and has the screens of §8
(`integration/current/repeater-list.patch`, `CONFIG_REPEATER_LIST`; its in-tree spec is `docs/spec/repeater-list.md`
of the built tree). Tested on the computer only.

The repeater list holds repeaters with their positions, so the radio can show the ones near it, the way Icom's radios
do with their GPS. Unlike Icom's list, it is not only for D-STAR. Every mode the radio has (FM, D-STAR, DMR, P25,
NXDN, YSF, M17) is in one list, and one screen serves them all ([unified settings](mode-gaps.md)). Where the data
comes from, and how to get it, is in [repeater-sources.md](repeater-sources.md).

## 1. What it has to do

- **Find the repeaters near a position, cheaply.** The radio reads a few hundred octets from flash for a search, not
  the whole list.
- **Find a repeater by its call sign, or the start of one.**
- **Be small.** It takes 24 octets a repeater, plus 2 for the call sign index and the names, each stored once. The
  US's DMR repeaters on BrandMeister (926 with a position, December 2026) took 38,664 octets. At that rate,
  1,200 repeaters would take about 50 KB. Today's directories leave about 370 KB of their 512 KB area free
  ([network-link-spec.md](network-link-spec.md), and the built tree's `docs/spec/dmr-networks.md` 9).
- **Be easy to check.** A host reader (`rptlist.py`, `ListFile`) is the reference, and the tests compare its search
  with a brute-force one.

## 2. Layout

All numbers are little endian. Sections start on a multiple of 4; the header gives their offsets from the start of
the file.

| Part | Size | What |
|---|---|---|
| Header | 64 | §3 |
| Band table | 181 × 2 | §4 |
| Records | 24 × count | §5, in band order |
| Call sign index | 2 × count | §6 |
| Name offsets | 3 × names | the offset of each name in the name pool |
| Name pool | | each name is a length octet, then 0 to 24 octets of text |

### 3. Header

| Octet | Size | Field |
|---|---|---|
| 0 | 4 | `RLst` |
| 4 | 1 | version, 1 |
| 5 | 1 | header size, 64 |
| 6 | 2 | flags, 0 |
| 8 | 4 | record count (at most 65,535) |
| 12 | 4 | build time, Unix seconds |
| 16 | 4 | band table offset |
| 20 | 4 | records offset |
| 24 | 4 | call sign index offset |
| 28 | 4 | name offsets offset |
| 32 | 4 | name pool offset |
| 36 | 2 | name count (at most 65,535) |
| 38 | 2 | 0 |
| 40 | 4 | file size |
| 44 | 4 | CRC-32 (zlib's) of octets 64 to the file size |
| 48 | 16 | source label, ASCII, NUL padded ("Icom", "BM", ...) |

A reader refuses a file whose magic, version, header size, size or CRC is wrong.

### 4. Band table: the position index

The records are sorted by latitude band, one band per whole degree. Band *b* covers latitudes *b* − 90 to *b* − 89,
and band 179 also holds 90° N. Within a band they are sorted by longitude. Entry *b* of the table is the index of the
first record in band *b*; entry 180 is the count. So band *b* is records `table[b]` to `table[b + 1] − 1`.

To find the repeaters within *d* km of (*lat*, *lon*):

1. Take the bands from ⌊*lat* − *d*/111.2⌋ to ⌊*lat* + *d*/111.2⌋.
2. Work out the longitude window ± *d* / (111.32 · cos(φ)), where φ is the latitude of the band edge nearest the pole.
   If the window crosses ±180°, split it in two.
3. In each band, binary search for the window's west edge, then read records until the east edge.
4. Keep the ones that a great-circle distance puts within *d*, and sort them by distance.

With 1° bands, a 50 km search reads at most 2 bands, and only the part of each band inside the longitude window.

### 5. Record (24 octets)

| Octet | Size | Field |
|---|---|---|
| 0 | 3 | latitude, signed: degrees × 2²³ / 90 (about 1.2 m a step) |
| 3 | 3 | longitude, signed: degrees × 2²³ / 180 (about 2.4 m a step at the equator) |
| 6 | 3 | output frequency, 125 Hz units (up to 2,097 MHz; 2.5, 5, 6.25 and 12.5 kHz steps are exact) |
| 9 | 2 | input − output, signed, 1.25 kHz units (±40.9 MHz). −32,768: the input is not stored (cross band) |
| 11 | 6 | call sign, base 40 (§5.1) |
| 17 | 1 | modes: bit 0 FM, 1 D-STAR, 2 DMR, 3 P25, 4 NXDN, 5 YSF, 6 M17, 7 another |
| 18 | 1 | tone: CTCSS index 1 to 51, or DCS index 1 to 104 (§5.2); 0 none |
| 19 | 2 | access codes: bits 0–3 DMR colour code or M17 CAN (when flag bit 5 is set), bits 4–15 P25 NAC |
| 21 | 1 | flags (§5.3) |
| 22 | 2 | name number (into the name offsets) |

The latitude and longitude use the same scale as the Motorola position word in P25
([p25-in-call-data.md](p25-in-call-data.md)). So one routine handles both.

#### 5.1 Call sign

There are 8 characters from `" -./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"` (space = 0, Z = 39), read as a base-40
number, most significant character first, 6 octets big endian. The alphabet is in ASCII order, so the 6-octet values
sort the way the call signs do, and a prefix search is a range search. A D-STAR repeater's module letter is the 8th
character, as on air ("W1ABC  B"). A list entry without a call sign (some FM entries) has 0 and is found by its name.

#### 5.2 Tones

The CTCSS index counts the 51 tones from 67.0 to 254.1 Hz in order (`rptlist.CTCSS`). The DCS index counts the 104
standard codes from 023 to 754 (`rptlist.DCS`). Flag bits 2–3 say which table it uses and how.

#### 5.3 Flags

| Bit | Meaning |
|---|---|
| 0 | the position is exact (otherwise approximate: a town, or the source does not say) |
| 1 | the source lists it as off the air |
| 2–3 | tone: 0 none, 1 CTCSS sent, 2 CTCSS sent and decoded (TSQL), 3 DCS |
| 4 | DCS inverted |
| 5 | octet 19's low 4 bits hold a colour code or CAN (0 is a valid one) |
| 6–7 | 0 |

### 6. Call sign index

There is one 2-octet record number per record, sorted by the 6-octet call sign and then frequency. A search for a
prefix does two binary searches: the prefix padded with spaces (the lowest) and the prefix padded with Z (the
highest).

## 7. Building one

```sh
python3 tools/repeaters/icom.py ~/Downloads/ID-52_RptList.zip --out icom.csv
python3 tools/repeaters/brandmeister.py --country US --out bm.csv
python3 tools/repeaters/rptlist.py build icom.csv bm.csv --bands 144-148,420-450 --out repeaters.rlst
python3 tools/repeaters/rptlist.py near repeaters.rlst 39.74,-104.99 --km 40
```

The importers all write one CSV form, so a list can mix sources and be edited by hand:

`call, name, lat, lon, exact, freq_mhz, input_mhz, modes, tone_mode, tone, dmr_cc, p25_nac, m17_can, on_air, source`

- `modes` joins mode names with `+` (`fm+dmr`).
- `tone_mode` is `tone`, `tsql` or `dcs`.
- `p25_nac` is hexadecimal.

`build` keeps the first row of each call sign and frequency pair. It merges the modes of any later rows for that pair
and fills in fields the first row lacks: a later row's exact position replaces an approximate one. Its filters are:

- `--near LAT,LON --km N`: only repeaters within N km of that point;
- `--modes`: only these modes;
- `--bands`: only these MHz ranges. Use 144-148,420-450 for the DM32, which has no 23 cm.

It prints what it rounded, merged or left out.

## 8. On the radio: Tools > Repeaters

The list is not part of the radio's programming. It is not in the codeplug, and a codeplug write leaves it alone.
It is loaded on its own, like the network directories, and the radio only reads it. It gets a menu item of its own,
**Tools > Repeaters**, at the next free Tools number (the built tree's `docs/ux/information-architecture.md` 4).

The flow is: find a repeater, try it, then keep it. Nothing is saved until the user asks.

### 8.1 Find

The screen opens on **Nearby** when the GPS has a fix (or a recent one). Each row shows:

`W1ABC  B   145.330  -   D-STAR   12 km NE`

Rows are nearest first, out to a radius that grows until there are enough to fill the screen (25, 50, 100, then
300 km). The row's mode is the first the repeater has that this radio can work.

- **Without a fix,** the screen says so and offers the last known position, a position typed in (the GPS screen's
  form), or a text search.
- **Text search:** typing on the keypad searches as you type, the same way Find does.
  - Letters and digits match the start of a call sign (the call sign index, §6).
  - The same text also matches inside a name ("DENV" finds Denver), by a pass over the name pool.
  - Results are by call sign, with their distance when there is a position.
- **Filters,** in `CONTEXT`:
  - Mode: All, or one mode.
  - Radius.
  - Hide off the air.
  - The radio's bands are always applied: a repeater the radio can't tune is never shown.

### 8.2 Look

`SELECT` on a row opens the repeater:

- call, name, output and input frequency (offset);
- tone or DCS, colour code, NAC, CAN;
- each mode it has;
- distance and bearing, and whether the position is exact or approximate;
- the source.

A repeater with several modes shows one row per mode the radio has. Picking one picks the mode to try.

### 8.3 Try

**Try** tunes the radio to the repeater in the chosen mode, as a temporary channel, and returns to Home. There the user
can listen and key up to test it: kerchunk, a radio check, or a call through the network. Nothing is written.

- **Home** shows the repeater's call where the channel name goes, with a "Trying" chip.
- **Quick settings** work as on the VFO (talk group, timeslot, power and so on), and the changes are part of the try.
- **Mode settings:**
  - D-STAR: RPT1 is the repeater's call and module, RPT2 its gateway (the call with G), and UR is CQCQCQ.
  - DMR: the list's colour code, timeslot 2, talk group 9.
  - P25: the list's NAC, talk group 1.
  - M17: the list's CAN.
  - YSF: DG-ID 0.
  - FM: the list's tone; tone squelch only when the list says the repeater sends it.
- **Ending it:** `BACK` to the list, or turning the channel knob, returns the radio to the channel or VFO it was on
  before. A power cycle also ends it.
- **What it doesn't touch:** the VFO's own settings. The try uses the VFO's engine; the VFO's own values are kept
  aside and put back.
- **Transmit rules:** the same as for any channel: the band's transmit limits, TX inhibit and the time-out timer.

### 8.4 Keep

**Add to channels**, offered on the repeater screen and in `CONTEXT` while trying, makes a channel from the try, with
any changes made during the try. It works like "Save as channel":

- The channel goes at the lowest free number.
- Its name is the call sign, with the module for D-STAR and the mode when the repeater has more than one ("W1ABC
  DMR").
- A zone picker follows, with the zone in use first, the other zones, and "No zone".
- If a channel with the same frequency and mode exists already, the radio offers to go to it instead.
- **Networks:** on a DMR, P25, NXDN or D-STAR repeater that matches a network definition, the new channel can be put
  on it in the same step (channel-networks.md). This can come later; a channel without a network is still complete.

Adding the other modes of a multi-mode repeater is the same step again, from its other rows.

### 8.5 Settings

None of its own. "Send in calls" and the other location settings stay where they are.

### 8.6 Scan the nearby list (designed and built 2026-12-21: `repeater-scan.patch`)

Lists go out of date: repeaters move, change tones or modes, or go off the air. Someone travelling gets onto a live
repeater fastest by hearing it first. **Scan nearby (RX only)** on the nearby list listens to the repeaters near the
radio, finds out what each one really sends, and keeps what was heard so it can be tried or kept with the right
settings. The firmware's own spec is `docs/spec/repeater-list.md` 4.1 in the tree; this section keeps the design's
reasons and where the build differs from the first plan.

**Built on Frequency Scan, not on the channel scan.** The first plan was a new kind in `core/radio/scan.c`. Reading
the code showed that the Frequency Scan sweep (`CONFIG_MONITOR_SCAN`, the monitor session) already does what a stop
needs: a carrier first, then the decoders of every mode the build has (FM included) until one matches, a hold while
the signal lasts, auto-resume, the measured values in the view (colour code, NAC, RAN, DG-ID, CAN, NXDN rate), and a
receive-only interlock. It already had a list sweep, but of 16 frequencies (`MC_LIST_MAX`, inside `mc_cfg`, which is
copied on the radio task's stack). The patch adds a 64-entry table beside it instead (`radio_monitor_stops`, 257
octets), used when `mc_cfg.stops` is set, so `mc_cfg` grows by 4 octets, not 192.

**The stops.** The repeaters the nearby list shows (its radius and mode filter), nearest first, at most 64; left
out: listed off the air (owner, 2026-12-21), outside the receive bands, past the radius shown; one stop per output
frequency. The cap of 64 (owner: fine) comes from RAM: the stops (512 octets in the UI) and the radio's table.

**Listening at a stop.** Every mode of the build is probed, whatever the list says, so a repeater that changed modes
is found. The plan's "listed modes first" was dropped: the sweep's probe order is fixed and a narrower probe would
miss a changed mode.

**What is measured** and used in place of the list's on a Heard row's screen (Try and Add): the mode, DMR colour
code, P25 NAC, M17 CAN, NXDN RAN and rate, YSF DG-ID. Not measured, unlike the plan: the FM tone (the sweep's tone
reading belongs to Frequency Copy, which needs the receiver to itself) and the D-STAR repeater call (the view has the
caller's, not RPT1). Both stay as listed; the input frequency too (no transmitting).

**When a stop holds (fixed 2026-12-21, tester report).** The first build held "on FM on every channel", and a higher
squelch changed nothing. It used the Frequency Scan's own tests, which know nothing of the radio's squelch: a stop
whose strength reading was at least -105 dBm was probed, and if no mode matched it was held as an unidentified signal
on the FM profile (the last probe), speaker open; it resumed only once the strength fell below -105 dBm. FM matched on
a fixed noise line (the default level's). On a receiver whose strength reads above -105 dBm on an empty channel
(gotchas 17.4, -89 to -93 dBm seen on one radio) every stop was held for good. Now (`radio_monitor_stops_cfg`,
`monitor_stop_present`): an unidentified signal is never a stop (`MC_SKIP_UNKNOWN`); FM matches where the radio's
squelch opens (`carrier_heard`, the level of the channel or VFO the scan started from), as an FM channel or the zone
scan does; a held FM stop resumes 1.5 s after that squelch would close and its speaker follows it; a held digital stop
resumes 1.5 s after its decoder stops hearing it. The strength reading only picks the stops worth probing: on a
receiver that reads high every stop is still probed for every mode (a few seconds a stop), so a sweep is slower there.
A threshold above a measured floor, as the zone scan's `scan_floor`, would fix that; not done.

**The Heard list.** One row per frequency and mode, the most recent first, 16 at most (the oldest goes), with the
last signal strength. **Kept only while the radio is on** (owner, 2026-12-21), across scans; keeping it across a
power cycle (the settings journal) is a possible later change. With a GPS fix a quarter of the radius from where the
stops were taken, the sweep starts again on fresh stops (not while it holds a signal), and the Heard list stays.

**Actions.** A Heard row opens the repeater's screen with the measured values. **Add to channels** (8.4) stores the
mode heard; a repeater heard in two modes is two rows, so one channel per mode heard (owner, 2026-12-21), named with
the mode. Add doesn't end the scan. **Try** (8.3) ends it first. **PTT** sends nothing while the sweep has the
receiver: the sweep's interlock, kept, so the plan's "PTT ends the scan as a Try" was dropped; to talk, use Try.

**Cost (DM-32UV, LTO release build):** 2,556 octets of flash (image 882,416 to 884,972; 16,148 left), about 1.35 KB of
RAM (the UI's 1,080, the radio's table 257, `mc_cfg` 4 a copy), no stack (UI still 44 octets free, radio 416). The
squelch fix: 236 octets more (885,212; 15,908 left), stacks unchanged.

**Tests.** `radioCoreTestMonitor` `test_monitor_stops` (the table and the sweep's order), `test_monitor_stops_squelch`
(no hold on a strength reading alone, FM at the default squelch level and not at level 9, the hold's end on FM and DMR
with the strength reading still high; its checks fail on the first build); `uiRptScanTest` (the stops,
the Heard list, measured values in the screen, Add and Try, a move, no transmission, no row on a search or without a
fix). Not yet on a radio.

## 9. As built

- **Flash:** the top 128 KB of the network directories' 512 KB area; the directory file keeps the 384 KB below it.
  `net_write.py repeaters FILE` writes it (first page erased first, written last), `repeaters -` erases it, `show`
  reports it.
- **The list screen** widens its radius 25, 50, 100, 300 then 1000 km until it has 8 repeaters; a row is the call,
  a short mode (DV for D-STAR) and the distance and direction.
- **Try** is a radio core request (`radio_req_try`): the VFO's own settings wait aside, nothing is persisted, and a
  knob or arrow on Home, End try, a channel step, a zone or channel pick, the VFO key, a scan, a codeplug write or a
  power cycle ends it. DMR tries on timeslot 2, talkgroup 9; D-STAR routes RPT1 = the repeater and module, RPT2 = its
  G gateway, UR = CQCQCQ.
- **Add to channels** puts the channel at the end of the zone in use (no zone picker yet), named the call sign, plus
  the mode on a repeater with several.
- **Cost (DM-32UV image):** 9.5 KB of flash, 912 bytes of RAM.

## 10. Still open

- **A zone picker** for Add to channels, and binding the new channel to a network definition in the same step.
- **The timeslot and talk group** to try a DMR repeater on.
- **The scan of the nearby list** (8.6): built; not yet tried on a radio. Later choices: keep the Heard list across a
  power cycle; measure the FM tone and the D-STAR repeater call.
- **Version 2 candidates:** YSF DG-ID, NXDN RAN, and the D-STAR gateway when it is not the repeater's call with G.
