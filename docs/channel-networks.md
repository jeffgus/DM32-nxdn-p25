# Channels on a network: how the editor, the files and the modes fit together

This page explains what the channel editor's Network rows store, how the radio gets from a channel to the right
list of talkgroups, reflectors or rooms, and how each mode asks a repeater or hotspot to link, unlink or report.
It is the plain description. The exact layouts are in the firmware tree's own specifications:

| Subject | Specification (in `build/current` after `tools/build_current.py`) |
|---|---|
| DMR networks, P25, NXDN, D-STAR, the editor's rows | `docs/spec/dmr-networks.md` |
| Fusion and Wires-X | `docs/spec/ysf.md` section 9 |
| M17 gateway commands | `docs/spec/m17.md` section 8 |

**Status.** Everything here is built and tested on a computer only. Nothing has been tried on a radio or on the
air. Command numbers and letters come from how the common gateway software behaves; section 8 lists what is
unconfirmed.

## 1. The four pieces

| Piece | Where it lives | What it holds | Who writes it |
|---|---|---|---|
| Channel | The codeplug, as always | Frequency, mode, color code, contact and so on. Nothing about networks | The CPS, the radio's channel editor |
| Network definition | The codeplug's keyed area, keys `0xD100` to `0xD11F` (up to 32) | Name, directory tag, kind, the modes it is for, direct or dialed, gateway talkgroup, the disconnect, status and echo numbers, slot lock, favorites | `tools/net_write.py`. Favorites are also changed on the radio, and M17's first favorite without an M17 list writes a definition of its own (kind 4, "M17", no directory) |
| Binding | The keyed area, key `0xD400` + channel number - 1 | Which definition the channel is on, a check of the channel's name, the hotspot prefix, its width, the default talkgroup | `net_write.py`, and the channel editor's Network rows |
| Directory | A file in the last 512 KB of the data flash | For each network's tag: every number with its name, sorted by number | `net_write.py` only |

A fifth record, the state (key `0xD0F0`), remembers per network what was last chosen or asked for, and the "Keep
talkgroup" choice.

The channel record itself is never changed. A radio or tool that does not know these records sees an ordinary
channel.

## 2. From a channel to its list

When a channel is selected the radio follows this chain. Any broken link makes the channel a classic one, and
nothing on this page applies to it.

1. **Binding.** Read the record at `0xD400 + channel - 1`. It must be layout 1, and its stored name check must
   equal the check of the channel's present name. A binding left by a channel that was since renamed by another
   tool, or replaced, does not match and is ignored. The radio's editor and the web editor write it again under a
   new name; firmware from before link targets reads a binding with no network as none, leaves it alone, and a rename
   there leaves it behind: the target of a Fusion, M17 or D-STAR channel without a network is orphaned, and renaming
   the channel back finds it again.
2. **Definition.** Read definition *n* named by the binding. It must exist.
3. **Directory.** Take the definition's 8-character tag and find its row in the directory file's table. A
   definition with a blank tag, or a tag the file lacks, has no directory: numbers still work, names do not.
4. **Lookup.** A number's name is found through the directory's index (one index read, part of one page). The
   list is read in place, a few records at a time; nothing is copied to RAM. A search by name reads a page a step.

The definition decides what the list is and what picking an entry does. The binding decides how numbers are sent
through this particular repeater or hotspot.

## 3. The channel editor's rows

The channel's settings (**OK**, **5**, **OK** on the channel in use) gained these rows under Mode.

