<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# DM-32UV settings inventory

Every setting a user can change on the DM-32UV firmware this repository builds, arranged as the radio arranges it,
compared with the web codeplug editor (`cps-work`). The goal is a proper CPS-style settings UI. This is a survey of
the current code. It changes nothing.

**Sources.** The firmware is the tree in `build/current` (RadioFoundry plus the patch series). File references
without a directory prefix are relative to `build/current`. The web editor is `../cps-work` (its paths start with
`cps-work/`).

**Build.** The DM-32 release build is `CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_HOTSPOT=n
CONFIG_NET_HTTP=n CONFIG_SFR=n CONFIG_UI_KAWAII=n` (the HTTP status page off since 2026-12-08; SFR and the fork's
Kawaii UI since 2026-12-12), plus the Makefile, `boards/dm32/config.mk` and `config/features.mk` defaults. The
switches were resolved with `make BOARD=dm32 ... print-config`. Switches that matter below:

- **On:** `UI_SETTINGS`, `KEY_ASSIGN`, `DUAL_WATCH`, `SCAN`, `VFO`, `BCAST_FM`, `DMR_REPLAY`, `VOX`,
  `DIGITAL_RX_TRIM`, `DSTAR_TX_EQ`, `MDC1200`, `SFR`, `SFR_CWID`, `SFR_DUALPATH_RX`, `REF_TRIM`, `RX_EXT`,
  `RX_EXT_ON`, `P25`, `NXDN`, `YSF`, `M17`, `DSTAR`, `DMR_PRIVACY`, `AIR_AES`, `DMR_SMS`, `DMR_TMS`, `DMR_ARS`,
  `DMR_IP_GATEWAY`, `DMR_CONTROL_STATION`, `DMR_ROAMING`, `DMR_EMERGENCY`, `TFTP`, `STARTUP_PIN`, `CPS_FAST`,
  `HOSTLINK`, `CRASH_SCREEN`, `CRASH_REPORT`, `GPS`, `GPS_UTM`, `APRS` (`AFSK`, `DMR`, `RX`), `UI_COLOR`,
  `UI_KAWAII`, `FM_TX_TONES`, `SIG_TONES`, `LANG_ES`.
- **Off:** `HOTSPOT`, `ZONE_SHARE`, `USB_NETWORK`, `DIAG`, `VIBRATE`, `SATELLITE_TLE`, `BACKLIGHT_TEST`,
  `LANG_IT`, `LANG_FR`, `LANG_ZH`, `NET_APRSIS`, `SNMP`.
- **Hardware:** the DM-32's volume knob is analog, so the firmware doesn't read it. There is no vibration motor, and
  the board has no hardware-option rows (`BOARD_HWOPTS` is unset).

**Storage abbreviations.**

| Abbreviation | Where the value lives |
|---|---|
| `st.x` | Field `x` of `settings_t` (`core/settings/settings.h`), the radio's own settings record in flash. |
| `rs.x` | Field `x` of the radio core's `radio_settings_t` (`core/radio/radio.h:103`). It is saved into the `rs_*` fields of `settings_t` (`core/radio/radio_sm.c:9681-9740`). |
| `kv 0xNNNN` | A key of the codeplug's keyed settings area (`docs/spec/codeplug-settings.md` 3). Where a key is present, it overrides the radio's own copy. |
| RAM | Not stored. The value is lost at power-off. |

"Default" in the tables means the value a new or factory-reset radio has: `settings_defaults()`
(`core/settings/settings.c:44`), `radio_settings_default()` (`core/radio/radio_sm.c:226`), the data service
(`core/dmr/dmrDataService.c:71`) and the UI's RAM table (`core/ui/ui_svc_stub.c:269`).

## 1. The radio's settings tree

The Settings hub lists eleven groups, numbered 1-9 then 0 (`core/ui/ui_menus.c:9856-9867`). A twelfth group, Zone
scan speed, is reached only from Tools > Scan (1.12).

Row types:

- **Toggle:** OK flips the value between On and Off.
- **List:** OK opens a spinner of named values.
- **Number:** a spinner, and digits type the value.
- **Action:** opens a screen.

Rows a radio can't use stay visible but are dimmed, and OK says why (`set_why_not`, `ui_menus.c:10206`). Some rows are
removed from the list entirely instead (`set_hidden`, `ui_menus.c:9894`).

### 1.1 Settings > Sound (`s_sound`, `ui_menus.c:9543`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| Volume | 0-16 | Speaker volume on radios with no knob. | 8 | `st.volume` | Hidden on DM-32: the knob is analog (`ui_menus.c:9913`). |
| Key tones | On/Off | Beep on key presses. | On | `rs.key_beep` | |
| Tone volume | 0-10 | The loudest a beep gets. Beeps follow the volume up to this level. | 5 (`beep_level` 50) | `rs.beep_level` | |
| Talk permit tone | On/Off | Plays the talk permit when keying, on channels without "no beeps". | On | `rs.talk_permit` (`rs_flags` bit 0x20 inverted) | `BEEP` |
| Call end tone | On/Off | Tone when a DMR call you heard ends. | On | `rs.tones_off` bit, `st.sound_flags` bit 4; kv 0x0003 overrides | `DMR`, `BEEP` |
| TOT warning tone | On/Off | Beep before the TX time-out. | On | kv 0x0004, `sound_flags` bit 5 | |
| Battery tone | On/Off | Low and critical battery tones. | On | kv 0x0005, bit 6 | |
| TX denied tone | On/Off | Tone when PTT is refused or the time-out cuts a transmission. | On | kv 0x0006, bit 7 | |
| Scan stop tone | On/Off | Short beep when a scan stops on a signal. | Off | `rs.scan_beep` | `SCAN` |
| Emergency tone | On/Off | Alarm sound for a received emergency. | On (`dmr_emergency.h:100`) | `st.em_flags` `NO_TONE` | `DMR_EMERGENCY` |
| Voice prompts | On/Off | Nothing. Always dimmed: "Voice prompts: not in this build" (`ui_menus.c:10215`). | Off | RAM | Never built. |
| Message / alert tones | On/Off | Tone for a new message or call alert. | On | `st.ui_flags` `MESSAGE_TONE` | |
| Talk permit sound | Default, Chirp, Triple beep | See below. | Default | `rs.permit_style` | |
| FM roger beep | Off, Classic, XTS 3000 | Sound sent on air when FM PTT is released. Classic is a tone pair. XTS 3000 is an MDC-1200 end-of-transmission ID. | Off | `rs.roger_beep` (`rs_flags` `ROGER_BEEP`, `rs_fm_roger_mdc`) | `MDC1200` (without it the row is a plain On/Off toggle) |
| FM MDC PTT ID | Off, At start, At end, Start and end | When an FM channel that has no ID of its own sends the MDC-1200 ID. | Off | `rs.fm_mdc_when` | `MDC1200` |
| FM MDC unit ID | 0-65535 (decimal) | The MDC-1200 unit ID used by the two rows above. | 0 (unset) | `rs.fm_roger_mdc_id` | `MDC1200` |
| DMR Motorola roger | On/Off | Local tone in your own speaker when DMR PTT is released. Nothing is sent on air. | Off | `rs.dmr_roger` | |
| Digital RX level | Off (0 dB), +6 dB, +12 dB, -6 dB, -12 dB, -18 dB, Auto up, Auto level | Gain applied to decoded digital voice. Auto up raises a quiet talker only. Auto level also lowers a loud one (`core/radio/digital_rx_trim.h:13`). | Off (0 dB) | `st.digital_rx_trim` | `DIGITAL_RX_TRIM` |
| Digital RX bass | -12..+12 dB, steps of 3 | Bass shelf on decoded digital voice. | 0 | `st.digital_bass_db` | `DIGITAL_RX_TRIM` |
| Digital RX treble | -12..+12 dB, steps of 3 | Treble shelf on decoded digital voice. | 0 | `st.digital_treble_db` | `DIGITAL_RX_TRIM` |

