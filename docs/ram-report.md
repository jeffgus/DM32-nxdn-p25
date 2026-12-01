# RAM and flash by feature (DM-32UV)

What each build switch costs in main RAM and flash, measured by building the image with one switch changed at a
time. Made to decide which features can be on together.

**As of:** 2026-11-25. Fork `main` at `fc02ae9` (RadioFoundry `e89121e9` plus the fork's patch series), with
`ysf-wiresx.patch` (now `link-wiresx.patch`) and `m17-ysf-interactive.patch` on top (branch `research/ysf-wiresx`).

**How:** `tools/ram_matrix.sh` after `python3 tools/build_current.py`. Raw results: `logs/ram-matrix/results.txt`
(not in the repository). Figures are the linker's, in bytes.

## Limits

| Region | Size | Note |
|---|---|---|
| Main RAM | 211,456 | Everything below the codec's window. Laid out at link time: a build that needs more does not link |
| Flash | 901,120 (880 KB) | |

Main RAM is the limit on this radio, not flash.

## The fork's default image

`python3 tools/build_current.py --hotspot` (the fork's own default; this branch's is below): every digital mode (DMR, P25, NXDN, YSF with Wires-X, M17,
D-STAR), APRS, MDC-1200, the hotspot, Tier III. The HTTP status page and the single-frequency repeater (SFR) are
off, as the fork set them on 2026-11-23 to make room.

| | Used | Free |
|---|---|---|
| Main RAM | 208,792 (98.7 %) | 2,664 |
| Flash | 823,956 (91.4 %) | 77,164 |

Stack check: every task fits; the least free is the idle task, 124 bytes beyond the 128-byte margin.

## What each feature costs

Saved by turning one switch off, from the fork's default image.

| Feature | Switch | RAM saved | Flash saved | Note |
|---|---|---|---|---|
| APRS | `CONFIG_APRS=n` | 15,928 | 37,932 | MDC-1200 goes with it |
| Hotspot (MMDVM) | `CONFIG_HOTSPOT=n` | 11,208 | 34,512 | |
| DMR Tier III trunking | `CONFIG_DMR_TRUNK=n` | 5,568 | 36,896 | |
| TCP services | `CONFIG_NET_TCP=n` | 3,208 | 5,860 | |
| YSF | `CONFIG_YSF=n` | 1,992 | 24,548 | Wires-X goes with it. See the heap note |
| M17 | `CONFIG_M17=n` | 1,488 | 42,564 | Codec 2 is most of the flash |
| NXDN | `CONFIG_NXDN=n` | 1,248 | 20,120 | See the heap note |
| Wires-X node control | `CONFIG_YSF_WIRESX=n` | 1,088 | 5,356 | Ours. Includes the favorites |
| RSSI graph | `CONFIG_RSSI_GRAPH=n` | 392 | 1,736 | |
| P25 trunking | `CONFIG_P25_TRUNK=n` | 192 | 13,140 | |
| D-STAR | `CONFIG_DSTAR=n` | 104 | 15,976 | |
| MDC-1200 | `CONFIG_MDC1200=n` | 56 | 2,604 | |
| DMR replay | `CONFIG_DMR_REPLAY=n` | 40 | 1,708 | Its 10,500-byte buffer is in a region of its own |
| P25 | `CONFIG_P25=n` | -456 | 62,552 | D-STAR goes with it. RAM use rises: see the heap note |

Heap note: with P25, NXDN and YSF not all on, `boards/dm32/freertos_board.h` makes the RTOS heap 1,280 bytes
larger (larger task stacks for the smaller sets). The YSF, NXDN and P25 rows include that: each mode's own saving
is 1,280 bytes more than shown.

Cost of the two features the default image leaves off:

| Feature | Switch | RAM added | Flash added | Free RAM after |
|---|---|---|---|---|
| HTTP status page | `CONFIG_NET_HTTP=y` | 2,184 | 4,668 | 480 |
| Single-frequency repeater | `CONFIG_SFR=y` | 1,568 | 11,768 | 1,096 |

## What fits together

| Configuration | RAM used | Free | Flash | Result |
|---|---|---|---|---|
| Default (all modes; HTTP and SFR off) | 208,792 | 2,664 | 823,956 | fits |
| Default + HTTP | 210,976 | 480 | 828,624 | fits |
| Default + SFR | 210,360 | 1,096 | 835,724 | fits |
| Default + HTTP + SFR (everything) | 212,552 | | 840,392 | **does not link: 1,096 bytes over** |
| Everything except M17 | 211,056 | 400 | 797,824 | fits |
| Everything except D-STAR | 212,440 | | 824,408 | does not link: 984 bytes over |
| Everything except M17 and D-STAR | 210,952 | 504 | 781,912 | fits |
| M17 off, + HTTP | 209,488 | 1,968 | 786,056 | fits |
| M17 off, + SFR | 208,864 | 2,592 | 793,156 | fits |
| Wires-X off, + HTTP | 209,888 | 1,568 | 823,268 | fits |
| **Hotspot off, everything else on** | 201,400 | 10,056 | 804,432 | fits: this branch's image |
| Hotspot off, everything else on except SFR | 199,776 | 11,680 | 794,112 | fits |
| Fork preset "multimode" (no M17, no D-STAR) | 207,192 | 4,264 | 765,468 | fits |
| Fork preset "dmr-fm" | 199,272 | 12,184 | 647,696 | fits |

Everything at once is 1,096 bytes short. Leaving out M17 alone is enough to fit the rest; leaving out the hotspot
fits everything else with 10 KB to spare.

## The image this branch builds

Decided 2026-11-25: the MMDVM hotspot mode is left out (the owner has a modem board), which makes room for
everything else. `python3 tools/build_current.py` on this branch builds it; `--hotspot` gives the fork's default
image instead (hotspot on, HTTP and SFR off).

| | Used | Free |
|---|---|---|
| Main RAM | 201,400 (95.2 %) | 10,056 |
| Flash | 804,432 (89.3 %) | 96,688 |

On: DMR, P25, NXDN, YSF with Wires-X, M17, D-STAR, APRS, MDC-1200, Tier III, the HTTP status page, the standalone
single-frequency repeater. Off: the hotspot, and with it MMDVM SFR. File:
`build/current/build/dm32/rfoundry_dm32.bin`. Stack check: every task fits (least free: the idle task, 124 bytes
beyond the margin; the UI task 156).

The 10 KB free is the room new UI features have. Fields added to the radio view cost five times their size.

## Where the RAM goes

The largest users in the default image:

| User | Bytes | Can it shrink |
|---|---|---|
| Display framebuffer | 38,400 | No: already the indexed 16-color form |
| RTOS heap (task stacks, queues) | 33,280 | Sized to its budget in `freertos_board.h` |
| Vocoder state | 7,168 | |
| APRS state | 7,124 | Only by building without APRS |
| Radio state machine | 4,272 | |
| Storage buffer | 4,096 | |
| Hotspot split state | 3,692 | Only by building without the hotspot |
| Radio view, 5 copies | 1,012 each, 5,060 | Yes: every byte taken out of the view is saved five times |
| Settings record, 5 copies | 472 each, 2,360 | |
| YSF engine memory | 1,368 | |
| Wires-X answer being received | 742 | Could move into the vocoder's lent window, as M17's codec does |

To fit everything including M17, 1,096 bytes have to be found. The two candidates above (the view's rarely used
fields, and the Wires-X receive state) are about that much together. Not done.

## Not measured

- Nothing here was run on a radio. The heap's least free and each task's stack high-water are read on the radio
  through the debug link (`tasks.heap_min_free`, `tests/hil/test_task_stacks.py`).
- Switches not in the tables were not tried.