| Row | Shown | OK does | Stored in |
|---|---|---|---|
| Network | On a plain DMR, P25, NXDN or D-STAR channel, when the radio holds a definition that fits or the channel is already bound. Not in a listen band, not on Copy here | Steps to the next definition that fits, by its number; None after the last | The binding's definition number |
| Hotspot prefix | On a DMR channel with a network picked | Steps None, 0 to 9, None | The binding's prefix |
| Width | The same, while the prefix is not None | Steps the digits after the prefix: 1 to 7, then 1. A new prefix starts at 6, or at the width the binding already has | The binding's width |
| Default TG | On a DMR channel with a direct network picked | Opens it; digits type a talkgroup in the network's own numbering; OK keeps it. 0 means the channel's contact | The binding's default talkgroup |
| Link to | On a DMR channel with a dialed network, a P25 or NXDN channel with a network, and every D-STAR, Fusion and M17 channel, network or not | Opens it: digits for the dialed entry, the talk group (1 to 65535) or, on Fusion, the Wires-X room (five digits, shown as 00014; 00000 is none); text entry for a D-STAR reflector and module (REF001 C) or an M17 one (M17-USA A). Empty or 0 is none | The binding's default talkgroup (a number), or its text (D-STAR, M17); a binding with no network when the channel has none (spec 2.4). Fusion's room is the channel record's own WIRES-X room (the same field the CPS writes); a number an older release left in a Fusion binding is not read |
| Sends | The same, on a direct network (a dialed network's PTT goes to its gateway talkgroup) | Nothing: it shows what PTT sends for the default talkgroup, such as 5003100 for 3100 with prefix 5 and width 6, or 3100 with no prefix. With 0 it is the contact's talkgroup. "Too long" when the talkgroup has more digits than the width, or the result is above 16776415, the largest DMR ID (it can't be sent; the radio then uses the contact) | Not stored |

Rules the editor follows:

| Rule | Detail |
|---|---|
| What fits | A D-STAR channel: only definitions of the kind "reflectors with modules". DMR, P25, NXDN: every other kind but the D-STAR call list and the M17 list (kinds 3 and 4, never a channel's network). A definition that names its modes is offered to those modes only; one that names none is offered to every mode its kind allows. Fusion and M17 take none. Holding 9 uses the same test |
| A binding that does not fit | One the loader made without looking at the mode, or one left by a mode changed since (a DMR network on what is now a Fusion channel), or one whose network is gone: Network and Link to say None, its number is no link target (holding 9 says "No link target saved"), and a save leaves the record exactly as found unless you pick a network or set a Link to |
| Mode stepped | A network that no longer fits is dropped with the step. The prefix, its width (back to 6) and the default talkgroup go with it, and whenever the channel is no longer DMR |
| Another network picked | The prefix returns to None, the width to 6 and the default talkgroup to the contact. They belonged to the other network |
| Prefix stepped | A default talkgroup the new prefix can't send becomes the contact |
| Width stepped | The default talkgroup is kept; Sends says "Too long" if it no longer fits |
| Save | The binding is written after the channel, whenever the channel is or was bound or has or had a link target. It is written again under a new name and for Save as new channel (network and link target, as the other fields), because it is found by the name's check |
| None | Clears the network only. On a DMR, P25 or NXDN channel the Link to row belongs to the network and goes with it, its target too; on a D-STAR channel the reflector stays. Link to set to None clears the target. The record is removed when neither a network nor a target is left |
| New channel from current | Starts on the network of the channel in use, with its prefix, default talkgroup and link target |
| Copy here | Never bound and never given a link target: the Network and Link to rows are not shown |
| Upgrading | A Default TG saved earlier on a network you dial (which the radio never used) now shows as that channel's Link to entry, and holding 9 links it. Set Link to None if you do not want it |
| Channel deleted | Its binding is removed with it |
| Width | Set to None, the prefix hides the Width row and the width is kept with the binding. A new binding has 6 |
| Not editable on the radio | Definitions and directories. They come from `net_write.py` |

FM, Fusion and M17 channels have no Network row. Fusion and M17 need none (sections 6 and 7), but have Link to. FM
is a to-do (section 9).

Holding 9 on Home links the channel's Link to, by the path and with the refusals of its Link screen: a dialed entry,
a D-STAR reflector, a Wires-X room and an M17 reflector are asked for (Link opens and says how it went); a direct
network's talkgroup and a P25 or NXDN talk group become the talk target, nothing sent. Nothing saved: "No link
target saved", as for a number left on a channel that has no target (a classic DMR, P25 or FM channel on no
network). While scanning it says "Stop scanning first" and sends nothing, as every Link command does in every mode
(dual watch is no scan here); the radio itself refuses a DMR command call while scanning too. M17's Type a reflector
entry starts on the channel's reflector, so OK alone links it. An M17 reflector that is not nine
characters ending in the module, or a room above 99999, is refused as Link refuses it, never cut to fit. On a
DMR Tier III or NXDN Type-C trunked channel 9 stays a speed dial; on a P25 trunked channel it holds the active talk
group. Holding 8 talks to what was heard (the Call back key does the same): on DMR the caller as before, on P25 and
NXDN the last group heard becomes the talk group for now, on a P25 trunked channel it holds or releases the group
followed (as 9 does there), on NXDN Type-C it says "Talk group fixed on this channel", on D-STAR it replies by call
routing, on M17 the caller becomes the destination; on Fusion and FM "No calls heard yet". In the VFO a held digit is
typed. Choosing, tuning and scanning a channel never transmit.

## 4. The network files

`net_write.py` reads one TOML file and the list files it names, builds the directory file, and writes it with the
definitions and bindings. It is in each [release](https://github.com/jeffgus/DM32-nxdn-p25/releases)'s `dm32-pc-tools.zip` (`tools/net_write.py`, with the
lists under `data/` and an example `my-networks.toml`), or at `build/current/tools/net_write.py` after a local build.
The commands below are run from the unpacked folder.

```toml
[[network]]
name = "BrandMeister"
tag = "BM"                      # ties the definition to its directory
list = "brandmeister-talkgroups.txt"
columns = { name = 2 }          # this list is number;option;name;description
kind = "talkgroups"             # or "reflectors", "modules" (D-STAR), "calls" (D-STAR), "m17"
modes = ["dmr"]                 # the editor offers it to these modes only; left out: any its kind allows
select = "direct"               # or "dialed"
disconnect = 4000
echo = { number = 9990, call = "private" }    # the Link screen's Parrot (echo test): BrandMeister's is a private call
favorites = [3100, 91, 310]

[[network]]
name = "TGIF"
tag = "TGIF"
list = "TGList_TGIF.txt"        # number,name
modes = ["dmr"]

[[repeater]]
channel = "Hotspot BM"          # an existing channel, by name
network = "BrandMeister"        # the hotspot's first network: no prefix, every talkgroup as it is
default = 91                    # optional: the talkgroup the channel starts on

[[repeater]]
channel = "QX1M17 rpt"          # an M17 channel: no network, a link target alone
link = "M17-USA A"              # the reflector its Link to row holds (D-STAR: "REF001 C"; Fusion: see `link` below)

[[repeater]]
channel = "Hotspot TGIF"        # a second channel on the same hotspot frequency
network = "TGIF"
prefix = 5                      # optional: this hotspot's digit for the network (TGIF 31665 goes out as 5031665)
width = 6                       # optional: the digits after the prefix, 6 unless set
```

A hotspot on several networks usually takes the first one, often BrandMeister, with no prefix, and puts a digit in
front of the others' talkgroups. Each network on the hotspot is then a channel of its own on the radio, on the
same frequency, bound to that network with that network's prefix.

| Key | Effect on the radio |
|---|---|
| `tag` | Which directory the definition reads |
| `kind` | `talkgroups` and `reflectors` are lists of numbers. `modules` is D-STAR's: an entry is a reflector and a module. `calls` is the D-STAR call list (call routing): a call sign PTT sends to, a name and a group's leave call sign a line (`DSTAR1;QuadNet Array;DSTAR1 T`); one list for every D-STAR channel, picked from Link's "Call station/group", never bound to a channel (`docs/data/dstar/dstar-calls-quadnet.txt` is QuadNet's Smart Groups). `m17` is the M17 list: a reflector and module and a name a line (`M17-USA A;Name`), one list for every M17 channel, picked from M17 Link's Directory, never bound to a channel; favorites by name or number |
| `modes` | Which channels the editor offers the network to |
| `select` | `direct` or `dialed`: what picking an entry does (section 5.1) |
| `gateway` | A dialed network's talkgroup for PTT |
| `disconnect`, `status`, `echo` | The numbers the Link screen calls. A row is left out when its number is missing |
| `connect_call`, and `call = "private"` on a command | Whether that command is a private or a group call |
| `slot_locked` | The timeslot can't be changed from the Quick menu |
| `columns`, `strip_prefix` | Which column of the list holds the name (`name`), a second line (`line`) and each talkgroup's timeslot (`slot`: 1, 2, `TS1`, `TS2`, or empty for the channel's), as in `columns = { name = 1, slot = 2 }` for a `number;name;slot` list; a digit to take off the front of the list's numbers. The timeslot is for systems that tie each talkgroup to one slot (Western States DMR); the loader stores it, the radio's use of it is still to come |
| `key_time`, `own_id` | A command's key time in seconds; this radio's ID on the network |
| `[[repeater]]` | Writes a binding, the same record the editor's rows write. It also takes `width`, the digits after the prefix |
| `link` | The channel's Link to (section 3), held to the radio's own rules, ASCII only. Without a network, the record alone: a Wires-X room as five digits in quotes (written to the binding, which the radio no longer reads for Fusion: set the room in the CPS or the radio's Link to; the loader is still to be retargeted) (`"00014"`, 00001 to 99999; a bare TOML integer is an error, its leading zeros would be lost), a D-STAR reflector and module (`"REF001 C"`: REF, DCS or XRF, three digits, a letter; spaces are passed over as the radio passes them, so `"REF 001 C"` is REF001 C) or an M17 one: `M17-`, three letters or digits, a space and the module (`"M17-USA A"`). With a network, in place of `default` (both is an error): a number, a TOML integer or digits in quotes, at most 65535 on a network whose `modes` are only P25 and NXDN; a reflector and module on a network of kind `modules`. Text with a network is an error. The web editor's import checks the same |

The lists in `docs/data/` are in the form the loader reads: `dmr/brandmeister-talkgroups.txt` (with `columns` as
above), `dmr/TGList_TGIF.txt`, `p25-nxdn/p25-reflectors.txt` and `nxdn-reflectors.txt`, and for D-STAR `dstar/ref-modules.tsv`,
`dcs-modules.tsv` and `xrf-modules.tsv`. `xlx-modules.tsv` is not: an XLX reflector is linked under its DCS or XRF
name. A key the loader does not know is an error. A list file is a number (or a D-STAR module) and a name a line,
separated by a tab, `;` or `,`: the first entry's separator is the file's, and a tab or spaces at the end of a line
don't count. The number always comes first (`3167;Allstar;1`, not `Allstar,3167,1`): it is the entry's key, and a
plain `sort` puts the list in order and shows repeats. The first line before any entry that isn't one is taken as a
header. The loader warns about every other line it leaves out (another separator, no number in the first column, a
number over 16777215, a number already on an earlier line) and then lists each one with its line number and why,
as in `bm.txt:4: left out: its first column, "Allstar", is not a number; column 2 holds a number, 3167`. Names it had
to change (characters the radio can't show, too long) are listed the same way. The editor's "Import list…" shows the
same list in its dialog.

### NXDN caller names

NXDN unit IDs are 16 bits and numbered apart from DMR IDs: radioid.net keeps a separate NXDN list. The radio names an
NXDN caller from your contacts, then from the NXDN ID list, and never from the DMR ID database, where the same number
belongs to someone else. Load the list with the definitions file:

```toml
nxdn_ids = "nxdn.csv"   # radioid.net's NXDN list, downloaded by you
```

It becomes the directory `NXDNID` (call sign and first name per ID; a header line is skipped and IDs above 65535 are
counted in a warning). No network may use that tag. P25 shares DMR's numbering and keeps using the DMR ID database.

### 4.1 From a Pi-Star hotspot

A Pi-Star hotspot's DMRGateway file already says which networks it is on and which prefix each uses. Copy
`/etc/dmrgateway` off the hotspot (Pi-Star's configuration editor shows it too), then:

```sh
python3 tools/net_write.py --from-dmrgateway dmrgateway --definitions my-networks.toml -o hotspot.toml
```

It prints (or writes, with `-o`) `[[repeater]]` tables to review; it does not touch the radio. Read them, change each
`channel` to the name of your channel for that network (`--channel-template "HS {network}"` changes the names it
makes up; a radio channel name is 16 characters at most), and add them to your definitions file. Then `put` as usual.

| In the DMRGateway file | Becomes |
|---|---|
| `[DMR Network N]` with `Enabled=1` | A `[[repeater]]` table. A network not enabled gets a comment only |
| `Address` | The network: BrandMeister (`brandmeister.network` or a name ending in it), TGIF (`tgif.network` or a name ending in it), SystemX (`freestar.network` or a name ending in it), FreeDMR (`*.freedmr.*`). With `--definitions`, the network of your file whose name matches that or the section's `Name`. None of these (DMR+, a network of your own not in your file): the table is commented, with the section's `Name` as the network, for you to fix |
| `TGRewrite1=1,5000001,1,1,999999` | `prefix = 5`, `width = 6`: talkgroups 5000001 to 5999999 go to the network as 1 to 999999. A rule for one talkgroup (such as `2,9,2,9,1`) sets no prefix |
| `PassAllTG` and no such rule | No prefix (the hotspot's first network, usually BrandMeister) |
| Two different prefixes, or a range rule of another form | A warning, and the table is commented when the prefix can't be told |
| A prefix and width beyond the largest DMR ID (prefix 2 to 9 with width 7) | A warning, and the table is commented: no talkgroup could go out |
| A channel name over 16 characters (from `--channel-template`) | A warning |
| `[XLX Network]` | A `[[network]]` table, its list `xlxnnn-dmr.txt` and a `[[repeater]]` table: the hotspot's one reflector (`Startup`), its modules picked by a private call to `Base` + n (64001 = A), unlink a private call to `Base`, PTT on `TG`, no prefix. `--reflectors FILE` names the modules from `tools/reflectors.py`'s output; `UserControl=0` comments the tables |
| `Password`, `Options` | Never read, never printed |

### 4.2 In the web codeplug editor

The codeplug editor each release of this branch packages (`dm32-codeplug-editor.zip`; online at
<https://jeffgus.github.io/dm32-web-cps-flasher/>) edits the definitions and bindings: the same keyed records as
`net_write.py`, byte for byte (`integration/cps/networks.patch`, tested against the loader's own bytes).

| Where | What |
|---|---|
| **Networks** tab | One row per definition (32 at most): name, directory tag, kind, direct or dialed, gateway talkgroup, disconnect, status and echo numbers, modes, favorites, slot lock, listen only. The pencil opens the rest: private command calls, key time, module base, own ID |
| **Channels** tab | On every DMR, P25, NXDN and D-STAR channel, networks defined or not ("None (no networks yet)" until the Networks tab has one): a Network column (D-STAR: Reflector list) on All and the mode's tab, and on DMR Prefix, Width, Default TG and Sends, columns and rows of the channel's form (greyed until a network is picked; Width until a prefix is set), with the radio's rules (section 3): only networks that fit the channel's mode are offered, picking another network clears the prefix and default, a default the prefix can't send is refused ("Too long for the hotspot prefix"), Sends shows the ID it goes out as. A Link to column and row on the channels that have one (section 3), checked as the radio checks it (`integration/cps/link-target.patch`) |
| **Import networks file** | Your TOML definitions file, checked as the loader checks it. A network with the name of one already in the codeplug replaces it; `[[repeater]]` tables bind the channel of that name. The `list` files are not read |
| **Import Pi-Star DMRGateway** | A copy of `/etc/dmrgateway`, read by the rules of 4.1. For each enabled network you pick the codeplug's network and the channels that reach it through this hotspot; they get its prefix and width. Passwords are not read |
| Problems tab | Errors (they block a save or write): a dialed network without a gateway talkgroup, a bad directory tag, two networks of one name, a full settings area. Warnings (the radio stores these and decides at the call, 1.4): a channel on a network that doesn't fit its mode, a prefix that can't send the default talkgroup or one of the network's numbers |
| Write to Radio | The network records go with the codeplug's settings area. When each network number names the same network on the radio as in the codeplug that was opened, key by key: a key the radio changed since it was read (favorites picked on the radio, the talkgroup kept) stays the radio's. Otherwise (the radio's networks changed, or the file goes to another radio) the codeplug's whole set of definitions and bindings replaces the radio's, so a binding never points at another network |
| Copy, paste, duplicate | A copy of a bound channel is on the same network; deleting the network unbinds every copy |
| Import rules | As the loader: names folded to the radio's characters and cut to 16, numbers as Python reads them, `key_time` rounded half to even, a tag of 1 to 8 printable characters without spaces or lower case |

Differences from the radio's own editor, left for now: a channel whose mode changes keeps its binding (the radio drops it; the editor warns, and the radio never applies it); networks are offered on a DMR channel in a listen band and on a trunked NXDN channel, which the radio does not offer.

**Directories** (the talkgroup and reflector names): under the Networks table, "Load BrandMeister talkgroups" and
"Load TGIF talkgroups" put the lists that come with the editor (`docs/data/dmr`, refreshed monthly) in place in one
click, adding the network when the codeplug has none with that tag; each directory tag has "Import list…"
(the same list files and rules as `net_write.py`) and "Remove". The ID databases tab's "Download from RadioID" fetches radioid.net's
`nxdn.csv` as the NXDN ID list (directly, else through a public relay site as the DMR ID download does), or imports
one you downloaded. Reading the radio reads its directory file; Write to Radio writes the pages that
changed, header page last. A second line the same as the entry before's (a reflector's modules repeat its description) is
stored as one byte, which more than halves the D-STAR list; a radio whose firmware is older than that change shows no
directory for such a file, so update the firmware before loading the lists. A codeplug file doesn't carry the directories (they would make it about 8 MB); the
browser's draft does. After New or Open file the radio's directories are unknown and a write leaves them alone,
unless you import or remove a list, which then replaces the radio's whole set (the page warns).

## 5. How each mode uses it

The same two screens serve every mode: the **directory** and **Link** (Quick 9 or the Link key). Quick 8 is the talk
target in every mode: the directory on DMR, P25 and NXDN with a network, the call list on D-STAR, the room directory
on Fusion, the destination on M17 (holding # off DMR opens the same). What a row does depends on how that mode's
gateways are controlled. The same rules hold in every list: Search first, then the network's favorites (eight, each
network its own; Wires-X and M17 count as one network each), then the entries; OK picks, holding OK adds or removes a
favorite; the hint says "OK pick  Hold fav", with "0-9 number" where digits are a number. Link's Status row shows as
its value what is linked now (`4001?`, `REF001 C ?`, `00014?` while only asked). OK on a Recent entry talks back
where a mode can: DMR's caller, P25 and NXDN's group (the talk group for now), D-STAR's reply, M17's destination.

| Mode | Where the list comes from | Picking an entry | Link, unlink, status | What the radio learns back |
|---|---|---|---|---|
| DMR, direct network | The directory file | It becomes the talkgroup PTT uses. Nothing is sent | A short call to the definition's number | Nothing: the talkgroup is the radio's own choice |
| DMR, dialed network | The directory file | The radio calls the entry's number, then PTT talks on the gateway talkgroup | A short call to the definition's number | Nothing: the node answers by voice. The radio shows what it asked for, marked "asked" |
| P25, NXDN | The directory file | It becomes the talk group for now | A short call to the definition's number | Nothing |
| D-STAR | The directory file (kind `modules`), or typed (Type a reflector) | The radio sends the link command | A short transmission with the command as its destination call sign | The gateway's 20-character text, shown word for word |
| Fusion | The node itself, asked by radio | The radio asks the node to connect | A Wires-X request | The node's reply: its state, room and member count |
| M17 | The M17 list (kind `m17`), its favorites, or typed (Type a reflector) | The radio sends the link command | A short transmission with the command as its destination | Nothing: the gateway answers by voice |

### 5.1 DMR: direct and dialed

**Direct** (BrandMeister style). The network routes by talkgroup. Picking talkgroup 3100 simply makes 3100 the
target of PTT. There is no gateway group and no link to make.

On loading the channel the talk target is, in order: the talkgroup chosen on this channel since it was selected;
with "Keep talkgroup" on, the one stored for the network; the binding's default talkgroup; the channel's own
contact.

**Dialed** (a node or reflector that must be told what to connect to). There are two numbers in play:

| Number | Used for |
|---|---|
| The entry's own number | A short connect call the radio makes itself when the entry is picked |
| The gateway talkgroup | Every PTT afterwards. The node passes it to whatever it is connected to |

So picking an entry is "link", PTT is "talk on the gateway group", and Disconnect is "unlink". The radio cannot
know whether the link succeeded. It stores and shows what it asked for.

**The command call.** Connect, disconnect and status are voice calls of silence that the radio keys itself, without
PTT, for the definition's key time (1.5 s unless set), as a group or private call as the definition says. They are
refused wherever PTT would be, and unless the channel is idle. Echo on a direct network is different: it makes the
echo number the talk target for now, and the user talks.

**The prefix.** A hotspot on several networks tells them apart by a digit in front of the number. With prefix 4 and
width 6, talkgroup 91 is sent as 4000091 and the disconnect number 4000 as 4004000. A received group ID carrying
the prefix is shown without it. A number longer than the width cannot be sent and is never the talkgroup in use.
Private calls to stations are not prefixed.

**What is heard.** Every talkgroup on the channel's own timeslot and color code. The channel's RX group list is
not used on a network channel.

### 5.2 P25 and NXDN

Always direct: the hotspot's gateway links to the reflector named by the talk group it hears. Numbers are 1 to
65535 and the prefix is not applied. A picked entry holds for as long as the channel is selected and is not saved;
there is no "Keep talkgroup". Disconnect and Status are calls of silence to the definition's number: the engine is
told to send silence, so the microphone is never on the air. Echo makes the echo number the talk group for now.

### 5.3 D-STAR

A gateway's command is the destination call sign of a transmission. Link is on every D-STAR channel, bound or not;
the binding only adds the Directory row.

| Row | Destination sent |
|---|---|
| Status | Seven spaces and `I` |
| Type a reflector, or OK on a directory entry | The reflector, the module, then `L`: `REF001CL` |
| Disconnect | Seven spaces and `U` |

The radio keys the command itself for 1.5 s with silent voice frames and the channel's own header otherwise. The
channel's destination is back for the next PTT. A directory entry's number encodes the reflector and module: type
(REF 1, DCS 2, XRF 3) x 100000 + reflector x 100 + module (A = 1), so `REF001 C` is 100103. The first 20-character
message received within 15 s of a command is shown on Link as `Gateway:` and the text. The radio does not
interpret it.

## 6. Fusion: the node is the directory

Fusion needs no network file and no Network row, because a Wires-X node answers questions over the air. This is
the one mode with a real remote query.

| Step | What happens |
|---|---|
| Request | The radio keys itself and sends one Wires-X message in Data FR frames (the fork's engine, ysf.md 9): status (DX), a page of rooms (ALL), a search by name, connect to a room ID, or disconnect |
| Reply | The node answers about a second later with a message the radio reassembles and checks: its call sign, its state (unavailable, busy, not connected, connected), the room's ID and name; or a page of 20 rooms with names and member counts |
| Wait | Up to 6 s after the transmission. No reply is reported as "No answer from the node"; a whole reply the radio cannot use as "Unsupported reply format", with three rows on Link: the reason, its first four bytes, and its sequence, state and length |
| Confirmed | A connect only by "connected" to the room asked for, a disconnect by any state but connected. Otherwise the radio sends one status request by itself; still not confirmed, it stays "asked": "No answer from the node: 00014 (asked)", or "Not confirmed: 00014 (asked)" when the node answered about another room. A status the node gives later ("ROOM-5") then shows where it is. The radio does not ask again after that |

| Link row | Does |
|---|---|
| Status | Asks the node what it is connected to; its value is the node's room, or the room asked as `00014?` |
| Directory | Search by name, the favorites, then All rooms; opening it sends nothing. Search by name and All rooms each send a request when chosen; the favorites are listed from memory. OK on a room sends the connect request; holding OK adds or removes a favorite in every list. Quick 8 opens it too |
| Dial a number | A room's 5-digit ID, starting from the channel's Link to |
| Disconnect | Takes the node out of its room |
| Parrot | Connects room 00001, the echo test |
| Destination | The YSF destination call sign PTT sends |

A room becomes a change for now on the channel (one that Save to channel keeps as its Link to) only when the node
confirms it: "connected" to the room asked, never Parrot's 00001, and never a connect only asked.

Favorites are kept on the radio with the names the node supplied (keyed records `0xD0F2`, the ids, and `0xD0F1`, the names). The room shown on the
Quick tile is the room a connect asked for until the node confirms or reports otherwise, then the node's own last
report. A reply about another room does not name it on the radio: the room asked stays marked until a status says
where the node is. Until then the tile marks the room asked `00014?` (a dialed DMR network's entry `4001?`) and the main
screen's talk line says "00014 (asked)", then the room the node reports (the 240x320 main screens too). It is
forgotten on a channel change, with a request still waiting there, and not refreshed by itself. "Asked" means the
same in every mode: sent, not confirmed; Wires-X is the only mode that can confirm. D-STAR and M17 mark a reflector
linked the same way on the tile and the main screen (`001C?`, `USA A?`; "REF001 C (asked)"); a D-STAR gateway's text
replaces it when it arrives and names that reflector and module ("REF001 C" or "REF001C"), while M17's stays asked
(its gateway answers by voice only). Another channel, mode or the VFO forgets it. In dual watch a stop on the other
channel is a change of channel too, so it forgets the mark (a radio that hears the other channel on a receiver of its
own keeps it).

## 7. M17

An M17 gateway reads the destination of a transmission as a command: `ECHO`, `INFO`, `UNLINK`, or a reflector's name
with its module (`M17-USA A`). M17's Link has the rows every mode has: Status (`INFO`, its value the reflector asked,
`USA A?`), Directory, Type a reflector, Disconnect (`UNLINK`) and Parrot (`ECHO`), then Destination and Call everyone.
Status, a link and Disconnect go out as a 0.36 s transmission of the radio's own; Parrot, Destination and Call
everyone only set the destination for PTT. The gateway answers by voice, so the radio only knows the command went
out.

The Directory is the M17 list, a network definition of kind `m17` the loader writes (section 4), one for every M17
channel and never a channel's network. Its entries are `M17-XXX A` reflectors, numbered by the three characters in
base 36 times 100 plus the module. It has favorites like any network; without a list, holding OK on Status or Type a
reflector keeps the reflector shown as a favorite, and the first one writes the M17 definition (refused when no
definition record is free). Quick 8 is the destination; OK on a Recent caller and holding 8 make the caller the
destination.

## 8. What is unconfirmed

| Item | State |
|---|---|
| Any of it on a radio or on the air | Not done |
| DMR command numbers (4000, 5000, 9990) | From how common gateways behave |
| P25 and NXDN 9999 to unlink and 10 for the parrot | Named so in a WPSD hotspot's own lists; not tried |
| D-STAR `I`, `U`, `L` | From memory of the common gateway software |
| Wires-X messages | Reverse engineered by others; host tested against a simulated node only |
| The default talkgroup typed on the radio | Checked against the prefix's width, not against the directory |
| The Pi-Star import | Tried on made-up DMRGateway files only; Pi-Star's own files differ by version |

### 8.1 Faults the verifier found on its first run (2026-11-28), all fixed

| Fault | Now |
|---|---|
| A talkgroup too long for the prefix's width was shown while PTT called the contact, unprefixed | Never shown as in use: the contact's talkgroup takes its place, with the prefix. The editor refuses one when typed, and the loader refuses a network number the prefix can't send |
| A picked talkgroup outlived its channel when the next one was the VFO or not DMR | Any other channel and the VFO end it |
| P25 and NXDN command numbers got the binding's prefix | Sent as they are |
| A dialed definition was offered to a P25 or NXDN channel | Not offered, and tile 9 is not Link on such a binding |
| Saving an untouched channel removed a stored binding that did not fit its mode | The row says None and the record is left alone unless a network is picked |
| A binding write could be dropped while another was pending | The rows stay marked as changed and the next save writes it |

The loader also refuses a key it does not know, so a misspelled `modes` is an error.

## 9. Not built

- FM channels on a network (EchoLink, AllStar, IRLP by DTMF): a to-do, nothing designed
  ([network-link-spec.md](network-link-spec.md) section 13).
- Editing definitions or loading directories on the radio.
- Scanning across a network's talkgroups.

## 10. Checking this page against the code

The `network-logic-verifier` agent (`.claude/agents/network-logic-verifier.md`) reads this page and the
specifications, works out what the firmware should do, and tests that against the built code with its own probes.
Run it after any change to the patches that touch networks, the channel editor or the loader.