**Talk permit sound: what Default does.** Default plays each mode's own sound (`permit_sound`,
`core/radio/radio_sm.c:287, 3090, 8645, 8653`):

- DMR: the chirp.
- P25, NXDN and the other air modes: a triple beep.
- FM: no permit sound at all. An FM permit is played only when Chirp or Triple beep is chosen.

Chirp and Triple beep force that one sound in every mode, FM included.

### 1.2 Settings > Display (`s_display`, `ui_menus.c:9589`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| Brightness | 10-100 %, steps of 10 | Backlight level. Also on Quick tile 9. | 100 % | `st.brightness` | |
| Backlight Dim/Off | 5s/20s, 10s/40s, 30s/2m, 1m/4m, 2m/8m, 10s/dim, 30s/dim, 1m/dim, 2m/dim, Never | The first time dims the backlight. The second turns it off (always 4x the first). "x/dim" dims and never turns off. | 30s/2m | `rs.backlight_dim_s`, `rs.backlight_off_s` | |
| Theme | Pink\*, Light, High contrast, Night (red), Black/orange | Color scheme. \*Value 0 is labeled "Pink" in this build and "Dark" in other builds. It also reads "Dark" whenever Visual style isn't Pink (`ui_menus.c:9289, 10047`). | Pink | `st.theme` bits 0-1, `st.home_flags` `ORANGE_THEME` | `UI_COLOR`, `UI_KAWAII` |
| Highlight color | Default, Red, Orange, Yellow, Teal, Light blue, Purple, Pink | Accent color. Default is the theme's own highlight (blue in Dark, `ui_svc.h:631`). Dimmed under Black/orange, and under Night unless Theme is changed. | Default | `st.accent` bits 0-2 | `UI_COLOR` |
| Filled status bar | On/Off | Top strip filled with the highlight color (On) or drawn on the background (Off). | On | `st.accent` bit 3 inverted | `UI_COLOR` |
| Large text | On/Off | Accessibility: larger fonts. | Off | `st.ui_flags` | |
| Hint row | On/Off | Bottom row of key hints. | On | `st.ui_flags` | |
| Talkgroup name first | On/Off | Home's talk line shows the talkgroup name before its number. Also a key function. | Off | `st.updown_home` bit 7 | `DMR` |
| Visual style | Pink, RadioFoundry, Centered Home, Factory Classic | Home screen layout family. | Pink | `st.classic_style` | `UI_COLOR`, `UI_KAWAII`; panels at least 200x300 |
| Large channel name | On/Off | In the Pink style, Home emphasizes the channel name over the frequency. | Off | `st.home_name_first` | `UI_KAWAII`; only while that style is in use |
| Status LEDs | Default, Scan amber, Off | Default: red on TX, green on RX, plus the warning flashes (deny, stuck PTT). Scan amber: the same, plus a 125 ms amber blink every second while a VFO or zone scan listens. Off: no LEDs at all (`radio_sm.c:703-742`). | Default | `rs.led_mode` | Scan amber needs `SCAN` |
| Zone name on Home | On/Off | Shows the zone name on Home. | On | `st.home_flags` `NO_ZONE` inverted | |
| Home text color | Default, Red ... Pink (as Highlight) | Home's foreground text. Default is the theme's own text color. | Default | `st.home_text_color` | `UI_COLOR` |
| Hide second watch pane | On/Off | In dual watch, Home shows one pane only. | Off | `st.home_flags` `COMPACT_DUAL` | `DUAL_WATCH` |
| Scan channel number | On/Off | While scanning, Home shows the channel's number prefix. | On | `st.home_flags` `NO_SCAN_NUMBER` inverted | `SCAN` |
| Units | Metric, Imperial | Distances, speeds and altitudes. | Metric | `st.home_flags` `IMPERIAL` | |
| Language (action) | English, Español | Language of the menus. A catalog this image was built without is dimmed and says "Not in this build" (`docs/spec/ui.md` 2, Language). | Build default (English) | `st.lang` | `LANG_*`: only ES is built |

