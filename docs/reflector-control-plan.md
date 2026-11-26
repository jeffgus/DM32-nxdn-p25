# Reflector control, one experience across modes: plan

One way to connect, disconnect and check a reflector or room, whatever the mode: YSF (Wires-X), M17, D-STAR and
DMR hotspots whose reflectors are driven by talkgroup commands. Reflectors have names the owner chooses. Commands
are sent by the radio itself, without PTT.

**Status:** superseded, 2026-11-25, by [network-link-spec.md](network-link-spec.md), which is the document to build
from. Kept for the D-STAR field tables (section 5), the DMR status query research and the command sources. Where
this page and the specification disagree, the specification wins. Item 44 in [mode-gaps.md](mode-gaps.md).

**Superseded in part, 2026-11-25:** the owner chose to build the network model of
[repeater-network-plan.md](repeater-network-plan.md) first. The flat list of 32 reflectors (section 4) and the
per-channel DMR "Link system" (section 5) give way to networks and their directories. The Link screen, its rules
(section 2) and the command formats (section 5) stand.

**Correction, 2026-11-25:** this plan took "System X" to mean XLX. It is the SystemX DMR network (FreeSTAR), which
has its own talkgroup list on the owner's hotspot with the control entries 9 "Dial-A-TG", 4000 "Disconnect", 5000
"Status" (private call) and 9990 "PARROT". The XLX profile below stays as one profile among others; a SystemX
profile is to be added from those numbers once the owner confirms how a talkgroup is dialed. See
[repeater-network-plan.md](repeater-network-plan.md) 11.3a.

## 1. What exists today

| Mode | Connect, disconnect, status | Names | Sent without PTT | Where in the UI |
|---|---|---|---|---|
| YSF Wires-X | Yes; also room lists and search from the node | The node's room names, shown while listed. Favorites keep the 5-digit ID only | Yes | Quick tile 3 (9 in the VFO), Tools |
| M17 | Link (typed name), Unlink, Info, Echo | None | Yes | Quick tile 8 |
| D-STAR | Only by editing the channel's URCALL, saving, keying, and editing it back | None | No | Channel editor |
| DMR | Only by dialing the command number by hand and pressing PTT, then changing the talk target back | Contacts, if the owner made one per command | No | Dial screen, contacts |

Two screens already exist (`core/ui/ui_wiresx.c`, `core/ui/ui_m17.c`). They were written separately and differ in
layout, row order and tile.

## 2. The common experience

One screen, called **Link** here, the same in every mode.

| Row | Does | YSF | M17 | D-STAR | DMR |
|---|---|---|---|---|---|
| 1 Status | Asks the node what it is connected to | yes | yes | yes | yes |
| 2 Reflectors | The owner's named list for this mode; OK connects | yes | yes | yes | yes |
| 3 Connect by number | Type an ID or name once, without saving it | yes | yes | yes | yes |
| 4 Disconnect | | yes | yes | yes | yes |
| 5 Echo test | The node plays the next transmission back | no | yes | yes | where the profile has one |
| 6 Browse rooms | The node's own list, by pages | yes | no | no | no |
| 7 Search rooms | | yes | no | no | no |

A row a mode cannot do is left out, and the others keep their numbers, as the Tools menu does.

Rules that hold in every mode:

1. **The radio sends the command.** OK on a row keys the radio for under a second. No PTT, and nothing to restore
   afterwards.
