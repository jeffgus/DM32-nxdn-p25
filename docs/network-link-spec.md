# Networks, directories and the Link screen: specification

A repeater or hotspot is stored once, with the network it is on. Talkgroups and reflectors come from that
network's directory, by name. One screen, **Link**, connects, disconnects and checks a node in every mode.

**Status:** phase 1 (DMR) is built and tested on the computer, 2026-11-26 (section 0). Nothing has been on a radio. Items 44 and 45 in
[mode-gaps.md](mode-gaps.md).

**This document is the one to build from.** It merges two plans, and where they disagree this one wins:

| Document | What it is now |
|---|---|
| [repeater-network-plan.md](repeater-network-plan.md) | The record of how the decisions were reached, and the research on lists. Not a specification |
| [reflector-control-plan.md](reflector-control-plan.md) | Superseded. Its flat list of 32 reflectors and its per-channel DMR profiles are gone. Its D-STAR field tables and command sources are still the reference for phase 3 |
| [networks-overview.md](networks-overview.md) | How each network works, for a reader. Current |

The assumptions the first version made about the firmware tree were checked in the code on 2026-11-25. Section 12
has the results; three of them changed the design (the records' keys, the text bytes, what "hears the slot"
means).

## 0. What is built (2026-11-26)

Phase 1, DMR, is written and tested on the computer: `integration/current/dmr-networks.patch`, the third patch of
this branch. Nothing has been on a radio. The specification the code follows is in the tree:
`build/current/docs/spec/dmr-networks.md`. Where it differs from the sections below, the tree's is right:

| Section below | As built | Why |
|---|---|---|
| 8, a third settings page | The saved state is one keyed record of the codeplug (key 0xD0F0), written in the background | The settings store's own test assumes two pages in 22 places; a third page meant reworking an upstream test of the store. This also saves 260 bytes of RAM. The cost: the state travels with a codeplug file, and each change rewrites one flash sector |
| 7.3, the index entry | 8 bytes: it also holds the page's record count | The list needs to reach entry n without reading every page before it |
| 3.1, two lines on Home for a dialed network | One line: what was asked for, in the warning color, with "(asked)" or "?" | The gateway talkgroup is a detail the user never chooses |
| 3.3, "Dial a number" as text entry | Digits typed in the directory are the number; OK uses it | The text editor is multi-tap, which is slow for digits |
| 3.5, a Settings row | "Keep talkgroup" is a row on the Link screen of a direct network | It is where the choice is made, and a Settings row touches five tables |
| 3.2, tile 5 | Unchanged from a classic channel | As section 12 found |

| Measure | Value |
|---|---|
| Flash | 8,496 bytes with the switch on (805,052 to 813,548 before the translations) |
| Main RAM | 560 bytes; 9,432 free in this branch's image |
| Host tests | `netCfgTest`, `netWriteTest.py`, `test_dmr_networks` in `radioCoreTest`, 38 "Net:" flows in `uiFlowTest` on every key map |
| Not done | The web editor; scan (section 13); anything on the air. Fusion, P25, NXDN and D-STAR followed: sections 11.3 to 11.5 |

## 1. Decisions

All by the owner, 2026-11-25, unless marked.

| # | Decision |
|---|---|
| 1 | A repeater entry holds its radio parameters, its network, a default talkgroup and an optional prefix |
| 2 | A network is a **definition** (a small record) and a **directory** (a list). No network is special in the firmware; a new one needs no firmware change |
| 3 | A directory holds talkgroups or reflectors, never both |
| 4 | The talkgroup in use is state, not codeplug data. Picking one writes nothing to the codeplug |
| 5 | On a network repeater the radio hears everything on the slot |
| 6 | Changing to a repeater of the same network keeps the talkgroup or takes the new repeater's default, by a setting. Changing network always takes the default |
| 7 | The slot is changed by an assignable key and Quick tile 2. A definition can lock the slot |
| 8 | A prefix belongs to the pair repeater and network. It applies to every number sent: talkgroups, the gateway talkgroup and commands |
| 9 | A network with two ways in (FreeDMR) is two definitions and two repeater entries: slot 1 direct, slot 2 dialed with the slot locked |
| 10 | QuadNet is not a network. AmComm is a definition like any other, with no commands until they are known |
| 11 | Directories are stored the way the RadioID database is: a file in the data flash, read in place, loaded by a script |
| 12 | Saved state goes in a third settings page |
| 13 | The Link screen is Quick tile 9 in every mode, in place of Bright |
| 14 | DMR first. The other modes follow on the same structure |
| 15 | Additive: old codeplugs load unchanged, classic channels keep working, zones are unchanged |
| 16 | Favorites: a short list per network, shown first |
| 17 | "Call back" stays temporary, as today. No warning before keying a new talkgroup |
| 18 | Phase 1 has one network per repeater entry; a hotspot on several networks is several entries (mine: the format leaves room for a list, and the owner had not chosen) |

## 2. The model

| Thing | Where it is stored | Holds |
|---|---|---|
| Network definition | Codeplug, a keyed record of this feature's own (section 5) | Name, which directory, direct or dialed, the gateway talkgroup, command numbers, slot lock, favorites |
| Directory | Data flash, the directory file (section 7) | Number and name of every talkgroup or reflector of one network |
| Repeater entry | Codeplug: an ordinary DMR channel and a binding record beside it (section 6) | Frequencies, color code, slot, power; the network; the prefix; the default talkgroup |
| State | Settings, page 3 (section 8) | Per network: the talkgroup in use, or the last link asked for |
| Classic channel | Codeplug, as today | A channel with no binding. Nothing changes for it |

Two ways a definition can select a destination:

| | Direct | Dialed |
|---|---|---|
| Picking an entry | Makes it the talkgroup PTT uses | The radio calls the entry's number, then PTT uses the gateway talkgroup |
| Networks | BrandMeister, TGIF, FreeDMR on slot 1, AmComm | SystemX, FreeDMR Dial-a-TG, DMR+, XLX through a hotspot |
| What Home can say | The talkgroup, as fact: it is the radio's own choice | "Asked for": the node answers by voice only |

## 3. What the user sees (DMR, phase 1)

