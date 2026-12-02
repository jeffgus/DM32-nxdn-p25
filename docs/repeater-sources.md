<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Where repeater lists come from

This document covers the places to get repeaters with their positions and modes, what each one allows, and the tool
that reads each one. All the tools write one CSV form, and `tools/repeaters/rptlist.py build` packs it into the
radio's file ([repeater-list-spec.md](repeater-list-spec.md)).

The project ships no repeater data. Each source's own terms decide what you may do with its data. Build your list
yourself, keep it out of this repository (the `research/` folder is ignored by git), and don't publish the file you
build.

| Source | Modes | Position | Tool | Fetches? |
|---|---|---|---|---|
| Icom repeater list | D-STAR; FM in some lists | exact or approximate, per entry | `icom.py` | no: you download the zip |
| BrandMeister API | DMR (BrandMeister repeaters) | as the repeater's owner entered it | `brandmeister.py` | yes: two public GET requests |
| RepeaterBook | all: FM, D-STAR, DMR, P25, NXDN, YSF, M17 | exact when marked "precise", otherwise the town | `repeaterbook.py` | no: you export it |

## 1. Picking sources

- **D-STAR:** Icom's list. It is the one Icom's radios use, and every entry has a position.
- **DMR:** BrandMeister's list for BrandMeister repeaters. It is current: each repeater on it was heard by the network
  in the last day.
- **All modes, or FM:** RepeaterBook, from your own export.

Several can be built into one file. Rows with the same call sign and frequency are merged, and their modes are
joined.

## 2. Icom

**Where:** go to Icom's support download pages for a D-STAR radio (Icom America: icomamerica.com, Support, Firmware /
Software, then the radio). Look for "Repeater List, GPS Data" or "Repeater List and Setting Data". The ID-52A's list was
dated August 2025 when this was written. The lists of the ID-52, ID-50, IC-705 and IC-9700 are the newest; older
radios' lists (ID-31, ID-51, ID-5100) may not have been updated in years. Icom's Japanese and European sites have
their own lists.

**Terms:** the file is Icom's, for programming your radio. Download it yourself; don't redistribute it.

**Format:** a zip holding several CSV files. The repeater list is the one whose columns are:

> Group No, Group Name, Name, Sub Name, Repeater Call Sign, Gateway Call Sign, Frequency, Dup, Offset, Mode, TONE,
> Repeater Tone, RPT1USE, Position, Latitude, Longitude, UTC Offset

- Frequencies and offsets are in MHz, and Dup is `DUP-` or `DUP+`.
- Mode is `DV` or `FM`, and Position is `Exact`, `Approximate` or `None`.
- Latitude and longitude are signed decimal degrees.
- Groups are regions. Their names vary from list to list; `--list-groups` shows them.

These columns come from a public copy derived from Icom's export, checked against the field list in the ID-5100A and
IC-705 manuals. Check them against Icom's own file the first time; `icom.py` finds columns by name, so their order does
not matter.

**Known problems:** some entries have the latitude sign wrong, or latitude and longitude swapped. Such a repeater
appears in the wrong place, and only a check against another source catches it.

```sh
python3 tools/repeaters/icom.py ID-52_RptList.zip --list-groups
python3 tools/repeaters/icom.py ID-52_RptList.zip --group "Colorado" --out icom.csv   # a name from the list above
```

It leaves out entries without a position, and simplex entries unless `--simplex` is given.

## 3. RepeaterBook

**What it is:** the largest list, with every mode, run by volunteers at repeaterbook.com.

**Terms**, from its wiki's export and API pages, read 2026-12-01:

- A registered user may export data "for their own personal use and without commercial gain". The data "may not be
  redistributed in any form".
- The export API (`/api/export.php` for North America, `/api/exportROW.php` for the rest of the world) is open only
  to approved clients.
  - Approval is for radio programming tools in particular. Each user then makes their own `rbuapp_` token, which is
    sent in an `X-RB-App-Token` header.
  - A User-Agent naming the application and a contact address is required.
  - Bulk extraction, mirroring and building another directory from the data are not allowed without written
    permission.
- Public apps that are approved must credit "Data courtesy of RepeaterBook.com".

**What this means here:** `repeaterbook.py` never downloads anything. It reads files you exported yourself, and what
you build from them is for your own radio. Use it as follows:

1. Sign in at repeaterbook.com and export the area you want. JSON from the API (if you have approved access) and the
   website's CSV both work.
2. Look at what the file holds before trusting it:
   ```sh
   python3 tools/repeaters/repeaterbook.py my-export.json --columns
   ```
   RepeaterBook does not publish the export's column names. The tool knows the labels its API page lists (Frequency,
   Input Freq, PL, TSQ, Lat, Long, Precise, Callsign, Nearest City, State, Operational Status, FM Analog, DMR, DMR
   Color Code, D-Star, NXDN, APCO P-25, P-25 NAC, M17, M17 CAN, System Fusion) and RepeaterBook Connect's columns
   (§3.1). A column marked "(not used)" that should be used means `ALIASES` in the tool needs that name.