### 1.3 Settings > Talk & listen (`s_talk`, `ui_menus.c:9632`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| Reply window | 0-30 s | After a DMR call, PTT replies to the caller or talkgroup for this long. Unset, it shows and uses the codeplug's group hang time rounded up to whole seconds, or 10 s without one (`ui_svc_radio.c:836-848`). | Codeplug hang time | `rs.reply_s` (0xFF = codeplug) | `DMR` |
| TX timeout | Off, 30 s, 1 min, 2 min, 3 min, 5 min, 10 min | Radio-wide transmit time-out, for channels whose own is "Radio's". | 3 min | `rs.tot_s` | |
| Default squelch | 0-9 | Squelch for FM channels and the VFO with no level of their own. | 5 | `st.squelch` (0xFF = unset, shown as 5) | |
| VFO step | Auto, 2.5, 5, 6.25, 8.33, 10, 12.5, 20, 25, 50, 100 kHz | VFO tuning step. Auto: 6.25 kHz in D-STAR, 25 kHz for 25 kHz width or AM, else 12.5 kHz (`radio_sm.c:205-218`). | Auto | `st.vfo_step_hz` (0 = Auto) | `VFO` |
| FM broadcast step | 200 kHz, 100 kHz | VFO step in the broadcast band. 200 kHz steps on the odd tenths (88.1, 88.3 MHz). | 200 kHz | `rs.bcast_step` | `VFO`, `BCAST_FM` |
| Mic gain | 0-10 | Microphone level, 2 dB a step. 5 is the board's own level. Dimmed while Mic AGC is on, except on D-STAR. | 5 | `st.mic_gain` | |
| Mic AGC | On/Off | Vocoder automatic gain on DMR TX. | Off | `st.accent` bit 7 | `DMR`; vocoder support (DM-32: yes) |
| Mic noise reduction | On/Off | Vocoder background noise suppression on DMR TX. | On | `st.accent` bit 6 inverted | as above |
| Monitor by default | On/Off | Digital monitor (hear every talkgroup and color code) on whenever a DMR channel is selected. | Off | `st.ui_flags` `HEAR_ALL` | |
| Show talker alias | On/Off | Shows received talker aliases. | On | `st.ui_flags` `ALIAS` | `DMR_TALKER_ALIAS` |
| Dual watch talk back | On/Off | After a call on the other dual-watch channel, PTT transmits there for a while. | Off | `st.ui_flags` `DUAL_TALK_BACK` | `DUAL_WATCH` |
| Dual watch delay | 0.5, 1, 1.5, 2, 3, 5 s | After a signal ends, stay on its channel this long. | 1 s | `rs.dual_delay_ms` | `DUAL_WATCH` |
| SFR receive | Repeater, First copy, Dual-path RX | What a single-frequency-repeater user channel plays: the repeat only, whichever copy arrives first, or both paths. | Repeater | `rs.sfr_rx` | `SFR` (Dual-path needs `SFR_DUALPATH_RX`) |
| SFR CW ID | Off, 5, 10, 15, 30 min | The SFR repeater's Morse ID interval. | Off | `rs.sfr_cwid` | `SFR_CWID` |
| Record calls | On/Off | Records DMR calls for the Replay call key during this session. | Off | RAM (radio core) | `DMR_REPLAY` |
| VOX sensitivity | 1-10 | VOX trigger level. 10 is the most sensitive. | 5 | `rs.vox_level` | `VOX` |
| VOX delay | 0-5000 ms, steps of 100 | Hang time after the voice stops. | 1500 ms | `rs.vox_tail_ms` | `VOX` |
| D-STAR TX tone | Normal, Low cut, Bright | Microphone shaping before the D-STAR encoder. Normal: no filter. Low cut: the band below about 580 Hz at half level (-6 dB). Bright: at a quarter (-12 dB) (`core/dstar/tx_eq.h:28-40`). | Normal | `st.dstar_tx_eq` | `DSTAR_TX_EQ` |

**VOX on/off is not here.** The radio-wide VOX switch (`rs.vox`: off or all FM channels) is only on Quick tile 6
(FM). Each channel's VOX row decides whether VOX applies there (2).

### 1.4 Settings > Privacy (`s_privacy`, `ui_menus.c:9675`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| This channel's key (action) | opens the channel editor at its key row | Reads "The VFO's key" in the VFO. | | the channel | `DMR_PRIVACY`, `CHANNEL_EDIT` |
| Global type | Off, Motorola, Anytone | Radio-wide DMR Basic Privacy, for DMR channels whose Privacy is "Radio's". Dimmed when the channel in use has its own. | Off | `st.privacy_type[0]` | `DMR_PRIVACY` |
| Global key | 1-255 (Motorola), 0-65535 (Anytone) | Key value. Dimmed until a type is picked. | | `st.privacy_key[0]` | |

### 1.5 Settings > Location (`s_location`, `ui_menus.c:9701`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| GPS | On/Off | Powers the GPS module. | On | `st.gps` | needs a GPS (DM-32: `CAP_GPS`) |
| Position format | Degrees, Deg min sec, Grid, UTM | How positions are shown. | Degrees | `st.pos_format` | UTM: `GPS_UTM` |
| Send position | Off, 1, 5, 15 min | **Stored only. No code reads it** (`settings.h:114` "kept only"; the only uses are `ui_svc_storage.c:297, 698`). The real beacon interval is Tools > APRS > Interval. | Off | `st.pos_send_s` | |
| Answer GPS requests | On/Off | Answers a dispatcher's LRRP position request. | On | `ds.lrrpReply` | `DMR_LRRP` |
| Position source | Auto, GPS, Computer, Fixed | Auto: a GPS fix under 60 s old, else a computer (NMEA over USB) fix under 60 s old, else the fixed position (`docs/spec/position.md` 1). | Auto | `st.aprs_pos_src` | `POSITION`; Computer needs `APRS` |
| Fixed position (action) | Latitude, Longitude ("Not set") | Typed fixed position. | Not set | `st.aprs_lat`, `st.aprs_lon` | |
| Send in calls | On/Off | Sends our position inside voice calls: DMR GPS Info, YSF, M17 and D-STAR (D-PRS). | Off | `st.aprs_flags2` `DMR_GPS` | `DMR_GPS` |
| Save GPS position (action) | | Copies the current fix into the fixed position. | | | `GPS` and `SATELLITE_TLE`. Not in the DM-32 build. |
| D-STAR TX message (action) | text, 20 characters | The D-STAR slow-data message. | empty | kv 0x0A00 + D-STAR kind (`core/dstar/dstar_codeplug.h:11`) | `DSTAR`, `CHANNEL_EDIT` |