### 3.1 Home on a network repeater

| Line | Direct network | Dialed network |
|---|---|---|
| Channel name | The repeater's name | The same |
| Talk line | Slot and talkgroup by name: `TS2 3100 USA Bridge` | Slot and gateway: `TS2 TG 9` |
| Link line | | `2350 UK Central` with a mark for "asked for", or `Not linked` after a disconnect |
| During a call | The talkgroup heard, by name from the directory, and the caller from the RadioID database | The same |

A number with no directory entry is shown as the number. A call heard on a prefixed hotspot has the prefix taken
off before the lookup; a number that does not carry this entry's prefix is shown as it came.

### 3.2 Keys

| Key | Classic DMR channel | Direct network repeater | Dialed network repeater |
|---|---|---|---|
| Quick 2, Timeslot | Changes slot | Changes slot, unless locked | Changes slot, unless locked |
| Quick 5, Hear all | Every talkgroup, any color code, both slots | The same wider monitor. Off, the repeater still hears every talkgroup on its own slot and color code | The same |
| Quick 8, Talk to | The talk target picker | The directory picker (3.3) | The talk target picker, as on a classic channel |
| Quick 9 | Bright | Link (3.4) | Link (3.4) |
| Hold # | As Quick 8 | As Quick 8 | As Quick 8 |
| Assignable: "Timeslot: other slot" (new) | Changes slot | The same, unless locked | Refused with "Slot fixed" when locked |
| Assignable: "Link" (new) | Nothing | Opens Link | Opens Link |
| Assignable: "Call back" | As today | As today: a temporary target | As today |

Brightness stays in Settings.

### 3.3 The directory picker

One screen, used by Talk to on a direct network and by the Directory row of Link.

| Row | Content |
|---|---|
| Favorites | The definition's favorites, by name, in their stored order |
| Default | The repeater's default talkgroup |
| All entries | The directory in number order, read from flash as the list scrolls |

| Action | Effect |
|---|---|
| OK on an entry | Direct: it becomes the talkgroup in use. Dialed: the radio sends the connect command (section 9) |
| Digits | Jump to the entry with that number; OK on a number that is not listed uses it anyway |
| A letter key or the search row | Search by name (a scan of the directory; section 7.5) |
| Hold OK on an entry | Add to or remove from favorites |
| PTT on a focused entry | Direct: transmits to it once, as the talk target picker does today |

A repeater whose network has no directory in the file still works: favorites, the default and dialing by number.

### 3.4 The Link screen

The rows a definition has no number for are left out; the others close up.

| Row | Shown when | OK does |
|---|---|---|
| Status | The definition has a status number | Sends the status call. The node answers by voice |
| Directory | Always | Opens the picker (3.3) |
| Dial a number | Always | A number typed once, used as the picker would use it |
| Disconnect | The definition has a disconnect number | Sends it; the link line becomes `Not linked` |
| Echo test | The definition has an echo number | Direct: PTT calls the echo number until Back. Dialed: connects to it as to any entry |

Rules, in every mode:

1. **The radio sends the command.** OK keys the radio for the definition's key time. No PTT.
2. **PTT always talks.** After a command the talk target is the normal one again. A command is never left behind
   for the next PTT.
3. **A command is refused, with the reason,** when the channel is busy, on a receive-only channel, or during a
   call. PTT pressed while a command goes out starts a normal transmission when it ends.
4. **The radio never claims a link it has not seen confirmed.** On DMR every answer is voice, so the mark is always
   "asked for".

### 3.5 When the repeater changes

| From | To | Talkgroup after the change |
|---|---|---|
| A repeater on network N | Another on N, setting "Keep talkgroup" | Unchanged |
| A repeater on network N | Another on N, setting "Repeater's default" | The new repeater's default |
| A repeater on network N | A repeater on another network | The new repeater's default, always |
| Anything | A classic channel | The channel's own, as today |

Two definitions are the same network only when they are the same record. FreeDMR direct and FreeDMR Dial-a-TG are
two networks for this rule, which is the intent: a dialed entry never inherits a direct talkgroup.

The setting is Settings > DMR > "On changing repeater", default "Repeater's default".

For a dialed network the link is the node's state, not the radio's. Changing to another repeater of the same
network shows what was last asked for **on that network**, which may be wrong for the new node. The link line then
carries a second mark, "other node", until a command is sent there.

## 4. Numbers and the prefix

Every number the radio sends on a network repeater goes through one function.

| Input | Output |
|---|---|
| No prefix on the entry | The number, unchanged |
| Prefix digit `p`, width `w` (default 6) | `p x 10^w + number` |

Examples with prefix 4, width 6: talkgroup 91 gives 4000091; the gateway talkgroup 9 gives 4000009; disconnect
4000 gives 4004000. These match the SystemX list on the owner's hotspot.

| Rule | |
|---|---|
| A number of more than `w` digits | Refused with "Number too long for this hotspot" |
| Received numbers | The inverse: a group ID in `p x 10^w` to `p x 10^w + 10^w - 1` is shown as the remainder |
| Private calls to people | Not prefixed. Whether a hotspot prefixes those is not known (to ask the owner) |
| The result | Must be a valid DMR ID (at most 16,776,415), or the entry is refused when loaded |

## 5. The network definition

### 5.1 Why not a registered kind

The first version made the repeater a new channel kind (10) with a system record of a new type. The code says
otherwise:

| Fact found | Consequence |
|---|---|
| A channel whose kind the firmware does not run is **parked**: no receive audio, PTT refused (`channel-modes.md` 6) | In the fork's own build, or any build without this patch, every network repeater would be dead, not a classic channel |
| A kind needs a mode module that takes the channel over | Much more work than a DMR channel with extra data |
| Kind and type ids are appended and never reused, and upstream's registry today differs from this tree's: upstream has kind 5 "DMR AES" and system types 4 and 5, where this tree has kinds 5 to 9 for AM, YSF, M17, the NXDN scrambler and D-STAR | Ids taken here can clash with upstream at the next rebase |
| The keyed area sets 0x8000-0xFFFE aside "for development and never in a release", and every writer keeps keys it does not know, byte for byte | A place for this feature's records that no release will assign |