3. Convert:
   ```sh
   python3 tools/repeaters/repeaterbook.py my-export.json --out rb.csv
   ```

### 3.1 RepeaterBook Connect

**What it is:** a feature of RepeaterBook's Android app that comes with its paid subscription. Other apps on the
same phone can ask the RepeaterBook app for repeaters near a position (an Android content provider,
`content://com.zbm2.repeaterbook.RBContentProvider/repeaters`, documented at github.com/zbm2/RepeaterBookConnect,
MIT license). It returns:

- Call, RX and TX in MHz (RX is the repeater's output), Offset, CTCSS, DCS and NAC;
- Lat and Lng;
- Location, State and Country;
- ServiceTxt (the modes), DMRID, M17CAN and OpStatus;
- distance and bearing.

Apps use it to tune a radio to a repeater or add it to the radio's memories. The user's own subscription covers the
data, so it is the route RepeaterBook offers for this.

`repeaterbook.py` reads a CSV of those columns, so a Connect app that saves one is already supported.

**Idea, not started: a DM32 companion.** A small Android app, or a service on a hotspot, could query RepeaterBook
Connect on the user's phone for repeaters near the radio. It would then send them to the radio over the USB link
(`cps_fast.py`'s protocol) as a repeater list file, or as channels. This way each user's data stays on their own
devices under their own subscription. It fits RepeaterBook's rules better than any bulk export. Before building one,
ask RepeaterBook whether such an app needs approval as a client.

## 4. BrandMeister

**Where:** BrandMeister's public API, https://api.brandmeister.network/v2 (OpenAPI description at
https://api.brandmeister.network/api-docs?api-docs.json, browsable at https://api.brandmeister.network/docs). These
two calls need no key:

- `GET /v2/device`: every device seen on the network in the last day, repeaters and hotspots (32,720 devices and
  about 10 MB in December 2026). Each one has `id`, `callsign`, `tx` and `rx` (MHz, as text; `tx` is the output),
  `colorcode`, `lat`, `lng`, `city`, `lastKnownMaster`, `hardware`, `firmware`, `pep`, `agl` and `last_seen`.
- `GET /v2/master`: the master servers, each with `id` and `country`.

**Repeaters only:** a repeater has a 6-digit ID and different `tx` and `rx`. Hotspots have 7- or 9-digit IDs and are
mostly simplex.

**Country:** the ID's first three digits are its country code (MCC: 310 to 316 for the US). This is more reliable
than the master: a repeater may use a master in another country. `brandmeister.py` uses the MCC for the countries in
its table and the master's country for others.

**Known problems:** the frequencies have 4 decimals, so 6.25 kHz channels lose a digit; the builder rounds them back
to the 125 Hz grid. Some repeaters have no position (lat and lng 0) and are left out. Positions are whatever the
owner entered.

**Terms:** the API is public and documented for use. Ask for the list once when you build, not in a loop.

```sh
python3 tools/repeaters/brandmeister.py --country US --out bm.csv              # fetches
python3 tools/repeaters/brandmeister.py --country US --save bm-raw --out bm.csv  # and keeps the raw lists
python3 tools/repeaters/brandmeister.py --file bm-raw/devices.json --masters bm-raw/masters.json --country US --out bm.csv
```

It sends only the two GET requests, with a generic User-Agent: no key, call sign or position.

## 5. Others, not yet checked

| Source | What is known | To check before writing an importer |
|---|---|---|
| Open Repeater | covers FM, DMR, D-STAR, NXDN, P25; has a position search API, up to 200 results a call | its license (said to be open data), how accurate its positions are |
| HearHam (hearham.com/repeaters) | its JSON feed is free to use in other apps; every repeater has an approximate position | which modes it lists |
| RadioID.net | DMR repeaters with city, state and country | it has no latitude or longitude, so it can't be used for "nearby" |
| ircDDB / D-STAR gateways | lists the gateways that are on line | whether it has positions |

## 6. A complete example

```sh
mkdir -p research/repeaters && cd research/repeaters
python3 ../../tools/repeaters/icom.py ~/Downloads/ID-52_RptList.zip --out icom.csv
python3 ../../tools/repeaters/brandmeister.py --country US --out bm.csv
python3 ../../tools/repeaters/repeaterbook.py ~/Downloads/rb-export.json --out rb.csv
python3 ../../tools/repeaters/rptlist.py build icom.csv bm.csv rb.csv --bands 144-148,420-450 --out repeaters.rlst
python3 ../../tools/repeaters/rptlist.py near repeaters.rlst 39.74,-104.99 --km 30
python3 ../../tools/repeaters/rptlist.py find repeaters.rlst W0
```

Putting the file on the radio comes with the firmware's side ([repeater-list-spec.md](repeater-list-spec.md) §8 and §9).