### 1.6 Settings > Connections (`s_connections`, `ui_menus.c:9724`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| Hotspot allowed | On/Off | Lets a host turn the radio into an MMDVM hotspot. **No effect in the DM-32 build:** `CONFIG_HOTSPOT=n` leaves out the code that reads it (`core/hostlink/hostlink.c:301`), but the row is still shown. | On | `st.hotspot_allowed` | shown always |
| Answer radio checks | On/Off | Replies to DMR radio checks. | On | `ds.radioCheckReply` | DMR data |
| Answer call alerts | On/Off | Acknowledges DMR call alerts. | On | `ds.callAlertAck` | DMR data |
| TFTP codeplug write | On/Off | Allows codeplug writes over TFTP. | On | `st.net_flags` `TFTP_NO_WRITE` inverted | `TFTP` |
| Message format | ETSI, ETSI short, Motorola | DMR text message format. ETSI = ETSI IP text. ETSI short = ETSI defined short data. Motorola = TMS. | ETSI | `ds.smsFormat` | `DMR_SMS`; Motorola needs `DMR_TMS` |
| Accept zone shares | On/Off | Accepts zone and channel shares from other radios. | On | `st.zs_offers` | `ZONE_SHARE`. Not in the DM-32 build. |
| USB network at start | On/Off | USB comes up as a network adapter. | Off | `st.usb_mode` | `USB_NETWORK` and `HOSTLINK`. Not in the DM-32 build. |
| PC answers data | On/Off | The PC is the endpoint of the radio's IP data (control station). | Off | `st.net_flags` `PASSTHROUGH` | `DMR_CONTROL_STATION`. Built on DM-32, but its getter and setter are compiled only with `USB_NETWORK` (`ui_svc_storage.c:480`). Effect on DM-32: unknown, probably RAM only. |
| USB address | By DMR ID, 192.168.10.x | Address plan of the USB link. | By DMR ID | `st.net_flags` `FIXED_LINK` | Same as the row above. |
| Data services (action) | ARS server, IP gateway: a DMR ID or Off | The ARS presence server, and the radio that takes off-net IP packets. | Off | kv 0x0001, kv 0x0002, plus `st.ds_ars_server`, `st.ds_ip_gateway` | `DMR_ARS` / `DMR_IP_GATEWAY` |

### 1.7 Settings > Power saving (`s_power`, `ui_menus.c:9754`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| Battery saver | On/Off | Receiver sleep when idle (radio-wide). | Off | `rs.rx_save` | `BATTERY_SAVE`; hidden without a battery |
| Auto power off | Off, 30 min, 1 h, 2 h | Switches off after this long without use. | Off | `st.auto_off_min` | |
| Low battery warning | 5-30 %, steps of 5 | Warning banner level. | 15 % | `st.low_batt_pct` | hidden without a battery |

### 1.8 Settings > Keys (`s_keys`, `ui_menus.c:9790`)

| Row | Options | Default | Stored in |
|---|---|---|---|
| Long press time | 400-1200 ms, steps of 100 | 600 ms | `st.long_press_ms` |
| Key repeat | 60-300 ms, steps of 20 | 120 ms | `st.repeat_ms` |
| Up/Down on Home | Channel, Zone, Talk target | Channel | `st.updown_home` bits 0-1 |
| SK1, SK1 hold, SK2, SK2 hold, P1, P1 hold, P2, P2 hold | the key functions below | Default | Open-firmware codeplug quick-key slots, EEPROM 0x7524 (`docs/spec/ui.md` 3.1) |

Key assignment needs `KEY_ASSIGN`. The DM-32 lists two side keys (SK1, SK2) and two home keys (P1 = Left arrow,
P2 = Right arrow) (`boards/dm32/board.c:88-92`).

**Press functions.** Default, Nothing, Monitor, Talk target, Power level, Next zone, Prev zone, Scan, Key lock, Home
zone, Tone burst, Copy to VFO, VFO/Channel, Call back, TG name / number, A/B, Dual watch, Replay call, Scan skip,
Monitor toggle, Link, Timeslot.

**Hold functions.** The same list without Monitor and Tone burst, plus Emergency (`ui_menus.c:9340-9442`).

**P1 and P2** don't offer Monitor, Tone burst or Emergency (`keyassign_home_allowed`).

What each function does is in `docs/spec/ui.md` 3.1. Three need a note:

- **Home zone:** the codeplug's first zone.
- **Call back:** talk to the last call heard.
- **A/B:** switches between the two dual-watch channels.

**What "Default" does on each DM-32 key** (`boards/dm32/board.c:63-85`, `core/input/keyassign.c:126-147`,
`core/ui/ui_app.c:1331-1337, 3076-3166`):

| Row | Default does | Settings shows |
|---|---|---|
| SK1 | Monitor. FM: squelch open while held. DMR: a tap toggles digital monitor. | "Default" |
| SK1 hold | No separate hold action: the key keeps monitoring while held. **If SK1's press is changed to anything but Monitor, SK1 hold "Default" becomes Nothing** (`keyassign.c:134-137`). | "Default" |
| SK2 | A/B: switches between the dual-watch channels. With dual watch off it only shows "Turn on dual watch first" (`ui_dual.c:842-850`). The comment in `keyassign.h:41` says it starts dual watch; the code doesn't. | "Default" |
| SK2 hold | Dual watch on/off. Without `DUAL_WATCH` it would be scan on/off. | "Default" |
| P1 / P1 hold | Previous zone on Home. In dual watch, picks A. Left arrow in menus. | "Prev zone" (`ui_menus.c:10017-10034`) |
| P2 / P2 hold | Next zone on Home. In dual watch, picks B. Right arrow in menus. | "Next zone" |

The firmware already spells out Default for P1 and P2 but not for SK1 and SK2. That is the owner's "Default never says
what it does" case.

### 1.9 Settings > Key lock (`s_lock`, `ui_menus.c:9686`)

| Row | Options | What it does | Default | Stored in | DM-32 |
|---|---|---|---|---|---|
| Auto lock | Off, 30 s, 1 min, 5 min | Locks the keys after this long without a key press. | Off | `st.auto_lock_s` | |
| PTT when locked | On/Off | PTT and tone burst still work while the keys are locked. | On | `st.ui_flags` `PTT_LOCKED` | |
| Knob when locked | On/Off | Whether the volume knob works while locked. | On | `st.sound_flags` `KNOB_LOCK` inverted | Hidden: the MCU doesn't read the DM-32 knob |

### 1.10 Settings > My radio (`s_my_radio`, `ui_menus.c:9803`)

**DMR ID, name, splash (action).** The rows (`ui.md` 2, My Radio):

| Row | Value | Stored in |
|---|---|---|
| DMR ID | 1-16776415 | codeplug general record |
| Radio name | up to 16 characters | codeplug (`codeplug_set_radio_name`) |
| Boot 1, Boot 2 | 16 characters each | codeplug boot text |
| Preview splash | view only | |

**PIN actions.** "Set or change startup PIN" and "Remove startup PIN" store `st.pin_salt` and `st.pin_verifier`
(`STARTUP_PIN`). "Set or change CPS read PIN" and "Remove CPS read PIN" store `st.cps_read_*` (`CPS_FAST`). "Set or
remove programming lock" stores `st.pin_protect_programming`. "CPS lock / unlock" acts at once.

