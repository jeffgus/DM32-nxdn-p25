<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# DM-32 settings in the web editor: recommendations

One recommendation per radio setting from [settings-inventory.md](settings-inventory.md). A review draft: nothing here is built yet.

| Verdict | Meaning | Settings |
|---|---|---|
| Have | Already editable; label changes only | 14 |
| Show | Already in the codeplug; the editor only has to decode and show it | 3 |
| Key | Give it a codeplug settings key (firmware table row, spec row, editor row); the radio keeps its own copy | 72 |
| Fix + key | Change the firmware first (behavior or label), then give it a key | 6 |
| Fix only | A firmware fix; nothing for the editor | 5 |
| Radio only | Kept off the editor on purpose | 13 |

| Radio place | Setting | Verdict | Editor tab | Control and label | Why / notes |
|---|---|---|---|---|---|
| Sound | Volume | Radio only |  |  | Hidden on the DM-32: the knob is analog. Offer it only for radios without a knob (editor reads the radio's features). |
| Sound | Key tones | Key | Sound | Toggle "Key press beeps" |  |
| Sound | Tone volume | Key | Sound | Slider 0-10 "Beep volume" | Help: beeps follow the volume knob up to this level. |
| Sound | Talk permit tone + Talk permit sound | Fix + key | Sound | One list "Talk permit": Off / By mode / Chirp / Triple beep | Merge the two radio rows into one list on the radio too. "By mode" help: chirp on DMR, triple beep on P25 and NXDN, none on FM. The channel's Talk permit beeps stays per channel. |
| Sound | Call end tone | Have | Sound | List: Radio's setting / On / Off | Key 0x0003. Rename the editor's "Not set" to "Radio's setting". |
| Sound | TOT warning tone | Have | Sound | List: Radio's setting / On / Off | Key 0x0004. |
| Sound | Battery tone | Have | Sound | List: Radio's setting / On / Off | Key 0x0005. |
| Sound | TX denied tone | Have | Sound | List: Radio's setting / On / Off | Key 0x0006. |
| Sound | Scan stop tone | Key | Sound | Toggle |  |
| Sound | Emergency tone | Key | Sound | Toggle "Emergency alarm sound" |  |
| Sound | Message / alert tones | Key | Sound | Toggle "Message and call alert tone" |  |
| Sound | Voice prompts | Fix only |  |  | Not built anywhere: hide the row on the radio. Nothing in the editor. |
| Sound | FM roger beep | Key | Sound | List: Off / Tone pair / MDC-1200 ID | Rename Classic and XTS 3000 on the radio too. |
| Sound | FM MDC PTT ID + FM MDC unit ID | Key | Sound | Record "FM MDC-1200 ID": when (Off / At start / At end / Start and end) and unit ID (hex) | One record key: sending with no ID makes no sense, so they travel together. |
| Sound | DMR Motorola roger | Fix + key | Sound | Toggle "DMR release beep (local only)" | Rename on the radio: nothing is sent on air. |
| Sound | Digital RX level | Key | Sound | List: 0 dB / +6 / +12 / -6 / -12 / -18 dB / Auto: boost quiet / Auto: even out | Rename "Off" and the two Auto options on the radio too. |
| Sound | Digital RX bass | Key | Sound | Slider -12..+12 dB |  |
| Sound | Digital RX treble | Key | Sound | Slider -12..+12 dB |  |
| Display | Brightness | Key | Display | Slider 10-100 % |  |
| Display | Backlight Dim/Off | Key | Display | List with spelled-out pairs: "Dim after 30 s, off after 2 min" ... "Never" | One key holding the pair the radio offers (the off time is always 4x, or never). |
| Display | Theme | Fix + key | Display | List: Dark / Light / High contrast / Night (red) / Black and orange | The radio's "Pink" is the Dark theme: label it Dark on the radio. |
| Display | Highlight color | Key | Display | List: Theme's / Red ... Pink | Rename "Default" to "Theme's". |
| Display | Filled status bar | Key | Display | List "Status bar": Filled / Plain |  |
| Display | Large text | Key | Display | Toggle |  |
| Display | Hint row | Key | Display | Toggle "Key hints row" |  |
| Display | Talkgroup name first | Key | Display | Toggle |  |
| Display | Visual style | Key | Display | List: Pink / Classic / Centered Home / Factory Classic | Rename RadioFoundry to Classic. Drops the editor's "change it on the radio" note. |
| Display | Large channel name | Key | Display | Toggle, shown with the Pink style |  |
| Display | Status LEDs | Fix + key | Display | List: TX/RX / TX/RX + scan blink / Off | Rename Default and Scan amber on the radio. |
| Display | Zone name on Home | Key | Display | Toggle |  |
| Display | Home text color | Key | Display | List: Theme's / Red ... Pink |  |
| Display | Hide second watch pane | Key | Display | Toggle | Drops the editor's "change it on the radio" note. |
| Display | Scan channel number | Key | Display | Toggle |  |
| Display | Units | Key | Display | List: Metric / Imperial |  |
| Display | Language | Key | Display | List of languages | Mark languages the connected radio's build lacks (its features probe); without a radio, list all. |
| Talk & listen | Reply window | Fix + key | Talk & listen | List: Codeplug hang time / 0-30 s | The radio can't go back to "codeplug" once set: add that choice on the radio. Show the Group and Private hang times right beside it, in seconds. |
| Talk & listen | TX timeout | Key | Talk & listen | List: Off / 30 s ... 10 min | Channels set to "Radio's" use it: say so in the channel form. |
| Talk & listen | Default squelch | Key | Talk & listen | Slider 0-9 | The channel form's "Radio Default" squelch should read "Default squelch (5)" with the value it resolves to. |
| Talk & listen | VFO step | Key | VFO | List: By width / 2.5 ... 100 kHz | Rename Auto to By width. |
| Talk & listen | FM broadcast step | Key | VFO | List: 200 / 100 kHz |  |
| Talk & listen | Mic gain | Key | Talk & listen | Slider 0-10 (5 = the board's own level) |  |
| Talk & listen | Mic AGC | Key | Talk & listen | Toggle "DMR mic AGC" |  |
| Talk & listen | Mic noise reduction | Key | Talk & listen | Toggle "DMR mic noise reduction" |  |
| Talk & listen | Monitor by default | Key | Talk & listen | Toggle "DMR hear all by default" |  |
| Talk & listen | Show talker alias | Key | Talk & listen | Toggle |  |
| Talk & listen | Dual watch talk back | Key | Talk & listen | Toggle |  |
| Talk & listen | Dual watch delay | Key | Talk & listen | List 0.5-5 s | Today in the clone export only. |
| Talk & listen | SFR receive | Key | Roaming & SFR | List: Repeat only / First copy heard / Dual-path RX |  |
| Talk & listen | SFR CW ID | Key | Roaming & SFR | List: Off / 5 / 10 / 15 / 30 min |  |
| Talk & listen | Record calls | Radio only |  |  | Session only (RAM): not a codeplug setting. |
| Talk & listen | VOX sensitivity | Key | Talk & listen | Slider 1-10 |  |
| Talk & listen | VOX delay | Key | Talk & listen | Slider 0-5000 ms |  |
| Quick tile 6 | VOX on/off (radio-wide) | Fix + key | Talk & listen | List "VOX": Off / FM channels / Per channel | Add a Settings row on the radio; today it is only Quick tile 6. The editor shows the per-channel option the radio core already has. |
| Talk & listen | D-STAR TX tone | Key | Talk & listen | List: Flat / Bass cut -6 dB / Bass cut -12 dB | Fork-only setting: use this branch's own key range. |
| Privacy | This channel's key | Show | Channels | Channel form, Privacy key | Already per channel. |
| Privacy | Global type + Global key | Key | Privacy & keys | Record "Default DMR privacy": Basic (Motorola, 1-255) / Basic (Anytone, 16-bit) and the key | One record key. Treat it as a secret: left out of an export without keys, like the keyring. |
| Location | GPS | Key | Location & APRS | Toggle |  |
| Location | Position format | Key | Location & APRS | List: Degrees / Deg min sec / Grid / UTM |  |
| Location | Send position | Fix only |  |  | Does nothing: remove it from the radio (the APRS interval is the real one). Nothing in the editor. |
| Location | Answer GPS requests | Key | Location & APRS | Toggle "Answer DMR location requests" | A data service setting: a row in the radio core's key table, as ARS is. |
| Location | Position source | Key | Location & APRS | List: Best available / GPS / Computer / Fixed |  |
| Location | Fixed position | Key | Location & APRS | Record: latitude and longitude, with a map preview | One record key. It is the owner's location: the export dialog should offer to leave it out. |
| Location | Send in calls | Key | Location & APRS | Toggle "Position in voice calls" |  |
| Location | Save GPS position | Radio only |  |  | An action, and not in the DM-32 build. |
| Location | D-STAR TX message | Show | Location & APRS | Text, 20 characters | Already a key (D-STAR mode settings record): add the field next to the other mode settings. |
| Connections | Hotspot allowed | Fix only |  |  | Hide on the radio when the hotspot isn't built. If a build has it, give it a key then. |
| Connections | Answer radio checks | Key | Data & network | Toggle | Radio core key table. |
| Connections | Answer call alerts | Key | Data & network | Toggle | Radio core key table. |
| Connections | TFTP codeplug write | Radio only |  |  | A codeplug must not be able to grant itself write access: keep it a radio-side permission. |
| Connections | Message format | Key | Data & network | List: ETSI IP text / ETSI short data / Motorola TMS |  |
| Connections | Accept zone shares | Radio only |  |  | Not in the DM-32 build. |
| Connections | USB network at start | Radio only |  |  | Not in the DM-32 build. |
| Connections | PC answers data + USB address | Fix only |  |  | Hide on the radio without the USB network that stores them. |
| Connections | Data services: ARS server, IP gateway | Have | Data & network | DMR ID or Off | Keys 0x0001, 0x0002. |
| Power saving | Battery saver | Key | Power | Toggle, plus sleep level and idle time | Today the clone export carries the level and idle time; give them keys too. |
| Power saving | Auto power off | Key | Power | List: Off / 30 min / 1 h / 2 h |  |
| Power saving | Low battery warning | Key | Power | Slider 5-30 % |  |
| Keys | Long press time | Key | Buttons | Slider 400-1200 ms |  |
| Keys | Key repeat | Key | Buttons | Slider 60-300 ms |  |
| Keys | Up/Down on Home | Key | Buttons | List: Channel / Zone / Talk target |  |
| Keys | SK1, SK1 hold, SK2, SK2 hold, P1, P1 hold, P2, P2 hold | Show | Buttons | A picture of the radio with each key's press and hold lists | Already in the codeplug (quick-key slots, EEPROM 0x7524): decode them. Show what Default does on each key: Monitor, Monitor while held, A/B, Dual watch on/off, Prev zone, Next zone. Fix the radio's labels the same way. |
| Key lock | Auto lock | Key | Buttons | List: Off / 30 s / 1 min / 5 min |  |
| Key lock | PTT when locked | Key | Buttons | Toggle |  |
| Key lock | Knob when locked | Radio only |  |  | Hidden on the DM-32: the knob is analog. |
| My radio | DMR ID | Have | Identity | Number |  |
| My radio | Radio name | Fix only | Identity | Text, 8 characters (as now) | The codeplug holds 8 characters (GEN_NAME_LEN 8): the editor is right. Limit the radio's row to 8 too; it offers 16 and drops the rest. |
| My radio | Boot 1, Boot 2 | Have | Identity | Text, 16 characters each |  |
| My radio | Startup image | Have | Identity | Image | Editor only; the radio previews it. |
| My radio | Startup PIN | Radio only |  |  | A PIN never goes in a codeplug file. |
| My radio | CPS read PIN | Radio only |  |  | Same. |
| My radio | Programming lock | Radio only |  |  | Same: the radio's own protection. |
| Advanced | Factory reset | Radio only |  |  | An action. |
| Advanced | Crash log: mode + Send to | Key | Advanced | Record: Off / Ask / Send automatically, and a contact |  |
| Advanced | RX past bands | Key | Advanced | Toggle, with the 16-1120 MHz note | Receive only; safe to carry. |
| Advanced | P25 TX offset | Radio only |  |  | A per-radio correction, like calibration: a codeplug copied to another radio must not carry it. Possibly a read-only display. |
| Advanced | Freq trim | Radio only |  |  | Per-radio calibration, same reason. |
| Tools > Scan | Scan low + Scan high | Key | Scan | Record: two frequencies or Band edge | One record key: the two limits go together. |
| Tools > Scan | Empty-channel dwell | Key | Scan | List 25-500 ms |  |
| Tools > Scan | Resume after call | Key | Scan | List 0-10 s | Today in the clone export only. |
| Tools > APRS | Automatic beacons, Frequency, Power, Interval, SmartBeaconing, Send via, KISS on USB | Key | Location & APRS | One APRS section next to the editor's APRS records | One key each. Path and SSID already come from the codeplug's APRS records: show them there, not twice. |
| Tools > APRS | Path, SSID | Have | Location & APRS | In the APRS records | The radio reads these from the codeplug already. |
| Tools > APRS (no row) | Compressed, after PTT, beacon at boot, narrow, RX, igate, messaging, DMR UDT/LRRP, DMR destination, distance, symbol, AFSK level, TX delay, ambiguity, altitude | Key | Location & APRS | "More" part of the APRS section | Stored on the radio with no menu row: the editor becomes their only control. |
| Tools > Roaming | Roam in this zone | Key | Roaming & SFR | Per zone, in the Zones table | Use the reserved per-zone key family (0x1D00) rather than a radio-wide key. |
| Tools > Roaming | Site survey, Beacon interval, Beacon length, Wake probe | Key | Roaming & SFR | Lists; Site survey as Beacons together / Beacons per site |  |
| No row | TOT warning time, busy channel lockout, TX inhibit | Key | Talk & listen | Advanced part of the tab | The radio core has them, no menu: editor-only controls. |
| No row | Scan resume, hold, VFO dwell, priority | Key | Scan | Advanced part of the tab | Same. |
| No row | Battery off time | Key | Power |  | Same. |
| No row | Roam RSSI, hysteresis, check interval; repeater beacon | Key | Roaming & SFR | Advanced part of the tab | Same. |
| Editor only | Signaling tones (start, end, idle) | Have | Sound | As now | Move next to the other tones. |
| Editor only | Group and Private call hang time | Have | Talk & listen | Show seconds, not raw 0-255 | Sit beside Reply window, which overrides them. |
| Editor only | P25 and NXDN unit IDs | Have | Identity | Number | Identity, not a mode tab. |
| Editor only | YSF source / downlink / uplink, M17 source call signs | Have | Identity | Text | Same. |
| Editor only | Traffic keys (AES, DES, EP, scrambler) | Have | Privacy & keys | As now | Beside the default DMR privacy. |