So the repeater stays a **plain DMR channel**, and the feature's records use keys of its own in the development
range. A firmware or tool that does not know them sees ordinary DMR channels with their default talkgroup, fully
usable, and keeps the records.

| Keys | Record |
|---|---|
| 0xD100-0xD11F | Network definition n, 0 to 31 |
| 0xD400-0xD7FF | Repeater binding of channel n + 1 (the same numbering as the tag family at 0x0400) |

If the fork's author takes the feature, proper keys can be assigned then and the loader can move the records.

### 5.2 The record

Numbers are little endian; a 3-byte number of 0 means "none".

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | Layout version: 1 |
| 1 | 1 | Flags: bit 0 transmit allowed (clear: every repeater of the network is listen only); bits 1-7 reserved, written 0 |
| 2 | 16 | Name as shown, in the radio's text bytes (7.4), 0xFF or NUL padded: "BrandMeister" |
| 18 | 4 | This radio's DMR ID on the network; 0 = the radio's own |
| 22 | 8 | Directory tag: the name the directory file lists this network's list under, ASCII, space padded (`BM`, `TGIF`, `SYSTEMX`). All spaces: no directory |
| 30 | 1 | Directory kind: 0 talkgroups, 1 reflectors, 2 reflectors with modules. Phase 1 builds 0 and 1 |
| 31 | 1 | Flags A: bit 0 dialed (clear: direct); bit 1 slot locked; bits 2-7 reserved |
| 32 | 1 | Flags B, call type of each command, set = private call, clear = group call: bit 0 connect, bit 1 disconnect, bit 2 status, bit 3 echo; bits 4-7 reserved |
| 33 | 3 | Gateway talkgroup (dialed only) |
| 36 | 3 | Disconnect number |
| 39 | 3 | Status number |
| 42 | 3 | Echo number |
| 45 | 3 | Module base (kind 2): module A is base + 1 |
| 48 | 1 | Key time of a command, in tenths of a second; 0 = the default, 1.5 s |
| 49 | 1 | Favorites, count F, at most 8 |
| 50 | 3 x F | Favorites: numbers in the directory's own numbering, in display order |

A record with all favorites is 74 bytes. A reader that finds a shorter record takes the missing fields as 0. A
reader that finds a layout version it does not know treats the network as a direct one with a directory and no
commands, so a repeater on it stays usable.

Adding or removing a favorite on the radio rewrites this record, as any codeplug edit on the radio does.

Definitions as planned, to be written by the loader's definitions file (section 10), not built into the firmware:

| Name | Tag | Kind | Selecting | Gateway | Disconnect | Status | Echo | Slot locked | Basis |
|---|---|---|---|---|---|---|---|---|---|
| BrandMeister | `BM` | TG | direct | | 4000 | | 9990 | no | lists; echo from memory |
| TGIF | `TGIF` | TG | direct | | | | | no | the owner |
| SystemX | `SYSTEMX` | TG | dialed | 9 | 4000 | 5000 private | 9990 | no | the hotspot's list; dialing to confirm |
| FreeDMR | `FREEDMR` | TG | direct | | | | | no | freedmr.uk |
| FreeDMR Dial-a-TG | `FREEDMR` | TG | dialed, private | 9 | 4000 private | 5000 private | 9990 | yes | freedmr.uk |
| ADN | `ADN` | TG | direct | | | | 9990 | no | list only |
| AmComm | `AMCOMM` | TG | direct | | | | 9990 | no | list only |
| DMR+ | `DMRPLUS` | reflectors | dialed | 9 | 4000 | 5000 | | no | lists; call types to confirm |

A wrong number here is corrected by editing the definitions file and loading again.

## 6. The repeater entry

An ordinary DMR channel record, unchanged, and a **binding** at key 0xD400 + (channel number - 1):

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | Layout version: 1 |
| 1 | 1 | Network definition n |
| 2 | 2 | Check of the channel's name (`channel-modes.md` 2.2) |
| 4 | 1 | Prefix digit, 0 to 9; 0xFF = no prefix |
| 5 | 1 | Prefix width `w`; 0 = 6 |
| 6 | 3 | Default talkgroup, in the network's own numbering; 0 = the channel's contact |
| 9 | | Reserved for further networks of the same entry (network, prefix, width, default; 6 bytes each). Not written or read in phase 1 |

A binding is **live** when the channel exists, is DMR, its name's check equals the stored one, and the network
definition exists. Any other binding is stale: kept as found and never applied, so the channel is then a classic
one, never a mix.

| Event | Binding |
|---|---|
| The channel is renamed on the radio | Follows: the new name's check |
| The channel is deleted on the radio | Removed |
| The channel is copied on the radio | The copy gets the binding too |
| Another tool renames, replaces or moves the channel | Goes stale. `net_write.py put` binds it again by name |

With its key and length a binding is 13 bytes. The keyed area is one 4 KB sector shared with every tag and
record, and the format's continuation into further sectors is specified but not built. Phase 1 therefore supports
some tens of network repeaters. The loader reports how full the area is after every write, and refuses a write
that does not fit. How full the owner's codeplug makes it could not be measured here: no codeplug of the radio is
on this computer. `net_write.py show` reports it.

A network repeater ignores the channel's RX group list for group calls: it hears every talkgroup on its own slot
and color code (decision 5). The call stack already has this as a filter of its own (`hear_all`, apart from the
monitor's "any color code" and "both slots"), so nothing new is needed below the radio core. It also plays private
calls between other stations on the slot, which is how that filter is defined.

## 7. The directory file

### 7.1 Where

The top 512 KB of the data flash's open-firmware image: physical 0xE80000 to 0xEFFFFF on the DM-32UV. The RadioID
database's space ends there instead of at 0xF00000 when the feature is built, leaving it about 7.2 MB (one country
is about 1.45 MB).

Not the reserved 1 MB "native codeplug" area: the storage layer already inspects that area for upstream's planned
format.

The editor takes the database's end from a constant per radio (`radios.json`, `codeplug.end`), not from the radio.
The patch lowers it for the DM-32UV together with the firmware's own limit. An editor without the patch (the
fork's published one) would still write up to 0xF00000, which reaches the directory only with a database over 7.2
MB; the firmware then finds no directory file (its header page is gone) and says so, and the loader puts it back.