**About.** A text page.

### 1.11 Settings > Advanced (`s_advanced`, `ui_menus.c:9820`)

| Row | Options | What it does | Default | Stored in | Switch / DM-32 |
|---|---|---|---|---|---|
| About, Codeplug | | Info pages. | | | |
| Diagnostics | | | | | `DIAG`. Not in the DM-32 build. |
| Factory reset | | Resets `settings_t` and erases the native area. | | | |
| Crash log (action) | After a crash: Off, Ask, Auto; Send to: a contact | After a crash, the radio sends nothing (Off), asks (Ask), or sends the report at once over DMR to "Send to" (Auto). | Off, Not set | `st.accent` bits 4-5; contact in `st.theme` / `st.updown_home` spare bits | `CRASH_SCREEN`, `CRASH_REPORT` |
| RX past bands | On/Off | Receives outside the rated bands (16-1120 MHz table). Also in Tools. | On (`RX_EXT_ON`) | `st.cp_flags` `RX_EXT` | `RX_EXT` |
| P25 TX offset | -1000..+1000 Hz, steps of 50 | Transmit frequency correction for P25 only. | 0 | `rs.p25_tx_offset_steps` | `P25` |
| Freq trim | -10.0..+10.0 ppm | Reference oscillator trim, on its own page. | 0 | `st.ref_trim_ppb` | `REF_TRIM` |
| Hardware | | | | | Not on DM-32 |

### 1.12 Settings reached outside the Settings menu

**Tools > Scan** (`ui_menus.c:10869-10979`):

| Row | Options | What it does | Default | Stored in |
|---|---|---|---|---|
| Start/Stop scan | | Action. | | |
| Scan low, Scan high | a frequency, or Auto | VFO scan limits. Auto = the band edge. Long OK clears the value. | Auto | `rs.scan_lo_hz`, `rs.scan_hi_hz` |
| Zone scan speed > Empty-channel dwell | 25, 50, 75, 100, 150, 250, 500 ms | How long zone scan listens on a silent channel. | 25 ms | `rs.zone_scan_dwell_ms` |
| Zone scan speed > Resume after call | 0, 0.5, 1, 2, 3, 5, 10 s | Wait after a call before scanning on. | 2 s | `rs.scan_delay_ms` |

`docs/spec/ui.md` 2 still says Tools has a "Zone scan speed" row of its own. In the build it is hidden
(`tool_shown`, `ui_menus.c:8206`) and reached through Tools > Scan.

**Tools > APRS** (`core/ui/ui_aprs.c:50-318`). All of these are stored in `st.aprs_*`. The values in the 1.12 APRS
rows are what this screen shows and what `aprs_cfg_default` (`core/aprs/aprs.c:24`) sets; neither table checks them
on the radio.

| Row | Options | Default |
|---|---|---|
| Automatic beacons | On/Off | Off |
| Frequency | N America, Europe, Australia, New Zealand, Japan, China, Custom, Brazil | N America |
| Power | As channel, then each level | As channel |
| Path | None, WIDE1-1, WIDE1-1,WIDE2-1, WIDE2-1, WIDE2-2 | WIDE1-1,WIDE2-1 |
| SSID | 0-15 | 7 |
| Interval | Off, 1, 2, 5, 10, 30 min | 10 min |
| SmartBeaconing | On/Off | On |
| Send via | AFSK, DMR, Both | AFSK |
| KISS on USB | On/Off | Off |

The screen also has two actions: "Send position now" and "Stations heard".

**APRS settings stored with no radio row:** compressed, after PTT, beacon at boot, narrow, RX on, igate, messaging,
DMR UDT/LRRP, the DMR destination, distance, symbol, AFSK level, TX delay, ambiguity and altitude.

**Tools > Roaming** (`ui_menus.c:7446-7640`, `DMR_ROAMING`):

| Row | Options | Default | Stored in |
|---|---|---|---|
| Roam in this zone | On/Off, for this zone | Off | `st.roam_zones` |
| Site survey | Synced, Per site, Off | Synced | `rs.roam_survey` |
| Beacon interval | 60 s, 2/5/10 min, None, 10/15/20/30 s | 60 s | `rs.roam_beacon_s` |
| Beacon length | 4, 5, 6, 8, 10, 1, 2, 3 s | 4 s | `rs.roam_beacon_len_s` |
| Wake probe | On/Off | Off | `rs.roam_probe` |

"Roam now" and "Lock to this site" are actions.

**Tools > RX past bands** is the same setting as Advanced > RX past bands.

**Quick settings (`*`).** Nine tiles per mode (`core/ui/ui_screens.c:6216-6268`):

| Mode | Tiles |
|---|---|
| FM | Power, Squelch, Tone, Mode/To VFO, Monitor, VOX, Dual watch, Bandwidth, Brightness |
| DMR | Power, Timeslot, Color code, Mode/To VFO, Hear all, Privacy, Dual watch, Talk to, Brightness |
| P25, NXDN, YSF, M17 | Power, NAC/RAN/DG-ID, Tone, Mode, Hear all, VOX, Dual watch, Talk group, Brightness |

Mode-specific swaps: Link, YSF destination and data type, M17 destination, NXDN trunk, Talkaround, AES, Split.

Most tiles are temporary changes to the channel in use. Save to channel makes them permanent. Three tiles change
radio-wide settings:

- **Brightness** saves Settings > Display > Brightness.
- **VOX** toggles radio-wide VOX off/all (`ui_svc_radio.c:109`, `rs.vox`). **No Settings row exists for it.**
- **Hear all** toggles the digital monitor latch (RAM).