2. **PTT always talks.** After a command, the destination is back to the normal one for talking (`ALL`, `CQCQCQ`,
   the system's talk group). A command can never be left behind to repeat on the next PTT.
3. **A command is refused, with the reason, when the channel is busy, on a receive-only channel, or during a
   call.** PTT pressed while one goes out starts a normal transmission when it ends. (Both are how Wires-X and M17
   behave now.)
4. **Home shows the reflector by its name**, under the channel name. "Confirmed" when the node said so; otherwise
   marked as the last one asked for (section 6).
5. **Hold OK on a reflector** to rename or remove it; on a room in a Wires-X list, to add it to Reflectors with the
   node's name filled in.
6. **Same key everywhere:** one Quick tile, and a Tools row.

## 3. Where it sits in the Quick menu

The tile differs by mode today. To be the same everywhere it has to be a tile every mode can give up.

| Option | Tile | Cost |
|---|---|---|
| A (recommended) | 9, in place of Bright, on channels that have a node | Brightness stays in Settings. NXDN's trunking tile and the YSF VFO's Wires-X tile already do this |
| B | 3 | Free on YSF, M17 and D-STAR; DMR's tile 3 is the color code, which would have to move |

With A, Wires-X moves from tile 3 to 9 on channels (it is already 9 in the VFO), and M17's commands move from the
destination screen on tile 8 to tile 9. Tile 8 stays "who PTT calls" in every mode.

## 4. The reflector list

| Item | Plan |
|---|---|
| Entry | Mode or system, a name of up to 16 characters, the address |
| Address | YSF: room ID (5 digits). M17: reflector and module (`M17-USA A`). D-STAR: reflector and module (`REF001 C`). DMR: a number, read through the channel's profile |
| Shown | The entries of the mode in use only |
| Size | 32 entries in all to start |
| Stored | The codeplug's key-value area (`codeplug_kv`), as a record list. Not the settings record: it is full |
| Wires-X favorites | The 7 IDs kept in the settings today move into this list and gain names. Rooms the node lists bring their names with them |
| Entered | On the radio. A file import over the cable is a later step (phase 5): the web editor is the fork author's, in another repository |

Cost estimate: about 26 bytes an entry, under 1 KB of flash for 32. No main RAM beyond the screen's.

## 5. How each mode sends a command

| | Connect | Disconnect | Status | Talk afterwards | The node answers with |
|---|---|---|---|---|---|
| YSF | Data request naming the room | Data request | Data request | PTT as usual | Data the radio reads: confirmed state, room name, members |
| M17 | A short transmission with the reflector as destination | Destination `UNLINK` | Destination `INFO` | Destination back to the channel's | Voice only |
| D-STAR | URCALL `REF001CL`: name, module, `L` | URCALL 7 spaces and `U` | URCALL 7 spaces and `I` | URCALL `CQCQCQ` | Voice, and a 20-character text (read since 2026-11-26: network-link-spec.md 11.5) |
| DMR | A short call to the number the profile gives | The profile's number | The profile's number | The profile's talk group | Voice only |

D-STAR needs RPT1 and RPT2 set on the channel (the node, and the node with `G`); the Link tile is offered only on
such a channel.

### D-STAR fields in detail

Every field is exactly 8 characters; a command letter is always in position 8.

| Purpose | Field | Value | Note |
|---|---|---|---|
| Talk | URCALL | `CQCQCQ` | Also through a linked reflector |
| Link | URCALL | `REF001CL` | Reflector name (6), module letter (position 7), `L` |
| Unlink | URCALL | 7 spaces and `U` | No reflector name |
| Status | URCALL | 7 spaces and `I` | The node says what it is linked to |
| Echo test | URCALL | 7 spaces and `E` | The node plays the transmission back |
| The node | RPT1 | Call sign, band module in position 8 (`N0CALL B`) | |
| Its gateway | RPT2 | Call sign, `G` in position 8 (`N0CALL G`) | Sends the traffic to the internet side |

REF, XRF, DCS and XLX reflectors take the same link format.

What the fork's D-STAR has today (read from `src/dstar` and the channel editor, not run on a radio):

| Function | State |
|---|---|
| URCALL, RPT1, RPT2 | Three rows in the channel editor and the web editor, stored with the channel |
| Entry help | A lone `E`, `I` or `U` in URCALL goes to position 8; `N0CALL B` puts the module in position 8 |
| Blank URCALL | `CQCQCQ` is sent |
| Both repeater fields blank | A direct (simplex) call; only one filled is refused |
| The VFO | Direct calls only: it has no routing fields |
| Own call sign | The radio name in Settings > My radio |
| Receiving | Home shows the caller's call sign, nothing else of the header |
| Home's destination line | `CQCQCQ` always, whatever the channel's URCALL is |
| The node's 20-character text | Decoded since 2026-11-26 (`src/dstar/dv_slow.c`) and shown on Link |
| Quick menu | No D-STAR tiles; it shows FM's set |

### DMR profiles

A DMR channel gets a "Link system" setting. Each profile is a small table of numbers. The values below are from
community guides and forum posts, they differ between hotspot software, and none is verified here: **each must be
checked against the owner's hotspot before it is built in.**

| Profile | Talk on | Connect | Disconnect | Status | Call type |
|---|---|---|---|---|---|
| None (default) | | | | | The Link tile is not shown |
| XLX through DMRGateway (Pi-Star, WPSD) | TG 6 | Module A-Z: 64001-64026 | 64000 | 65000 | Private call |
| XLX on an openSPOT | TG 6 (to confirm) | Module A-Z: 4001-4026 | 4000 | (to confirm) | Private call |
| DMR+ reflectors | TG 9 | The reflector's number, 4001-4999 | 4000 | 5000 | Private call; sources disagree for 4000 |
| Custom | typed | base number typed | typed | typed | chosen |

### The status query on DMR

Researched 2026-11-25. The answer is voice only.

| Fact | Detail | Basis |
|---|---|---|
| The query | A private call to 65000 on a Pi-Star or WPSD hotspot | Community guides |
| The answer | A spoken announcement on the XLX talk group (TG 6), made from voice clips stored on the hotspot. The RX group must include TG 6 to hear it | Guides; the clips: WPSD's manual |
| Who answers | The hotspot's gateway software, from what it asked for. Not the reflector | From memory of DMRGateway, not confirmed by the search |
| What XLX reports | Nothing: the server does not acknowledge or send the linked module to the client | A SharkRF forum thread |
| Data the radio could read | None. An ordinary voice call: no status talk group, text field or caller ID carries the reflector or module | |
| On an openSPOT | Modules 4001 up, unlink 4000; its status number was not found | SharkRF's manual |

Consequences:

- The Status row on DMR can only trigger the announcement for the owner to hear.
- Home shows "last asked" on DMR, never "confirmed".
- Option, not a promise: when the hotspot starts speaking on the talk group right after a command, the radio knows
  the command arrived, though not which module resulted. It could show "node answered" then. Cheap once the command
  call exists.

Open point for XLX: with DMRGateway the commands above change the **module** of the XLX reflector the hotspot is
configured for. Changing to another XLX reflector from the radio is described by one guide ("68" and the reflector
number) and not by others. Until checked, a DMR entry in the list means a module, or a DMR+ reflector number.

## 6. What Home can honestly show

| Mode | After a command | Later |
|---|---|---|
| YSF | Confirmed: the node's answer is read | Stale if someone else changes the node; Status refreshes it |
| D-STAR | "Last asked" until the node's text reply is decoded (done 2026-11-26: shown on Link, not yet on Home), then confirmed | The same |
| M17, DMR | "Last asked": the answer is voice only | The same |

The radio never claims a link it has not seen confirmed.

## 7. What has to be built

| Piece | New or reuse | Note |
|---|---|---|
| The Link screen | Rework | One module with a per-mode table of what the mode can do, replacing the top of `ui_wiresx.c` and `ui_m17.c`. The Wires-X room list stays as its own sub-screen |
| The reflector list and its editor | New | Section 4 |
| Sending without PTT, YSF and M17 | Reuse | `air_burst_key` in the radio core |
| Sending without PTT, D-STAR | New, small | The same burst with D-STAR's header; D-STAR already runs on the same air interface |
| Sending without PTT, DMR | New | A short voice call of silence to a temporary target, then the talk target restored. DMR does not use the air-mode burst. The talk-target change and the dial path exist (`ui_svc_talk_to`, the DMR dial screen) |
| "Link system" on a DMR channel | New | A row in the channel editor; stored with the channel's extra data |
| A repeater set-up helper for D-STAR | New, small, optional | Type the node's call sign and pick the module once; RPT1 and RPT2 (`G`) are filled in |
| Routing fields in the D-STAR VFO | New, optional | So the VFO can use a node; lower priority |
| Linked name on Home | New, small | Also fixes D-STAR's Home line, which shows `CQCQCQ` whatever the channel's URCALL is |
| D-STAR text replies | New | Decoding the slow-data text; gives confirmed state and callers' messages |

## 8. Phases

| Phase | Content | Depends on | Proves |
|---|---|---|---|
| 0 | Decisions of section 10 | the owner | |
| 1 | The reflector list; the common Link screen for Wires-X and M17; favorites moved into the list | | The design, with no new protocol work |
| 2 | D-STAR: commands, names, the Home line | 1 | The feature asked for first |
| 3 | DMR: profiles, the automatic command call, the talk group restored | 1 | "System X" on a hotspot |
| 4 | D-STAR text replies; confirmed state on Home | 2 | |
| 5 | Importing a list from a file over the cable | 1 | |

Each phase is a patch of its own on top of the fork's series, so one can be dropped or reworked alone.

## 9. Cost and testing

| Resource | Estimate | Room now |
|---|---|---|
| Flash | 6 to 9 KB for phases 1 to 3, less what the two merged screens give back | 96 KB free |
| Main RAM | under 0.5 KB; nothing goes into the radio view | 10 KB free |
| Codeplug key-value area | under 1 KB | to be checked against its sector |

Estimates before any code.

- Host and simulator: every phase. The simulator already plays a Wires-X node and an M17 gateway; D-STAR and DMR
  need the same kind of stand-in.
- On the air: none of the existing pieces has been tried against a real node. The owner's modem board with Pi-Star
  or WPSD can serve all four modes as the far end, which makes it the natural bench for this plan.
- D-STAR itself is the fork's experimental mode (its voice encoder and transmit signal are unverified on the air).
  The Link screen for it can be finished and tested on the host before that is settled.

## 10. Decisions needed

| # | Question | Recommendation |
|---|---|---|
| 1 | Is "System X" XLX, and which software runs the hotspot (Pi-Star, WPSD, openSPOT)? | The command numbers depend on it; needed before phase 3 |
| 2 | Tile 9 for Link in every mode, giving up Bright there? | Yes (option A) |
| 3 | Move Wires-X from tile 3 to 9 and M17's commands from 8 to 9, for the sake of one key? | Yes |
| 4 | One list of 32 for all modes, or a quota per mode? | One list |
| 5 | DMR: is the profile a property of the channel, or of the hotspot (all channels on its frequency)? | The channel: it is what the codeplug has |
| 6 | Should BrandMeister's "disconnect dynamic talkgroups" (4000) be a profile too, with only a Disconnect row? | Later; cheap once profiles exist |
| 7 | Name of the screen: "Link", "Reflector", "Node"? | "Link" |

## Sources for the command formats

- D-STAR: [WPSD manual](https://manual.wpsd.radio/zero_hero/d-star/), [MDARC linking guide](https://sites.google.com/mdarc.org/mdarc-new/repeater-systems/digital-voice/d-star/d-star-linking), [Icom IC-9700 manual](https://www.manualslib.com/manual/1558667/Icom-Ic-9700.html?page=115)
- XLX on DMR: [N0DJR guide](https://qsl.net/n0djr/Files/Using%20XLX%20Reflector%20DMR%20network.pdf), [Pi-Star forum](https://forum.pistar.uk/viewtopic.php?p=13931), [WPSD DMR operation](https://manual.wpsd.radio/modes/dmr_operations/), [openSPOT4 DMR notes](https://manuals.sharkrf.com/openspot4/en/dmr-usage-notes.html)
- The XLX status query: [SharkRF forum, DMR XLX voice announcements](https://forum.sharkrf.com/d/3018-dmr-xlx-voice-announcements), [WPSD DMRGateway configuration](https://manual.wpsd.radio/advanced/dmrgateway), [Pi-Star forum, XLX status and naming](https://forum.pistar.uk/viewtopic.php?p=15721)
- DMR+: [openSPOT4 DMRplus connector](https://manuals.sharkrf.com/openspot4/en/dmrplus-dongle-connector.html), [Pi-Star forum](https://forum.pistar.uk/viewtopic.php?p=12841)
- M17 and Wires-X: `build/current/docs/spec/m17.md` section 8 and `docs/spec/ysf.md` section 9

## Log

| Date | Change |
|---|---|
| 2026-11-25 | Superseded by network-link-spec.md. Decisions 2, 3 and 7 answered yes by the owner: tile 9, one key for every mode, the name "Link" |
| 2026-11-25 | First version |
| 2026-11-25 | Added D-STAR's fields and today's state in detail, and the DMR status query (voice only) |