The area is 128 pages of 4,096 bytes. Offsets below are from the start of the area.

### 7.2 Header (page 0)

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | ASCII `NDir` |
| 4 | 1 | Version: 1, or 2 when a record uses `SAME` (7.4). The radio rejects any other |
| 5 | 1 | Directories in the file, D, at most 32 |
| 6 | 2 | Pages used, including this one |
| 8 | 4 | CRC-32 of the table that follows |
| 12 | 4 | Build time of the file, seconds since 1970, for display |
| 16 | 24 x D | The table, one row per directory |

A table row:

| Offset | Size | Field |
|---|---|---|
| 0 | 8 | Directory tag, as in the definition |
| 8 | 1 | Kind: 0 talkgroups, 1 reflectors, 2 reflectors with modules |
| 9 | 1 | Strings per record, S: 1 for a name, 2 for a name and a second line |
| 10 | 2 | Records |
| 12 | 2 | First index page |
| 14 | 2 | Index entries: the record pages of this directory |
| 16 | 2 | First record page |
| 18 | 6 | Reserved, written 0 |

The rest of page 0 is 0xFF.

### 7.3 Index

One entry per record page of the directory, sorted ascending:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | The first number in the page |
| 4 | 2 | The page |

### 7.4 Record pages

| Offset | Size | Field |
|---|---|---|
| 0 | 2 | Records in the page |
| 2 | | Records, back to back. The rest is 0xFF |

A record never crosses a page. Records are sorted by number. A record is:

1. The number as LEB128: the whole number for the first record of a page, the difference from the one before for
   the rest.
2. S strings, each a length byte and then that many bytes of the radio's text: one byte a character, ASCII and
   Latin-1 0xA0 to 0xFF (`ui.md`). A name is at most 24 characters and a second line at most 40; the loader cuts
   longer text.
3. Version 2: a second line's length byte may be `SAME` (0xFF), alone, for a line the same as the record before's in
   the same page. A page's first record always writes its line out, so every page is still read on its own. The
   loader writes version 2 only when it used `SAME`; a file without repeated lines stays version 1. Why and how
   much: 7.7.

Kind 2 (modules) adds fields after the strings in a later version; phase 1 does not write it.

Text is the radio's own bytes, not UTF-8 and not the database's 6-bit packing. The loader converts: a character
Latin-1 has is kept (the radio draws it with its accent in a build with a language, and as the plain letter
otherwise); any other is folded to ASCII where it has a plain form, and replaced by a space where it has none. Its
report lists what was changed.

### 7.5 Reading

| Operation | Method | Cost |
|---|---|---|
| Find the directory for a tag | The header's table, cached until the file's build time changes | One read at start-up |
| Name of a number | Binary search of the index, then the page record by record through a 64-byte window | About half a page read |
| Scroll in number order | Pages in index order | One page per screenful or so |
| Search by name | Every record page of the directory, in order, matching without regard to case | TGIF, the largest, is about 21 pages (84 KB). The data flash's read rate is not documented and can only be measured on the radio, so the search always runs a page per step with a progress mark, and results appear as they are found |

No directory is copied to RAM. The header fields kept are about 16 bytes per directory in use, for at most 8.

### 7.6 Writing

As the database (`iddb-compact.md` 4.3): page 0 erased first, every other page written, page 0 written last. A
write cut short leaves no directory file, never a wrong one. The file is always written whole. For 350 KB that is
about a minute: the cable carries 11.5 KB a second before the protocol's compression (text shrinks well), and 86
sectors are erased at up to 0.4 s each.

### 7.7 Saving space (2026-12-20)

The area holds 384 KB: 512 KB less the repeater list's 128 KB at its top (`rpt_list.h`). The five lists the editor
ships, all loaded, took 389,120 bytes, 95 of its 96 pages, leaving no room for the XLX lists or for FM networks' node
lists (13.1).

**Where the bytes went.** Measured on the shipped lists (`docs/data/reflectors`, `docs/data/dmr`):

| List | Records | Names | Second lines | Different second lines | Lines the same as the record before's |
|---|---|---|---|---|---|
| D-STAR | 4,222 | 49,198 B | 133,677 B | 641 (21,515 B) | 3,246 |
| P25 | 527 | 4,679 B | 12,802 B | 258 (8,165 B) | 88 |
| NXDN | 479 | 4,717 B | 12,769 B | 265 (8,254 B) | 91 |

A D-STAR reflector's modules each repeat their server's description, so most of that list was the same 40 characters
again. The talkgroup lists (BrandMeister, TGIF) have names only and nothing repeated.

**What was weighed.**

| Method | Saves on the five lists | Cost on the radio |
|---|---|---|
| `SAME`: a repeated second line is one byte (built) | 131,072 B (32 pages), the file 258,048 B | No RAM beyond 2 bytes in the cursor; a lookup by name reads nothing more, a line asked for is one more small read; 132 bytes of flash (the LTO image 882,284 to 882,416 bytes) and no stack (the UI task still has 44 bytes spare) |
| LZ4 per 4 KB page, with the decoder already in the firmware (`core/cps/cps_lz4.c`, MIT, used by the fast codeplug protocol) | Record pages to 42-47 % (greedy encoder with a 64 or a 4,096-entry hash, measured with an estimator written from the public block format) | A page must be decoded whole: a 4 KB buffer instead of today's 64-byte window. The link map shows about 21 KB unused between the stack and the codec window, not confirmed unused. The decoder adds no flash |
| A name sharing its start with the name before | about 8 KB on D-STAR | A second cursor field and copying; not worth it |
| Leaving out D-STAR's second lines | 220 KB to 68 KB | Loses the descriptions |

`SAME` was built first: nearly all of LZ4's gain on these lists is the repeated descriptions, and it needs no buffer.
LZ4 stays the next step if the area fills again, once the RAM is confirmed free.

**Result.** Each directory's pages, including its index page, before and after (the whole file adds its header
page):