**Radio core settings with no row anywhere** (stored in `rs_*` and carried by the editor's DM-32 clone only):

- `tot_warn_s` (10 s)
- `bcl` busy channel lockout (Off)
- `tx_inhibit`
- `scan_resume`, `scan_hold_s`, `scan_dwell_ms` (VFO and dual watch)
- `scan_priority`
- `rx_save_idle_s`, `battery_off_s`
- `vox` channel mode (`RADIO_VOX_CHANNEL`)
- `roam_rssi_dbm`, `roam_hyst_db`, `roam_check_s`
- `rpt_beacon`

The SNMP and APRS-IS fields aren't built on DM-32.

### 1.13 Count

The DM-32 release build's Settings groups hold 110 rows:

| Group | Rows |
|---|---|
| Sound | 20 |
| Display | 17 |
| Talk & listen | 18 |
| Privacy | 3 |
| Location | 8 |
| Connections | 9 |
| Power saving | 3 |
| Keys | 11 |
| Key lock | 3 |
| My radio | 8 |
| Advanced | 7 |
| Zone scan speed | 2 |

The rows with a value number 93. Two of them, Volume and Knob when locked, are hidden on the DM-32. The rest are
actions.

The screens behind actions and in Tools add 27 more values:

| Screen | Values |
|---|---|
| My radio | DMR ID, Radio name, Boot 1, Boot 2 |
| Data services | ARS server, IP gateway |
| Fixed position | Latitude, Longitude |
| Crash log | After a crash, Send to |
| D-STAR TX message | the message |
| Scan | Scan low, Scan high |
| Roaming | Roam in this zone, Site survey, Beacon interval, Beacon length, Wake probe |
| APRS | 9 rows |
| Quick tiles | VOX |

That makes about **118 user-settable radio-wide values** in the release build. Of these, 91 are Settings rows the
DM-32 shows.

## 2. Per-channel settings by mode

The channel editor shows the rows for the copy's mode (`ced_build`, `ui_menus.c:3665-3775`; labels in `chinfo_item`,
`ui_menus.c:3990-4031`).

**Every mode:** Name, Number, Mode, RX, TX, Power, RX only, TX time-out, Scan, Battery saver, Zones, plus the actions
Tune to this ch, Save and Save as new channel.

| Row | Options |
|---|---|
| Power | the board's levels L-, L, M, M+, H, then "Radio's" |
| TX time-out | "Radio's", 15-495 s |
| Scan | Scanned / Skipped |
| Battery saver | On/Off: the channel's `no_eco` bit |

Where there is a network to pick (`DMR_NETWORKS`), a channel also gets Network, Hotspot prefix, Width, Default TG
and Sends (read only).

| Mode | Rows of its own |
|---|---|
| FM | Bandwidth (12.5/25 kHz), RX CTCSS/DCS, TX CTCSS/DCS, VOX, Tone burst. With `MDC1200`: ID type (Off/MDC-1200), Send ID (Off/At start/At end/Start and end), Own ID (hex), Decode IDs. |
| DMR | Color code, Timeslot, TX contact, RX group list, Own ID ("Radio's" or an ID), Direct mode, CRC rejects (with `DMR_CRC_DIAG`), Talk permit beeps, Talker alias TS1, Talker alias TS2, Privacy ("Radio's", Off, Moto Basic, Moto Enhanced, AES-256, AES-128), Key ID |
| P25 | NAC (rx/tx hex), Talkgroup / unit, Own ID, Talkaround (On/Auto), Talker alias, AES-256 key (Off/ID; hidden when the channel uses DES) |
| NXDN | RAN, Rate (9600/4800 bit/s), Trunk (Off/Group/All groups), Talkgroup / unit, Own ID, AES-256 key, NXDN scrambler |
| YSF | DG-ID, Data type (V/D-1, Data FR, DN, VW), Low deviation, Destination, TX contact, Own ID |
| M17 | CAN, Destination |
| D-STAR | URCALL (blank = CQCQCQ), RPT1, RPT2 (blank = DIRECT) |
| AM (listen bands) | No tones, VOX, burst, TX, power or TOT rows |

## 3. Web editor coverage

Sources: the Radio tab (`cps-work/static/js/editor/app.js:489-576`), the general record (`records.js:382-413`), the
keyed keys (`kv.js`), the mode records (`modesview.js:256-392`), and the "Export/Import DM-32 clone" dialog
(`dm32clone.js:10-17`), which copies some radio core settings over the debug link but doesn't let you edit them.

Legend:

- **Yes:** shown and editable.
- **No:** not in the editor.
- **Clone:** carried only by the clone dialog. The values are not shown and can't be edited.
- **Kept:** in the image and preserved unchanged, but not shown.

### 3.1 Radio settings and the editor

