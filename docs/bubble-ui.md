<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Bubble UI (Custom visual styles, DM-32UV)

An optional look for large color screens, from W5ADH's `custom-ui.patch` (github.com/w5adh/W5ADH-2), merged onto
this branch. Choose it under Menu > Settings > Display > Visual style: Charcoal, Tan, Olive, Navy, Dark, Purple, Blue,
Gray, Green, Light Blue, Red White Blue, Oklahoma, Matrix or Redline. They share one layout and differ only in color.
The other styles (Pink, Classic, Centered Home, Factory Classic) stay selectable.

## What it looks like

- A status bubble at the top: the radio's state (IDLE, RX, TX, NO TX), the mode, signal and battery percent.
- The body in one rounded bubble, and a key bar bubble at the bottom with what the keys do. A short message (toast)
  takes the key bar's place for a moment.
- Saira Semi Condensed Bold (SIL Open Font License 1.1) as anti-aliased bitmaps (`tools/sairaconv.py`).
- The battery as a percentage of a 2S Li-ion pack (full at 8.4 V, empty at 6.4 V).

Home (one channel and dual watch), every menu and submenu, and Quick settings have layouts of their own. Every other
screen that has a status line (trunking on DMR Tier III, P25 and NXDN, hotspot mode, a refused transmission, an
encrypted or emergency call, Tools pages, text pages and search results) is the standard screen drawn inside the body
bubble, in the style's colors and font, with its hint in the key bar. About, a received message, the splash preview,
the startup PIN and the diagnostics page fill the screen as before. A screen smaller than 200 x 300 px keeps the
standard layouts.

## Building

`python3 tools/build_current.py` includes it (`integration/current/custom-ui.patch`, then `bubble-finish.patch`).
`--capsule` also sets W5ADH's Capsule default side keys: SK1 starts Scan (held: broadcast FM and back), SK2 turns dual
watch on and off. W5ADH's Capsule startup logo is not included: it is GPL-3.0-or-later and the firmware code here is
MIT, and its generator and artwork were not published with it.

The firmware is English only: the Spanish menus, which RadioFoundry builds by default, are off
(`CONFIG_LANG_ES ?= n`), and Italian, French and Chinese were never built. That gives the room the Bubble UI needs.
Settings > Display has no Language row.

## Tests

`make -C build/current/tests/host check-custom-ui` runs every style on 240 x 320 and the inset 240 x 320 class
(Home, calls, transmit, menus, Quick, dual watch) and the screens drawn inside the bubble (a time-out, an encrypted
call, hotspot, DMR and P25 trunking, a Tools page), each checked for text that is cut, hidden or overlapping. With
`CUSTOM_UI_SHOTS=<dir>` it also saves a PNG of each. CI runs it with `uiSim --layout`, `uiFlowTestMdc` and
`uiFlowTestNoColor`.