| Directory | Version 1 | Version 2 |
|---|---|---|
| BrandMeister | 32 KB | 32 KB |
| TGIF | 68 KB | 68 KB |
| D-STAR | 220 KB | 100 KB |
| P25 | 28 KB | 24 KB |
| NXDN | 28 KB | 24 KB |
| The file | 389,120 B (95 pages) | 258,048 B (63 pages) |

Every record of the version 2 file reads back the same through the firmware's reader (`netCfgTest FILE TAG`) as
through the version 1 file: 10,402 records.

**How it reads.** The radio walks a page from its first record (`net_dir.c` `next`), so it keeps the offset of the
last line written out in the page (`net_dir_t.c_line`). A record with `SAME` reads its line from there, into the
record buffer it already has (the UI task's stack has 44 bytes to spare), and only when the caller wants the line. A
`SAME` with no line before it in the page is a damaged record, as a bad length is.

**Who writes it.** `tools/net_write.py` (`encode_dirs`), and the web editor (`netdir.js` `encodeDirs`, patch
`integration/cps/directories-same-line.patch`) with the same rule, so both make the same bytes; the editor's
`reflists` fixtures are made by `net_write.py` and checked byte for byte. Both readers take versions 1 and 2. A
radio with firmware older than this patch says it has no directory file for a version 2 file, as for any version it
does not know; loading the lists again after updating the firmware fixes that.

Tests: `netCfgTest` (`test_dir_same`: in order, backward, after a seek, by name, with the line not asked for, search,
`SAME` first in a page refused; version 3 refused), `netWriteTest.py` (`same_line_check`: version 2 only with
`SAME`, half the size, no `SAME` first in a page, the radio's reader agrees, a damaged file refused by both readers),
and the editor's `netdir-same.test.mjs`.

## 8. Saved state

A third settings page. The record is 472 bytes in two pages today; these fields start page 3.

| Field | Size | Content |
|---|---|---|
| `net_flags` | 1 | Bit 0: keep the talkgroup between repeaters of one network |
| `net_state[8]` | 6 each | One slot per network in use |
| reserved | 3 | 0 |

A slot:

| Bytes | Content |
|---|---|
| 2 | The name check of the network's record, so a slot left by another codeplug is not used |
| 3 | Direct: the talkgroup in use. Dialed: the entry last asked for. 0 = none |
| 1 | Bits 0-1: 0 nothing asked, 1 asked for, 2 disconnected. Bits 2-7: the record number the slot was written for |

52 bytes in all. The record is held in five copies in RAM, so 260 bytes of the 10,056 free. With more than 8
networks in use the slot unused longest is taken over.

The slot in use on a repeater is not saved; it returns to the channel's own at power-on, as today.

## 9. Sending a command on DMR

A command is a short voice call with silent audio to the command's number, group or private as the definition
says, on the repeater's slot, for the key time.

| Step | |
|---|---|
| 1 | Refuse if the channel is busy, receive only, or a call is up (rule 3 of 3.4) |
| 2 | Form the number through the prefix (section 4) |
| 3 | Key, send the call for the key time, unkey |
| 4 | Dialed connect: record the entry as "asked for". Disconnect: record "disconnected" |
| 5 | The talk target is what it was: the talkgroup in use, or the gateway talkgroup |

The pieces exist in the radio core (`core/radio/radio_sm.c`, `core/dmr/call/dmr_call.h`), read 2026-11-25:

| Need | Existing piece |
|---|---|
| Keying without the PTT key | The emergency hot mic calls the state machine's own PTT-down and release, with a flag that says the key did not do it |
| A target for one call only | The one-shot target: an ID, group or private, used for one transmission, after which the talk target is the normal one |
| Silent audio | The call stack sends AMBE silence when it is given no audio source |
| The refusals | PTT-down already refuses for a busy channel, a receive-only channel and no DMR ID |

What is new is one request to the radio core (the number, the call type, the time) and the timer that releases.
There is no existing request that does this; none was found among the core's requests.

FreeDMR's pages ask for "up to 3 seconds" and a private-call hang time of 3 seconds in the radio so that it falls
back to TG 9. Here the fall-back is immediate and by design (step 5), so no hang time is involved.

## 10. The loader

`tools/net_write.py`, on the pattern of `tools/iddb_write.py`, over the fast codeplug protocol.

| Command | Does |
|---|---|
| `build DEFS --out FILE` | Reads the definitions file and the lists it names; writes the directory file and a report (entries, cut names, replaced characters) |
| `put DEFS [--port PORT]` | Builds, then writes the directory file to the radio, and the definitions and repeater bindings to the codeplug's keyed area. Prints how full the keyed area is |
| `show [--port PORT]` | Reads back what the radio holds: networks, repeaters, directories and their counts |
| `restore FILE` | Puts back the backup `put` saved before writing |

The definitions file is TOML. An example:

```toml
[[network]]
name = "BrandMeister"
tag = "BM"
list = "TGList_BM.txt"          # number,name per line; '#' comments; also CSV with a header
select = "direct"
modes = ["dmr"]                 # offered to DMR channels only; left out: any mode its kind allows
disconnect = 4000
echo = 9990
favorites = [3100, 91, 310]

[[network]]
name = "FreeDMR Dial"
tag = "FREEDMR"
list = "TGList_FreeDMR.txt"
strip_prefix = 8                # the hotspot's own list carries its prefix
select = "dialed"
connect_call = "private"
gateway = 9
disconnect = { number = 4000, call = "private" }
status = { number = 5000, call = "private" }
echo = 9990
slot_locked = true

[[repeater]]
channel = "Hotspot TGIF"        # an existing DMR channel, by name
network = "TGIF"
prefix = 5
default = 31665
```

A repeater names a channel that already exists in the codeplug: the channel itself (frequencies, color code,
slot) is made with the editor as any DMR channel is. The loader adds the binding.

List files are the owner's to supply (from the hotspot's `/usr/local/etc`, or a network's own download). Nothing
is bundled, so no list is redistributed.

The web editor takes this over in a later phase. In phase 1 the editor is changed in one place only, the
database's end for the DM-32UV (7.1); it already keeps keys it does not know when it writes a codeplug.

## 11. Building it

### 11.1 Phase 1: DMR

A third patch of this branch's series, `integration/current/dmr-networks.patch`, applied after the two existing
ones. A build switch, `CONFIG_DMR_NETWORKS`, on for the DM-32UV.

| Part | Content |
|---|---|
| Records | The two key families of sections 5 and 6: read, checked, the favorites written, bindings kept in step with the radio's channel editor |
| Directory reader | Section 7, beside the database reader; the database's end moved in the firmware and in the editor's `radios.json` (7.1) |
| Radio | The talkgroup in use from state; hearing the slot; the prefix; the rules of 3.5; the command call of section 9 |
| Settings | Page 3 and the "On changing repeater" row |
| UI | Home's lines, the directory picker, the Link screen, Quick tiles 5, 8 and 9 on a network repeater, two assignable functions |
| Loader | Section 10 |
| Simulator | A hotspot stand-in that takes the command calls, so the flows run on the computer |
| Tree documents | A specification page in `build/current/docs/spec`, the user guide's DMR chapter, the strings in the translation files |

Tests on the computer, written with each part:

| Test | Checks |
|---|---|
| Directory | A file built from this specification by the loader, read by the firmware's reader: every number found, the names equal, numbers absent not found, a file cut short rejected |
| Prefix | Section 4 both ways, the refusals |
| Definition and binding | Short records, unknown versions, a binding whose network is missing, a stale name check, rename, delete and copy on the radio |
| State | Each row of 3.5; a slot from another codeplug not used; the ninth network |
| Flows | In the UI simulator: pick a talkgroup and key; dial and talk on the gateway; disconnect; a command refused while busy; the slot key refused when locked |
| Loader | `build` twice gives the same bytes; `put` against the simulated radio and `show` agree |

On the air, by the owner, with the hotspot: BrandMeister direct, TGIF with prefix 5, SystemX dialed with prefix 4.
Nothing in this branch has been on a radio yet, so the first session also proves the earlier work.

Rough size, before any code: 8 to 12 KB of flash (96 KB free) and under 1 KB of main RAM including the 260 bytes
of settings (10 KB free).

### 11.2 Later phases

| Phase | Content | Note |
|---|---|---|
| 2 | Wires-X and M17 on the same Link screen and on tile 9; Wires-X favorites gain names | **Wires-X built 2026-11-26** (`link-fusion.patch`, section 11.3). M17 opens from tile 9 and the Link key but keeps its own screen and tile 8 |
| 3 | **Built 2026-11-26 (11.5), without names on Home.** D-STAR: reflector directories with modules (kind 2), the link commands, names on Home | The field tables are in the reflector plan. D-STAR itself is unverified on the air |
| 4 | **Built 2026-11-26 (11.4).** P25 and NXDN through a hotspot: reflector directories, disconnect 9999, echo 10 | The gateway's behavior is from memory |
| 5 | The web editor: networks, repeaters, importing lists | Replaces the loader for everyday use |
| 6 | **The reply is read and shown on Link (11.5); not yet on Home.** D-STAR's text replies, for a confirmed link on Home | |

### 11.3 Phase 2 as built: Fusion (2026-11-26)

`integration/current/link-fusion.patch`, applied after `dmr-networks.patch`. In-tree description:
`build/current/docs/spec/ysf.md` 9.4 and 9.5. Screens: `docs/screens/fusion/`.

| Item | As built |
|---|---|
| Entry | Quick tile 9 "Link" on a YSF channel and in the VFO, the Link key, and the Tools row. The Wires-X tile (3 on a channel) is gone; a YSF channel's tile 3 is off |
| Link rows | Status, Directory, Dial a number, Disconnect: the rows and order of a DMR network's Link screen |
| Directory | Local, no transmission: Search by name, All rooms, the rooms kept by name, Who is there. OK connects, OK held removes |
| Names | Kept with the favorite when it is added from a list; learned later from any list page for a favorite without one. Keyed record `0xD0F1` (7 places of 19 bytes); the ids stay in the settings |
| Tile value | The room the node last reported, without a mark (the node's own word). Forgotten on a channel change. Not refreshed by itself |
| One handler | Tile 9 and the Link key go through one function for YSF, M17 and DMR networks. Tile 9 no longer depends on the DMR switch; the Link key function is offered only with `CONFIG_DMR_NETWORKS` (without it a stored Link reads as Default) |
| Cost | 1,432 bytes of flash (814,632 to 816,064), 252 bytes of main RAM (9,180 free) |
| Tests | `test_names` in `ysfWiresxTest`; the Wires-X flows in `uiFlowTest` rewritten (24), on every key map. Builds clean with `CONFIG_YSF_WIRESX`, `CONFIG_DMR_NETWORKS`, `CONFIG_M17` or `CONFIG_YSF` off |
| Not done | A Home line for the room; refreshing the room by itself; M17 on the common rows; anything on the air |

Different from DMR on purpose: the Wires-X directory is the radio's short list of rooms kept, not a file loaded by
a script, because the node itself supplies the full list with names on request.

### 11.4 P25 and NXDN as built (2026-11-26)

`integration/current/link-p25-nxdn.patch`. In-tree description: `build/current/docs/spec/dmr-networks.md` 8.
Screens: `docs/screens/p25-nxdn/`.

| Item | As built |
|---|---|
| Model | A conventional P25 or NXDN channel bound to a definition, by the same loader. Always direct: the hotspot's gateway links to the talk group it hears |
| Picking | Tile 8 opens the directory in place of the number editor. OK sets the talk group for now, as the Quick tile does. Not saved; no "Keep talkgroup" |
| Home | The talk group's name from the directory follows its number |
| Link (tile 9, the Link key) | Directory, Dial a number, Disconnect, Echo test, where the definition has the number |
| Disconnect | A call of silence to the definition's number, keyed by the radio for the key time, shown as a transmission. The engine is told to send silence, so the microphone is never on the air. PTT's talk group is untouched |
| Numbers | 1 to 65535. The prefix is not applied |
| Tests | Command call in `radioCoreTestP25` and `radioCoreTestNxdn` (a far engine hears talk group 9999, silence, then talk group 1 from PTT); 14 "Air net" flows |
| Not checked | On the air. 9999 to unlink and 10 for the parrot are confirmed by a WPSD hotspot's own P25 and NXDN lists (2026-11-24), which name them Disconnect and Parrot |

**A fault found in phase 1 while doing this.** The radio task's request functions for a DMR network sent their
second value as the queue wait time, so on the radio the link state ("asked", "disconnected") and a definition's
key time never reached the state machine. The host tests call the state machine directly and did not see it. Fixed
in `link-dstar.patch` (`radio_task.c`: `post_pair`).

### 11.5 D-STAR as built (2026-11-26)

`integration/current/link-dstar.patch` and `src/dstar/` (`dv_slow.c` is new). In-tree description:
`build/current/docs/spec/dmr-networks.md` 9. Screens: `docs/screens/dstar/`.

| Item | As built |
|---|---|
| Link | On every D-STAR channel: Status (`I`), Link by name, Disconnect (`U`), and Directory where the channel is bound |
| The command | The destination call sign of a transmission the radio keys itself for 1.5 s, silence for voice, the channel's own header otherwise |
| The answer | The 20-character message in the slow data of the gateway's reply is decoded. The first one within 15 s of a command is shown on Link as `Gateway:` and the text, word for word |
| Directory | Kind 2. An entry is type (REF 1, DCS 2, XRF 3) x 100000 + reflector x 100 + module. The loader reads lists such as `docs/data/dstar/*.tsv` directly |
| Tests | `radioCoreTestDstar`: the command heard by a far engine, silence, the next PTT's destination, a far engine's message read, a repeated message counted once, a lost frame; 15 "D-STAR Link" flows; the loader's module numbers |
| Not done | A line on Home; favorites from the radio; Echo (it is a destination, not a command); the hint line of the directory still mentions digits |
| Not checked | On the air. D-STAR itself is unverified on this radio. The command letters are from memory of the common gateway software |

Cost of 11.4 and 11.5 together: 3,212 bytes of flash (816,064 to 819,276), 96 bytes of main RAM (9,084 free).

Known limit of the whole series: `tools/build_current.py --no-dstar` stops at `link-wiresx.patch`. This branch's
patches were made on the D-STAR tree and have not been fitted to the one without it.

## 12. What was checked in the code (2026-11-25)

| # | Assumption | Result | Effect |
|---|---|---|---|
| 1 | A channel tagged with a kind the firmware lacks stays usable | **False.** It is parked: no audio, no PTT | No new kind. Plain DMR channels and records in the development key range (5.1) |
| 2 | The database's end comes from the radio | **False for the editor:** a constant per radio. The fast protocol does report the image's end, and `tools/iddb_write.py` has no limit of its own | The patch changes the constant and the firmware's limit together (7.1) |
| 3 | Names can be UTF-8 | **False.** Text is one byte a character: ASCII and Latin-1. UTF-8 is only for the Chinese catalog | Names are stored in the radio's bytes; the loader converts (7.4) |
| 4 | Scanning 84 KB is fast enough to search at once | **Not knowable here:** the read rate is not documented | The search runs in steps regardless (7.5) |
| 5 | 350 KB writes in well under a minute | **About a minute,** from the documented 11.5 KB a second and the erase time | Stated so (7.6) |
| 6 | The radio can start a call itself | **Yes, from existing pieces,** though no ready request exists | One new request in the radio core (9) |
| 7 | "Hear all" can serve as "hears the slot" | **No:** it also takes any color code and both slots. But the call stack has "every talkgroup on our slot" as a separate filter | The repeater sets that filter alone; Quick 5 stays the wider monitor (3.2, 6) |
| 8 | Ids 10 are free upstream | **Moot, and worse than assumed:** upstream's registry already differs from this tree's at ids 5 and up | No ids are taken (5.1). The difference matters to the rebase that is on hold, and is the fork author's to settle |
| 9 | Room in the keyed sector with the owner's codeplug | **Not measured:** no codeplug here | The loader reports it and refuses a write that does not fit (6) |

## 13. Open, and not blocking

| Point | Why it does not block |
|---|---|
| How SystemX is dialed; ADN's and AmComm's commands; DMR+ call types | Fields of a definition, edited in a file |
| Whether a hotspot prefixes private calls | Private calls to people are sent unprefixed until known |
| Several networks on one entry | The binding reserves room; phase 1 uses one entry per network |
| Reflector descriptions for D-STAR: module names for REF (308), DCS (3,213), XRF (3,023) and XLX or URF (3,163) are in `docs/data/dstar/`, from the operators' dashboards; about half of the addresses gave none; `xlx-reflectors.tsv` has a comment per reflector. Reuse terms unstated. P25 and NXDN reflector names from a hotspot's lists are in `docs/data/p25-nxdn/` (added at the owner's decision, 2026-11-26); they come from dvref.com, whose use policy is unread | Before lists are shipped |
| **To do: FM channels on a network** (the owner, 2026-11-26). Analog repeaters and nodes are linked too, and are controlled by DTMF commands sent from the radio. The channel editor's Network row leaves FM out today. Research first, for EchoLink, AllStar and IRLP: how a node on a repeater is controlled (connect by node number, disconnect, status, the prefix a repeater puts on the commands), and what the three have in common. Research done 2026-12-18 (13.1), with a proposed field layout for the owner to review; nothing is built | A later phase; FM channels work as before |
| Making "Call back" lasting on a network repeater | Noted by the owner as a possible later change |
| **Scanning** | Out of scope, and it will need a rethink (the owner, 2026-11-25). Scan and dual watch work on channels. A network repeater is one channel with a changing talkgroup, so a scan list of channels no longer expresses "scan these talkgroups", and a zone of repeaters scans repeaters, each heard on its whole slot. Phase 1 leaves scan as it is: a network repeater is scanned as the DMR channel it is |

### 13.1 FM networks by DTMF: research (2026-12-18)

A proposal for the owner to review. Nothing here is built, and the field layout is not decided.

**What the systems do.** From public user guides and node owners' help pages (sources below). No GPL code was read.

| | Connect | Disconnect | Status | Notes |
|---|---|---|---|---|
| EchoLink | The node number, 4 to 6 digits | `#` drops the station connected last; `##` drops all | Often `08`. Sources disagree: some list `09` | Every code is set by the node's owner (Sysop Settings, DTMF tab). Many add a prefix (`A`, `99`) so that other DTMF on the repeater does not connect by mistake |
| AllStar | `*3` + node number. `*2` + node connects listen only | `*1` + node number; `*71` drops all | `*70` this node's links; `*73` system-wide | The standard command list. A node only acts on the codes its `rpt.conf` maps, so a node can differ |
| IRLP | The node or reflector number, 4 digits. Some nodes want a prefix (`*`) | `73` drops all | No common code | Some guides say to key up and wait about half a second before the digits. Some nodes drop the link after minutes with no activity |

**What follows for the fields.**

| Finding | Consequence |
|---|---|
| No code is fixed: each node's owner sets them, and repeaters may put their own access code first | Each command is a free DTMF string in the definition. The built-in defaults are only suggestions; the right codes come from the repeater's help page |
| The node number goes in different places: alone (EchoLink, IRLP), after a prefix (`*3`, `99`), and in AllStar's disconnect (`*1` + node) | Connect and disconnect are templates with a place for the number. Status and disconnect-all are plain strings |
| Some commands have no number at all (`#`, `73`, `*70`) | A template without the number place is sent as written |
| IRLP guides say to wait about half a second after key-up before the first digit | A delay before the first digit |
| Repeater controllers differ in how fast they decode | A digit length and gap; the radio's own DTMF settings are the default |

**Proposed fields** (one set per FM network definition, written by the loader's definitions file as DMR ones are):

| Field | Example: EchoLink | Example: AllStar | Example: IRLP | Rule |
|---|---|---|---|---|
| Connect | `N` or `99N` | `*3N` | `N` | Required. Digits `0-9 * # A-D`; `N` is where the number goes |
| Disconnect | `#` | `*1N` | `73` | Optional. `N` is the number last connected; with none known, the command is not offered |
| Disconnect all | `##` | `*71` | | Optional |
| Status | `08` | `*70` | | Optional. The answer is the node's voice: the radio only sends |
| Echo test | the node number of an echo test server | | | Optional, a number used as Connect; for Parrot (echo test) on Link |
| Number length | 4 to 6 | 4 to 6 (to check) | 4 | Shortest and longest number accepted when dialed |
| Delay before the first digit | 0.5 s | 0.5 s | 0.5 s | Tenths of a second; 0 = the default |
| Digit length and gap | | | | Milliseconds; 0 = the radio's DTMF settings |

The sent string must fit the radio's DTMF limit: the stored DTMF memories (`codeplug_dtmf`) hold 16 digits as one
4-bit code each (0-9, A-D, `*`, `#`), and a template would be stored the same way, with one spare code for `N`. A
directory of EchoLink or AllStar nodes would use the definition's existing directory tag and number list, as
talkgroups do.

**Open for the owner.**

- Whether a repeater channel carries several FM networks (many repeaters run EchoLink and AllStar together, each
  with its own prefix). The binding reserves room for more than one entry (section 13).
- Whether the radio should show what it sent (for example "Sent *3 2000") as it does a DMR command's number.
- Whether the definitions file ships EchoLink, AllStar and IRLP examples with the common codes above.
- How the record is laid out: a new layout version of the definition record (5.2), or a second record per
  definition in the development key range.

Sources (read 2026-12-18): EchoLink's DTMF functions and Sysop Settings help (`echolink.org/help_ex/`); an EchoLink
node control page (`wikiwiki.jp/dcn/EchoLink/Control`); AllStarLink Standard Commands
(`allstarlink.github.io/basics/standardcommands`) and its community forum; IRLP node pages
(`casperarc.net/wiki/index.php/IRLP_DTMF`, `qsl.net/k0rpt/how_to_s.html`) and an IRLP explainer
(`qsl.net/w7rdr/documents/IRLP_explain.pdf`).

## Log

| Date | Change |
|---|---|
| 2026-12-20 | Directory file version 2: a repeated second line is one byte (`SAME`, 7.4); the shipped lists from 389,120 to 258,048 bytes; findings and the methods weighed (7.7) |
| 2026-12-18 | FM networks by DTMF: research on EchoLink, AllStar and IRLP control and a proposed field layout (13.1), for the owner to review |
| 2026-11-28 | [channel-networks.md](channel-networks.md) written, and a verifier agent (`.claude/agents/network-logic-verifier.md`) that checks the logic against the documents with probes of its own. Its first run found six faults, fixed in `network-fixes.patch` with the tests that were missing (channel-networks.md 8.1). Default image: 821,020 bytes of flash, 202,320 of RAM |
| 2026-11-28 | The Network row's open items: rows for a hotspot's prefix and the default talkgroup on a DMR channel; a definition names its modes (octet 31 bits 4-7, `modes` in the loader's file) and is offered to those only; a deleted channel's binding goes with it; the unused-function warning with channel editing off fixed in `link-dstar.patch`; the catalogs synced and translated in a new last patch, `i18n-catalogs.patch` (Chinese in part: its glyph table lacks characters, and the font to rebuild it is not here). With all of it the default image is 820,796 bytes of flash and 202,320 of RAM: 1,516 and 56 over the image without the rows. A clean `build_current.py` reproduces the tree; host tested only |
| 2026-11-26 | The channel editor's Network row (`channel-network.patch`, in-tree spec section 10): a channel is put on a network on the radio, 868 bytes of flash and 24 of RAM. The UI simulator in a window with the real lists (`tools/ui_live.py`, `sim-live.patch`). To do noted: FM channels on analog networks (section 13) |
| 2026-11-26 | P25 and NXDN (11.4), D-STAR with the gateway's text answer (11.5); the lost request value of phase 1 fixed |
| 2026-11-26 | Fusion on the common Link screen (11.3) |
| 2026-11-26 | Phase 1 built and tested on the computer (section 0) |
| 2026-11-25 | The nine assumptions checked in the code: records moved to the development key range with plain DMR channels, names in the radio's text bytes, the slot filter, the command call from existing pieces |
| 2026-11-25 | First version: the two plans merged, with the record layouts, the directory file, the state and the loader |