| Radio setting | Editor | Editor label / note |
|---|---|---|
| Sound > Call end, TOT warning, Battery, TX denied tones | Yes | "Call End Tone" etc. The choices are Not set / On / Off (kv 0x0003-0x0006). |
| Sound > Tone volume, Key tones | Clone | `beep_level`, `key_beep` |
| Sound > FM roger beep | Clone | `roger_beep` (0-2). The MDC ID and MDC timing are not cloned. |
| Every other Sound row (talk permit tone and sound, scan stop, emergency, message, FM MDC PTT ID / unit ID, DMR roger, digital RX level, bass, treble) | No | |
| Display > Theme | Clone | `theme` 0-4 |
| Every other Display row (brightness, backlight, highlight, strip, large text, hints, TG name first, visual style, large channel name, LEDs, zone name, home text color, hide second pane, scan number, units, language) | No | A note on the Radio tab says to change Visual style and Hide second watch pane on the radio (`app.js:556`). |
| Talk > Reply window | Clone (`reply_s`) and Yes, indirectly | The editor's "Group Call Hang Time" and "Private Call Hang Time" are the codeplug values the radio falls back to when Reply window is unset. Steps are 0.5 s, raw 0-255. |
| Talk > TX timeout | Clone | `tot_s` |
| Talk > Dual watch delay | Clone | `dual_delay_ms` |
| Talk > VOX sensitivity, VOX delay | Clone | `vox_level`, `vox_tail_ms`. Radio-wide VOX on/off is also `vox` (Clone). |
| Every other Talk row (squelch, VFO step, broadcast step, mic gain, AGC, noise reduction, monitor by default, talker alias, talk back, SFR receive, SFR CW ID, record calls, D-STAR TX tone) | No | |
| Privacy > Global type, Global key | No | The editor's Traffic keys are the AES, EP, DES and scrambler keyring (kv 0x1900 family), not Basic Privacy slot 1. |
| Location > all rows | No | The D-STAR TX message (kv 0x0A00 + D-STAR) has no editor row either. The editor's APRS tab edits the codeplug's APRS records, which are separate. The radio takes only the path and SSID from them (`settings.h:150`). |
| Connections > Data services (ARS server, IP gateway) | Yes | "ARS Server", "IP Gateway" (kv 0x0001, 0x0002) |
| Every other Connections row (hotspot allowed, radio checks, call alerts, TFTP write, message format, PC answers data, USB address) | No | |
| Power saving > Battery saver | Clone | `rx_save` (0-3: the editor clone knows sleep levels the radio toggle doesn't). `rx_save_idle_s` and `battery_off_s` are clone-only too. |
| Power saving > Auto power off, Low battery warning | No | |
| Keys > all rows, including SK1, SK2, P1 and P2 assignment | No | The quick-key slots at EEPROM 0x7524 are kept, not decoded. |
| Key lock > all rows | No | |
| My radio > DMR ID | Yes | "DMR ID" |
| My radio > Radio name | Yes, but limited | "Radio Name", **at most 8 characters** in the editor (general record 0x00-0x07) against 16 on the radio's row. Whether the radio stores more than 8 in the codeplug is unknown. |
| My radio > Boot 1, Boot 2 | Yes | "Boot Text Line 1/2" |
| My radio > startup image | Yes (editor only) | "Startup image" (kv 0x2000). The radio only previews it. |
| My radio > PINs, programming lock | No | |
| Advanced > Crash log, RX past bands, P25 TX offset, Freq trim | No | |
| Tools > Scan low/high, Empty-channel dwell | No | |
| Tools > Resume after call | Clone | `scan_delay_ms` |
| Tools > APRS rows | No | Except path and SSID through the codeplug APRS records (see Location). |
| Tools > Roaming radio-wide rows | No | Roaming Site is a per-channel checkbox in the editor. |

### 3.2 Per-channel rows

The editor covers every radio row:

- FM: tones, VOX, burst, MDC.
- DMR: color code, timeslot, contact, list, own ID, direct mode, CRC rejects, privacy and key, talker alias, beeps.
- P25, NXDN, YSF, M17 and D-STAR rows.
- Scan skip and battery saver.

It also has fields the radio's editor lacks:

- FM squelch per channel.
- Separate Zone and All-channel scan skip.
- Roaming site.
- The APRS configuration and fixed location.
- Single Frequency Repeater role, framing, slot, hang time and outbound color code.
- P25 and NXDN Selective squelch.
- YSF deviation as Wide/Narrow (the radio shows "Low deviation" On/Off).
- DMR Tier III and P25 trunking channels.

### 3.3 Editor settings with no radio menu

| Editor setting | Where it is stored |
|---|---|
| Signaling tones: Transmit start / Transmit end / Channel clear, each with DMR output, FM output and a 10-step tone chain | kv 0x0007-0x0009 (`SIG_TONES`) |
| Group / Private Call Hang Time | general record 0x18-0x19 |
| Startup image | kv 0x2000 |
| P25 Unit ID | kv 0x0A02 |
| NXDN unit ID | kv 0x0A04 |
| YSF Source / Downlink / Uplink call sign | kv 0x0A06 |
| M17 Source call sign | kv 0x0A07 |
| Traffic keys: P25 AES-256 and DES-OFB, NXDN AES-256, DMR AES-256, AES-128 and EP, NXDN scrambler | kv 0x1900 family. The radio types keys per channel only. |
| Systems (trunking), Networks, RX Group Lists, DTMF Contacts, APRS records, DMR ID database | their own tabs |

## 4. Vague or misleading labels

| Where | Label | What it actually does | Suggested wording |
|---|---|---|---|
| Keys > SK1 | Default | Monitor (FM squelch open while held; DMR tap toggles digital monitor). | "Monitor (default)" |
| Keys > SK1 hold | Default | Keeps monitoring while held. Becomes **Nothing** once SK1's press is changed (`keyassign.c:134-137`): the same label means two things. | "Monitor while held (default)". When the press is changed, show "Nothing". |
| Keys > SK2 | Default | A/B (other dual-watch channel). Only a toast when dual watch is off. | "A/B dual watch (default)" |
| Keys > SK2 hold | Default | Dual watch on/off. | "Dual watch on/off (default)" |
| Keys > A/B (any key) | A/B | Doesn't start dual watch, despite the `keyassign.h:41` comment. | "Dual watch A/B" |
| Sound > Talk permit sound | Default | DMR chirp, triple beep in P25/NXDN, **no permit tone on FM**. | "By mode (none on FM)" |
| Sound | Talk permit tone / Talk permit sound | Two rows for one feature. The channel's "Talk permit beeps" is a third. | Merge into one "Talk permit" list: Off, By mode, Chirp, Triple beep. |
| Sound > FM roger beep | Classic | Sends a two-tone roger on air. | "Tone pair" |
| Sound > FM roger beep | XTS 3000 | Sends an MDC-1200 end-of-transmission ID (a radio model's name). | "MDC-1200 ID" |
| Sound > DMR Motorola roger | (row name) | A local beep only, not sent on air, unlike FM roger beep. | "DMR release beep (local)" |
| Sound > Voice prompts | On/Off | Always dimmed: not built anywhere. | Remove until it exists. |
| Sound > Digital RX level | Off (0 dB) | "Off" for unity gain. | "0 dB (unchanged)" |
| Sound > Digital RX level | Auto up / Auto level | Raise quiet voices only / level every voice. | "Auto: boost quiet", "Auto: even out" |
| Display > Status LEDs | Default | Red TX, green RX, warning flashes. | "TX/RX" or "Normal (TX red, RX green)" |
| Display > Status LEDs | Scan amber | Adds an amber blink while scanning. | "TX/RX + scan blink" |
| Display > Highlight color, Home text color | Default | The theme's own color. | "Theme's" |
| Display > Theme | Pink | Is the Dark theme. It reads "Dark" when Visual style isn't Pink. Pink is also a Visual style and a Highlight color. | Always "Dark", or "Dark (pink accents)" |
| Display > Visual style | RadioFoundry | Upstream's classic Home layout. | "Classic" |
| Display > Backlight Dim/Off | 5s/20s ... 2m/dim, Never | Dense, unexplained pairs. | Two rows: "Dim after" and "Off after" (or Never). |
| Display > Filled status bar | On/Off | | "Status bar: Filled / Plain" |
| Talk > VFO step | Auto | 12.5 kHz, 25 kHz at 25 kHz width or AM, 6.25 kHz on D-STAR. | "By width" |
| Talk > Reply window | (a number with no unset state) | An unset value shows the codeplug hang time. You can't return to "codeplug" except by setting it equal to that value (`ui_svc_radio.c:975-977`). | Add "Codeplug's" as a choice. |
| Talk > Monitor by default | On/Off | DMR digital monitor (promiscuous) on every DMR channel. | "DMR hear all by default" |
| Talk > SFR receive | Repeater / First copy | The repeat only / whichever copy arrives first. | "Repeat only", "First copy heard" |
| Talk > D-STAR TX tone | Normal | No filter. | "Flat" |
| Talk > D-STAR TX tone | Low cut / Bright | -6 dB / -12 dB below about 580 Hz. | "Bass cut -6 dB", "Bass cut -12 dB" |
| Privacy > Global type | Motorola / Anytone | Two Basic Privacy key formats (1-255, 0-65535). | "Basic (Motorola, 1-255)", "Basic (Anytone, 16-bit)" |
| Privacy | Global type / Global key | Used only by DMR channels set to "Radio's". | "Default DMR privacy type/key" |
| Location > Send position | Off / 1 / 5 / 15 min | **Does nothing.** No code reads it. | Remove, or wire it to the APRS interval. |
| Location > Position source | Auto | GPS, else the computer, else fixed (60 s freshness). | "Best available" |
| Location > Send in calls | On/Off | Position in DMR, YSF, M17 and D-STAR voice calls. | "Position in voice calls" |
| Location > Answer GPS requests | On/Off | DMR LRRP requests only. | "Answer DMR location requests" |
| Connections > Hotspot allowed | On/Off | No effect without `CONFIG_HOTSPOT` (DM-32 release). | Hide when not built. |
| Connections > Message format | ETSI / ETSI short / Motorola | IP text / defined short data / TMS. | "ETSI IP text", "ETSI short data", "Motorola TMS" |
| Connections > PC answers data, USB address | | Built on DM-32 without the USB network that stores them. | Hide without `USB_NETWORK`. |
| Advanced > Crash log | Auto | Sends the crash report at once over DMR to the chosen contact. | "Send automatically" |
| Tools > Scan low/high | Auto | The band edge. | "Band edge" |
| Tools > Roaming > Site survey | Synced / Per site | The repeaters beacon together / each on its own schedule. | "Beacons together", "Beacons per site" |
| Channel > Power, TX time-out, Own ID, Privacy | Radio's | The radio-wide value: master power, Settings TX timeout, My radio DMR ID, Settings > Privacy. | "Radio's (3 min)" style: show the value it resolves to. |
| Channel > P25 Talkaround | Auto | Talkaround where RX = TX. | "When simplex" |
| Channel > Battery saver | On/Off | Per-channel opt-out of the radio-wide Battery saver. It has the same name as the Power saving row. | "Allow battery saver" |
| Editor > Squelch | Radio Default | Writes 0. The firmware meaning is unknown. | Say "Default squelch (Settings)". |
| Editor > Signaling tone output | Default | "The radio's own sound" for that event. | "Radio's own sound" |
| Editor > Hang time | raw 0-255 | 0.5 s units. Only the help text says so. | Show seconds. |
| Editor > Power | Level 1, Level 3 ... Maximum | 10 generic levels. The DM-32 has 5 (L-, L, M, M+, H). The mapping to DM-32 levels is unknown. | Use the radio's level names. |

## 5. Suggested CPS grouping

These tabs follow the radio's own groups, so a user finds a setting in the same place on both. Changes are marked
with **→**.

| Tab | Contents |
|---|---|
| Identity | DMR ID, Radio name, boot text, startup image; per-mode IDs and call signs (P25 and NXDN unit IDs, YSF call signs, M17 source, D-STAR message); PINs and programming lock. **→** The per-mode IDs move here from the Radio tab's mode part: the radio has no menu for them, and they are identity. |
| Sound | Key tones and volume; one Talk permit list (**→** merges the toggle and the sound list); the event tones (call end, TOT warning, battery, TX denied, scan stop, emergency, message); FM roger and MDC ID; DMR release beep; digital RX level and EQ; the signaling tone records. **→** Signaling tones belong here, beside the tones they replace. |
| Display | Brightness, backlight dim and off, theme, visual style, highlight and home text colors, status bar, large text, hints, Home content (zone name, TG name first, large channel name, scan number, hide second pane), LEDs, units, language. |
| Talk & listen | TX timeout and warning, busy channel lockout, default squelch, reply window and hang times. **→** The editor's Group/Private hang times sit next to Reply window, which overrides them. Mic gain, AGC and noise reduction; D-STAR TX tone; VOX on/off, sensitivity and delay (**→** VOX on/off has no Settings row on the radio today); monitor by default, talker alias; dual watch talk back and delay; record calls. |
| Scan | Zone scan dwell, resume after call, VFO scan limits, scan resume mode, hold, priority, VFO dwell. **→** On the radio this is split between Tools > Scan, a hidden Settings group, and settings with no row at all. |
| VFO | VFO step, broadcast step. **→** Both are under Talk & listen on the radio. |
| Privacy & keys | Default DMR Basic Privacy, plus the traffic keyring. **→** The radio keeps the keyring per channel only. |
| Location & APRS | GPS, position format and source, fixed position, send in calls, answer location requests; all the APRS rows, including those with no radio row. **→** The radio splits these between Settings > Location and Tools > APRS, and Settings > Location > Send position duplicates (and doesn't drive) the APRS interval. |
| Data & network | Radio check and call alert answers, message format, ARS server, IP gateway, TFTP write, hotspot allowed, USB/PC rows (only when built). |
| Roaming & SFR | Survey, beacon interval and length, wake probe, RSSI threshold and hysteresis, periodic check, SFR receive, SFR CW ID, repeater beacon. **→** On the radio, SFR is under Talk & listen and roaming under Tools. |
| Power | Battery saver with its sleep level and idle time, auto power off, low battery warning, critical-battery off. |
| Buttons | Long press time, key repeat, Up/Down on Home, SK1, SK2, P1, P2 with press and hold, key lock rules. Each function is shown with what Default resolves to on this radio. **→** Merges the radio's Keys and Key lock groups. |
| Advanced | RX past bands, freq trim, P25 TX offset, crash report mode and contact. |

Things split oddly on the radio today:

- **Battery saver** appears both in Settings > Power saving and as a per-channel row, under the same name.
- **Talk permit** is spread over three places: a Sound toggle, a Sound list, and a per-channel row.
- **About** appears in both My radio and Advanced.
- **RX past bands** appears in both Tools and Advanced.
- **Brightness** is in Display and on Quick tile 9. That one is fine for a CPS.
- **Zone scan speed** is a Settings group reached only from Tools > Scan. The spec still describes it as a Tools row.
- **Hotspot allowed, PC answers data and USB address** show in a build without the feature.
