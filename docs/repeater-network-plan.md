# Repeaters on a network: analysis

An idea from the owner, 2026-11-25: store a repeater once, say which network it is on, and choose the talkgroup or
reflector from that network's list, instead of one codeplug channel per repeater and talkgroup.

**Specification:** [network-link-spec.md](network-link-spec.md), 2026-11-25, is the document to build from. This
page is the record of how its decisions were reached and of the research on lists.

**Status:** analysis, with the owner's first answers in section 9. Nothing is designed in detail and no code is written. Item 45 in
[mode-gaps.md](mode-gaps.md). It would absorb most of [reflector-control-plan.md](reflector-control-plan.md)
(section 6).

## 1. The problem, as understood

DMR codeplugs come from commercial radio, where a channel is a frequency with one fixed talkgroup, and the fleet's
talkgroups are few and never change.

Amateur networks are used differently:

| Commercial system | Amateur network (BrandMeister, TGIF) |
|---|---|
| A few talkgroups, fixed per site | Any of the network's talkgroups can be used on any of its repeaters |
| The codeplug is written once by a technician | The owner adds a repeater while traveling |
| Channel = frequency + talkgroup is the right unit | Repeater and talkgroup are independent choices |

The result in a normal codeplug: for R repeaters and T talkgroups, R x T channels that differ only in the
talkgroup, zones full of near-duplicates, and adding one repeater means adding T channels.

What the owner wants:

1. Add a repeater with its radio parameters only (frequencies, color code, slot) and its network.
2. Pick the talkgroup from the network's list, by name.
3. Keep the classic form for networks that really are static (the example given: Western States DMR).
4. The same idea for D-STAR: a D-STAR repeater knows that reflectors, with friendly names, are what is chosen on
   it.

Fusion is the comparison: with Wires-X the node supplies the room list, so the radio needs no list at all. DMR and
D-STAR have no such query, so the list has to be in the radio.

## 2. What the firmware already does toward this

More than the codeplug's shape suggests. Checked in the built tree.

| Capability | State today |
|---|---|
| Change the talkgroup without changing channel | Yes. Hold **#** or Quick tile 8 (Talk to) opens the talk target picker; a target can be temporary, or written to the channel |
| Dial any talkgroup or ID by number | Yes (the fork's DMR dial screen) |
| Hear talkgroups other than the channel's own | The channel's RX group list; Digital monitor hears everything on the slot |
| Names for IDs that are not contacts | The RadioID database in the data flash (16 MB), for people |
| A channel that belongs to a "system" | The channel tag has a System field; system records exist for Tier III and P25 trunking |
| Call targets with a name and a text address | The codeplug format defines "Targets" for exactly this ("a call sign, a reflector or gateway name"), with a 16-character name. No mode uses them yet |
| Lists of such targets | "Target lists" are defined too, unused |

So the radio can already work a repeater with any talkgroup. What is missing is the model that makes it natural:

| Missing | Effect |
|---|---|
| A channel cannot say "I am on BrandMeister" | The picker offers the channel's RX group list and contacts, not a network's talkgroups |
| No talkgroup directory | Talkgroup names exist only as contacts, at most 1,024, shared with people |
| The picked talkgroup is not also listened to | A temporary target outside the RX group list is transmitted to but, without Digital monitor, replies are not heard. To be confirmed in the code |
| Nothing remembers the choice per repeater or per network | |
| D-STAR has no targets at all | Routing is three typed fields per channel |

## 3. The model proposed

Three things, each stored once.

| Thing | Holds | Examples |
|---|---|---|
| **Network** | A name, its type, how targets are addressed, the commands it understands (connect, disconnect, status), and a directory | BrandMeister, TGIF, DMR+, an XLX reflector, "D-STAR reflectors", "M17 reflectors" |
| **Directory** | The network's targets: a number or address, and a name | "91 Worldwide", "3100 USA"; "REF055 C Los Angeles ARC" |
| **Repeater** (a channel) | Radio parameters, and the network it is on | Frequencies, color code, slot; D-STAR's RPT1 and RPT2 |

Using it:

1. The channel knob picks the repeater.
2. One key opens the network's directory, favorites first; picking an entry makes it the destination and, where
   the network needs it, sends the connect command.
3. Home shows the repeater and the destination by name.

A classic channel (no network) keeps working as now, so a static system is programmed as before, and both kinds can
sit in one zone.

By mode:

| Mode | The directory lists | Picking an entry |
|---|---|---|
| DMR, talkgroup networks (BrandMeister, TGIF) | Talkgroups | Talk on it; PTT keys it up on the repeater |
| DMR, reflector networks (DMR+, XLX) | Reflectors or modules | Sends the connect command; talk on the network's talk group |
| D-STAR | Reflectors with modules | Sends the link command; talk with `CQCQCQ` |
| M17 | Reflectors | Sends the link command |
| YSF | Favorites only; the node supplies the rest | Wires-X connect |

## 4. Does it have to break the codeplug format?

Probably not, which is better than expected.

The open-firmware format this firmware uses keeps a plain FM or DMR record per channel and puts everything else in
keyed records beside it (`build/current/docs/spec/channel-modes.md`). That layer already defines, and reserves key
ranges for, the three things section 3 needs:

| Needed | Already in the format |
|---|---|
| A channel that refers to a network | The channel tag's System field |
| A network record | System records, typed; a new system type "network" can be registered |
| Named targets and lists of them | Targets and target lists |

So a first version can be **additive**: old codeplugs load unchanged, a codeplug with networks still shows its
repeaters as ordinary channels to software that does not know networks, and nothing existing is renumbered.

Where it would still break or strain:

| Point | Why |
|---|---|
| The editor | The web editor has no idea of networks or directories. Without it, everything is typed on the radio. The owner already expects to bring the editor project in |
| Directory size | The keyed area is one flash sector. A full BrandMeister list (well over a thousand talkgroups; not counted here) will not fit. A large directory belongs in the data flash, beside the RadioID database |
| Other programming software | qdmr and the stock CPS would not see or preserve the new records. To be checked |
| Zone sharing between radios | It does not carry targets yet; a shared repeater would arrive without its network |

A deliberately breaking format (a new codeplug layout built around repeaters and networks) would be cleaner but
costs the compatibility above and a rewrite of every reader. Recommendation: start additive, and break only if the
additive form proves too awkward.

## 5. What is hard

| Issue | Detail |
|---|---|
| Listening follows talking | Picking a talkgroup must also make the radio hear it. Today those are two lists |
| Timeslot | On BrandMeister a repeater's owner sets which talkgroups are static on which slot; a user-activated talkgroup comes up on the slot it was keyed on. The slot may belong to the repeater, to the pair repeater and talkgroup, or be a quick toggle |
| Where the choice lives | Per repeater (each remembers its own talkgroup) or per network (the choice follows across repeaters). Different habits |
| Scan and dual watch | They work on channels. A repeater with a changing talkgroup is still one channel, which is simpler than today, but "scan my favorite talkgroups" has no meaning without Digital monitor |
| Hotspots that carry several networks | A Pi-Star hotspot can route BrandMeister, TGIF and XLX at once by number prefix. That is one repeater on several networks |
| Keeping directories current | Networks add talkgroups. The list needs a source and a way to reload it |
| Favorites | A directory of a thousand entries needs a short personal list on top |

## 6. How it fits the reflector plan

[reflector-control-plan.md](reflector-control-plan.md) put two things in places this idea improves:

| There | Here |
|---|---|
| A "Link system" profile set on each DMR channel | A property of the network, set once |
| One flat list of 32 named reflectors, tagged by mode | Each network's directory |
| The Link screen | Becomes the directory picker plus the network's commands; the same screen for every mode |

The rules of that plan stay: the radio sends commands by itself, PTT always talks, Home shows names, and it never
claims a link it has not seen confirmed. If this idea goes ahead, the reflector plan's phase 1 should be built on
networks from the start, not on the flat list.

## 7. Cost, roughly

Before any design, for scale only.

| Part | Size of the work |
|---|---|
| Network records, targets and the picker, with a small directory typed on the radio | Medium. Comparable to the reflector plan's phases 1 to 3 |
| Listening follows talking; slot handling | Small to medium, in the radio core, where care is needed |
| A large directory in the data flash, with search | Medium. The RadioID database code is the model |
| The editor: networks, directories, import from the networks' published lists | Large, and in another project |

RAM is not the constraint (10 KB free); a directory is read from flash as it is shown.

## 8. Questions for the owner

Understanding:

1. **Is this the idea?** A repeater is stored once with its network; talkgroups and reflectors come from the
   network's directory; classic channels remain for static systems.
2. **Other modes:** should P25 and NXDN reflectors reached through a hotspot (they are talkgroup numbers too) be
   networks as well, or only DMR, D-STAR, M17 and YSF?

Behavior:

3. **Where does the chosen talkgroup live?** Each repeater remembers its own, or the choice follows across every
   repeater of the network.
4. **What should be heard?** Only the chosen talkgroup; the chosen one plus favorites; or everything on the slot.
5. **Timeslot:** a property of the repeater, of the talkgroup on that repeater, or a toggle on Home?
6. **Zones:** still the way repeaters are grouped (a zone per region or trip), with the knob moving between
   repeaters?
7. **A hotspot with several networks:** one repeater entry with several networks, or one entry per network?

Data:

8. **How big a directory?** The whole network list with search, or a curated list of some tens?
9. **Where do the lists come from?** Downloaded by the editor from the networks' published lists, loaded from a
   file, typed on the radio, or all three?
10. **Favorites:** a personal short list per network, shown first?

Compatibility:

11. **Is additive acceptable** (old codeplugs and other software keep working, the new records ride beside them),
    or is a clean break preferred even so?
12. **Which editor project** is to be brought in: the fork author's web editor
    (`donttellmeimcute/dm32-web-cps-flasher`), or another? Its license and whether changes can go back to its author
    matter for how the work is kept.

## 9. The owner's answers (2026-11-25)

| # | Question | Answer | What it means for the design |
|---|---|---|---|
| 3 | Where the chosen talkgroup lives | It is current state, not stored data. Wanted: a toggle between keeping the current talkgroup when the repeater changes, and going to the new repeater's default talkgroup | A repeater has a default talkgroup (often its always-on one). A setting, "On changing repeater: keep talkgroup / use the repeater's default". Nothing is written to the codeplug by picking |
| 4 | What is heard | Everything on the slot. An amateur needs to know what traffic is there before keying up | A network repeater listens to the whole slot, with no RX group list. Each call shows its talkgroup by name from the directory |
| 4b | Jump to the talkgroup heard | Believed to exist already | It does: the assignable key function "Call back", and the reply window after a call. Both are temporary (see "The key that exists") |
| 8 | Directory size | Handled like the RadioID list and the BrandMeister talkgroup list, but much smaller than the contact list | A downloaded file in the data flash, per network, with search. Not typed contacts |
| 9 | Where lists come from | Downloaded, as the BrandMeister talkgroups and the RadioID list are | The editor fetches each network's published list and writes it to the radio. Reflector lists (D-STAR, XLX) the same way where a published list exists |
| 5 | Timeslot | A toggle | One key on Home or in Quick flips slot 1 and 2 on the current repeater. The case described: traffic heard on slot 1, flip to slot 2, see that it is free, pick a talkgroup and talk |
| 7 | A hotspot with several networks | Not decided. Leaning to one repeater (it is one RF endpoint) with a menu to change network, defaulting to its first; separate entries per network would also be clear. To be tried | Design for a repeater that lists one or more networks, the first being the default, and a "Network" row in the picker. Then one entry per network is also possible by making several repeaters with one network each. Both can be tried without a format change |
| 11 | Additive or a break | Additive as far as possible | Section 4's approach |
| 12 | The editor | The fork's, from its GitHub repository if needed | See below |

Questions 2, 6 and 10 were answered in the second round, below.

### The editor

The editor's source is already in the firmware tree: `build/current/site` is RadioFoundry's web site with its
codeplug editor, and the fork changes it with patches of the same series (the MDC-1200 and D-STAR editor patches).
The fork's `dm32-web-cps-flasher` repository (it exists; seen 2026-11-25) is the published site. So editor work
for networks can be a patch here beside the firmware's, built and tested with it, with no second project to bring
in at first.

### What the answers change

- **Listening** is settled and simple: the whole slot, always, on a network repeater. The "listening must follow
  talking" problem of section 5 goes away.
- **The codeplug stores little:** per repeater, its networks and its default talkgroup. The talkgroup in use and
  the slot in use are state, kept across power-off as other radio state is.
- **Home needs three facts at a glance:** the slot being listened to, the talkgroup PTT will use, and, during a
  call, the talkgroup heard, each by name.
- **Courtesy check before keying:** since a user-activated talkgroup takes the slot for everyone on the repeater,
  the radio could warn when PTT would start a new talkgroup while another is active on that slot. An option, to be
  decided.

### Second round of answers (2026-11-25)

| # | Question | Answer | Design |
|---|---|---|---|
| A | The slot toggle's key | An assignable key function | The firmware already has assignable keys (Settings > Keys, `core/input/keyassign.h`). Add a function "Timeslot: the other slot". It also stays on Quick tile 2 |
| B | Make the heard talkgroup current | Keep today's behavior, which is temporary. A lasting version is noted as a possible later change | No change now. See "The key that exists" below |
| C | Keeping the talkgroup across networks | Never. Changing to a repeater marked with a different network goes to that entry's default talkgroup, so a BrandMeister talkgroup is never keyed on a TGIF repeater | "Keep talkgroup" applies only between repeaters of the same network. A repeater on a network must have a default talkgroup in the codeplug |
| D | Favorites | A short list per network, shown first | As assumed |
| E | P25 and NXDN through a hotspot | Yes. They have their own talkgroups, as TGIF and BrandMeister do, and need their own talkgroup files | Networks and directories are not a DMR feature: one model for DMR, P25, NXDN, D-STAR, M17 and YSF, with a directory file per network |
| F | A warning before keying a new talkgroup | Not for now | None |
| 6 | Zones | Kept as they are | A zone is a set of repeaters and classic channels; the knob moves between them |

### The key that exists

The owner remembered a key that switches to the talkgroup being heard. It exists: the assignable function "Call
back" (`KEYFN_CALL_BACK`: "talk to the last call heard: its talkgroup, or its caller for a private call"), besides
the reply window in which PTT answers a call just played. It sets a temporary talk target, which lasts until the
channel changes or Back is pressed on Home. That is the behavior to keep.

Possible later change, not planned: make it lasting on a network repeater, so the adopted talkgroup becomes the
repeater's current one until another is picked.

### Rules when the repeater changes

| From | To | Talkgroup after the change |
|---|---|---|
| A repeater on network N | Another on N, setting "keep talkgroup" | The current one, unchanged |
| A repeater on network N | Another on N, setting "use the repeater's default" | The new repeater's default |
| A repeater on network N | A repeater on another network | Always the new repeater's default |
| Anything | A classic channel | The channel's own talkgroup, as today |

On a repeater that lists several networks (a hotspot), changing the network in the picker follows the third row:
the default of that network on that repeater.

## 10. Third round of answers, and the lists (2026-11-25)

| # | Question | Answer | Design |
|---|---|---|---|
| G | The default talkgroup | One per repeater entry: the repeater's own, such as its local talkgroup. The entry also names its network, so the right list is read | A repeater entry holds its network and its default talkgroup. An entry that lists several networks (a hotspot, if that way is chosen) needs a default for each; the first network's default is the entry's |
| H | Lists for P25 and NXDN | Take them from where MMDVM hotspots take theirs: they download the same lists | Section 10.2 |
| I | Order of building | The network model first, the reflector screen on top of it | [reflector-control-plan.md](reflector-control-plan.md) phase 1 is rebuilt on networks; its flat list of 32 and its per-channel DMR profile are dropped |

### 10.1 Talkgroups and reflectors are different things

The owner's instruction: do not confuse them. Both are directory entries, of two kinds.

| | Talkgroup | Reflector |
|---|---|---|
| What it is | A number carried in each call | A server the node is connected to, usually one at a time |
| Choosing it | Talk to it; the network routes the call | A command connects the node; talking then uses a fixed destination |
| State | None on the radio's side beyond "PTT calls this" | The node is linked or not, and the radio may not be able to confirm it |
| Has parts | No | Often modules (A-Z) or rooms, each with its own use |
| Networks | BrandMeister, TGIF, FreeDMR; P25 and NXDN networks through a hotspot | D-STAR REF, XRF, DCS; XLX; DMR+; YSF and FCS rooms; M17 |

So a directory is typed by its network: a talkgroup directory or a reflector directory, never mixed. The picker
looks the same, and what OK does differs (talk, or connect then talk).

A reflector entry needs more than a name:

| Field | Example | Why |
|---|---|---|
| Reflector | `REF055`, `XLX307` | |
| Name of the reflector or its group | "Los Angeles ARC", "Austin ARC" | The owner's main request |
| Modules, each with a description | C "main", E "echo" | Modules have specific uses; one is often an echo or parrot. The radio's Echo row can then use the reflector's own |
| How this node reaches it | D-STAR: as `REF`, `XRF` or `DCS` | The same XLX reflector is linked as `DCS208C` or `XRF208C`, not `XLX208C` (F4FXL) |

Module descriptions are per reflector and set by each reflector's operator. Whether any published list carries
them, or only the reflector's own dashboard does, is not known yet.

### 10.2 Where the lists come from

To be collected. What was found on 2026-11-25, with how sure each is. Only F4FXL's article was read; two pages of
W0CHP (the WPSD author) refused an automated reader, and the dstarinfo address the owner gave has a certificate
fault.

| List | Source named | Basis |
|---|---|---|
| RadioID users | `https://radioid.net/static/user.csv` | Already used by this tree's editor (`site/static/js/codeplug/sources/radioid.js`) |
| BrandMeister talkgroups | BrandMeister's API, `https://api.brandmeister.network/v2/` (documented at `/docs/`); most calls need a user key, to be checked for the talkgroup list | BrandMeister's wiki, by search |
| TGIF talkgroups | TGIF's own API; address not found | W0CHP's list page says it pulls from each provider's API |
| D-STAR REF | `http://www.dstarinfo.com/reflectors.aspx` (the owner gave `www2.`) | F4FXL |
| D-STAR XRF | `http://xrefl.net/` | F4FXL |
| D-STAR DCS | `http://xreflector.net/` | F4FXL |
| XLX | No directory named by F4FXL. Each reflector has a dashboard of its own | To be found |
| P25, NXDN, YSF, FCS, M17, DMR+ | The host files a Pi-Star or WPSD hotspot downloads nightly into `/usr/local/etc` by its `HostFilesUpdate.sh`; that script names every source | Pi-Star forum and blog, by search. The file names and addresses were not read |
| All of the above in one place | W0CHP's "Digital Radio Lists" (`https://w0chp.radio/digital-radio-lists`), pulled hourly from each provider | By search; the page was not read |

Next steps for this part, none done:

1. Read `HostFilesUpdate.sh` from Pi-Star's and WPSD's public sources: it is the authoritative list of what a
   hotspot downloads and from where. The owner's own hotspot has the files in `/usr/local/etc`, which shows their
   exact form.
2. For each source: the fields it has, its size, how often it changes, and its terms of use. Some lists are a
   person's or a club's work, and bulk download by an editor may need permission or a key.
3. Decide what the editor does when a source is down or changes form: a hotspot's host files fail quietly, and a
   codeplug should not.
4. Find where module descriptions can come from, if anywhere.

### 10.3 Sizes, to check

| Directory | Expected | Basis |
|---|---|---|
| BrandMeister talkgroups | Over a thousand | Not counted |
| TGIF talkgroups | Some thousands | Not counted |
| D-STAR, XLX, YSF, M17 reflectors | Hundreds each | Not counted |
| With a 16-character name and a number | About 24 bytes an entry | |

All of them together are small beside the RadioID database and the 16 MB data flash that holds it, as the owner
expected. They do not fit the codeplug's keyed area, so the directories go in the data flash and the codeplug holds
the networks, each repeater's network and default, and the favorites.

## 11. The lists: working notes (not final)

The owner asked for the final list of sources to be documented once it is worked out. These are the findings so
far, kept so they are not lost.

Read on 2026-11-25: Pi-Star's public update script (`HostFilesUpdate.sh`), the 16 lists it downloads from
`pistar.uk/downloads`, and the XLX reflector list at `xlxapi.rlx.lu`. WPSD's own lists (which include
`TGList_Quadnet`) were not readable by an automated reader.

### 11.1 Three kinds of file on a hotspot

| Kind | Example | Holds | Does the radio need it? |
|---|---|---|---|
| Host files | `DCS_Hosts.txt`, `XLXHosts.txt`, `P25_Hosts.txt`, `DMR_Hosts.txt` | Server addresses, so the hotspot can connect | No. Only the identifiers in them |
| Talkgroup lists | `TGList_BM.txt`, `TGList_TGIF.txt` | A number and a name | Yes: this is the directory |
| Descriptions of reflectors and modules | none | | Yes, and no hotspot file has them |

### 11.2 Why QuadNet looks like two things

It is a community that appears in several places, each in a different list:

| Where | What it is there |
|---|---|
| `DMR_Hosts.txt`: `HB_US_Quadnet_1_GA` and four more | A DMR **network** a hotspot can connect to, with its own talkgroup numbers (WPSD's `TGList_Quadnet`) |
| The XLX list: `XLX757`, "QuadNet Multiprotocol Reflector" | A **reflector** |
| BrandMeister's list: 31012 "QuadNet" | A **talkgroup** on BrandMeister |
| TGIF's list: 320 "QuadNet Array" | A **talkgroup** on TGIF |

The same is true of many clubs. It stops being confusing once every entry belongs to exactly one network's
directory: the network a repeater is on decides which list is read, and "QuadNet" is simply an entry in several.
A number means nothing without its network; 320 is QuadNet on TGIF and something else on BrandMeister.

**Decided (the owner, 2026-11-25):** QuadNet is not offered as a network of its own. People reach it through its
reflector, and each system has its own way in, so it stays an entry in the other networks' directories (the
BrandMeister and TGIF talkgroups, XLX757). The first row of the table, and `TGList_QuadNet.txt`, are not used.
TGIF itself works like BrandMeister; the prefix on the owner's hotspot exists only to run both at once.

### 11.3 What each list has

| Network | Entries | Name quality | Source the list cites |
|---|---|---|---|
| BrandMeister talkgroups | 1,850 | Good: a name each, up to 37 characters ("USA-BRIDGE", "BAYNET") | BrandMeister's API, `/v2/talkgroup` |
| TGIF talkgroups | 3,302 | Good: a name each, some long (86 characters) | Not stated |
| YSF rooms | 1,722 | Good: a name and a description each | DVRef |
| FCS rooms | 3,001 | Good | xreflector.net |
| P25 reflectors | 487 | Poor: 453 are only "P25-REF-n" | G4KLX's host file; DVRef |
| NXDN reflectors | 440 | Poor, the same | G4KLX's host file; DVRef |
| M17 reflectors | 160 | Identifier only | DVRef |
| D-STAR REF, XRF, DCS | about 1,490, 910, 1,810 | None: identifier and address | DNS of dstargateway.org and xreflector.net, xrefl.net, the XLX list |
| XLX reflectors | 907 | Mixed: a country each, and a free-text comment on 899. Some are useful ("Powell Wyoming Multimode Reflector A-Z. Module A Transcoder DMR-DStar TG 31012"), some are filler, 22 are not in Latin letters, the longest is 156 characters | `http://xlxapi.rlx.lu/api.php?do=GetReflectorList` |
| Module descriptions | | None anywhere central. Sometimes inside an XLX comment | Each reflector's own dashboard |

Notes:

- **P25 and NXDN "talkgroups" are reflectors.** On a hotspot the number keyed selects the reflector; 9999 unlinks
  and 10 is the parrot. So they belong with reflectors in the sense of section 10.1 (a connection that persists),
  though they are picked like talkgroups.
- **BrandMeister's list has two reflector entries** (4000 "DISCONNECT" and one other), marked by a flag column. The
  rest are talkgroups.
- **DVRef** (`dvref.com`) is the upstream for the P25, NXDN, YSF and M17 lists and has a use policy
  (`dvref.com/aup/`). It refused an automated reader, deliberately, so neither its data nor its policy was read. It
  may hold the descriptions the Pi-Star copies lack. Its policy has to be read by a person before it is used.
- **A way to get descriptions for D-STAR's XRF and DCS entries:** the XRF and DCS host lists take addresses from the
  XLX list, so an XRF or DCS entry with the same address as an XLX reflector is that reflector, and can take its
  country and comment. Matching by address is safer than by number, since numbers were reused between families.
  Not tried yet.
- **REF reflectors** (the US Trust system) are described only at dstarinfo.com, which could not be read.

### 11.3a The owner's hotspot (WPSD), read 2026-11-25

Read over SSH from `/usr/local/etc`, read-only. WPSD's lists are richer than Pi-Star's and are the better model.
They are generated by W0CHP's "WPSD Hostfile Processor" and name DVRef as the source of the reflector data, under
DVRef's use policy.

Talkgroup lists, one per DMR network:

| File | Entries | Network |
|---|---|---|
| `TGList_BM.txt` | 1,849 | BrandMeister |
| `TGList_TGIF.txt` | 3,301 | TGIF |
| `TGList_QuadNet.txt` | 1,096 | QuadNet |
| `TGList_AmComm.txt` | about 1,135 | AmComm |
| `TGList_FreeDMR.txt` | 817 | FreeDMR |
| `TGList_ADN.txt` | about 808 | ADN |
| `TGList_SystemX.txt` | 439 | SystemX (the FreeSTAR network) |
| `TGList_DMRp.txt`, `DMRp_Refls.txt` | about 271, 390 | DMR+ talkgroups, and DMR+ reflectors (4000 "No Link", 4001 "Germany", ...) |
| `TGList_FreeStarIPSC.txt`, `TGList_VKDMR_IPSC3.txt` | about 40, 26 | Smaller networks |
| `TGList_P25.txt`, `TGList_NXDN.txt`, `TGList_YSF.txt` | 484, about 446, about 4,720 | Reflectors of those modes, listed as numbers |

Findings:

- **"System X" is a network of that name**, SystemX, with its own list. The reflector plan assumed XLX: wrong.
  Its list has the control entries: 9 "Dial-A-TG", 4000 "Disconnect", 5000 "Status-Private Call Only", 9990
  "PARROT". So on SystemX a talkgroup is dialed, talk is on TG 9, 4000 disconnects and 5000 reports status: the
  reflector-like behavior the owner described, on a talkgroup network. How a talkgroup is dialed (which call, to
  which number) is to be confirmed with the owner.
- **Prefixes.** In these lists every network but BrandMeister has a one-digit prefix on a 7-digit number: SystemX
  4 (`4000091` is its TG 91), TGIF 5, and QuadNet, ADN, DMR+ and FreeDMR 8. That is how one hotspot carries several
  networks: the radio keys the prefixed number and the hotspot routes by prefix and strips it. The `-NoPrefix`
  files are the same lists for a hotspot on one network. For the plan: a network on a repeater needs an optional
  **prefix**, set where the repeater's networks are listed, so the directory stays the network's own numbers and
  the radio adds the prefix on that hotspot only. This also bears on the question of one hotspot entry or several.
- **Reflector data with names**, in JSON beside the plain host files:

| File | Entries | With a name | Other fields |
|---|---|---|---|
| `YSFHosts.json` | 1,717 | all | description (1,647), sponsor, country, web address |
| `P25Hosts.json` | 482 | 438 | sponsor, country, web address. Pi-Star's copy had names for 34 |
| `NXDNHosts.json` | 437 | 387 | sponsor, country, web address |
| `M17Hosts.json` | 209 | 190 | sponsor, country, web address, **the list of modules** (199), a description (31) |
| `DStar_Hosts.json` | 3,644 | none | type (REF, XRF, DCS), address only |

- **D-STAR remains the gap.** No file on the hotspot describes a D-STAR reflector. The page the owner gave
  (dstarinfo.com, "Reflectors") is the kind of source needed, for the REF family; it builds its table in the
  browser, so a plain download shows nothing, and it has a "Downloads" section with repeater lists for Icom radios
  that may be a better way in. `xrefl.net` (XRF) now leads to a parked page; `xreflector.net` (DCS) is a framed
  site, not read further. To find: a list like dstarinfo's for XRF and DCS, and for XLX beyond the comment field
  of 11.3.
- **Module descriptions:** M17's list names which modules exist, not what each is for. Still nowhere central.

### 11.3b P25 and NXDN, as understood

The owner's reading is right: a hybrid.

| Like BrandMeister | Like a reflector |
|---|---|
| The radio just keys a talkgroup number; there is no separate connect command | Each number is one reflector. The hotspot's gateway links to it, one at a time |
| Picked from a numbered list with names | The link stays after the call: 9999 disconnects, 10 is the parrot, and a hotspot may return to a start-up reflector after a time |

The numbers 9999 and 10 are in the lists read. The linking behavior is from memory of G4KLX's gateways, not checked
on the hotspot. For the model: P25 and NXDN directories are reflector directories whose "connect" is simply talking
to the number, and the Link screen's Disconnect and Echo rows are the calls to 9999 and 10.

### 11.3c The prefix: decided 2026-11-25

The owner's decision: a prefix is an **optional setting on a repeater entry's network**, for hotspots. A real
repeater belongs to one network and uses none.

| | A repeater on one network | A hotspot carrying several |
|---|---|---|
| Networks listed on the entry | One | One or more |
| Prefix | Empty | Optional, one per network listed, as the hotspot's owner set it up |
| What the directory shows | The network's own numbers and names | The same: TG 91 is shown as 91 |
| What the radio transmits | The number as it is | The prefix and the number, padded as the hotspot expects (SystemX 91 as `4000091`) |
| What the radio shows for a call heard | The number looked up in the network's directory | The prefix taken off first, then looked up; a call with another network's prefix is shown under that network |

Rules:

1. The prefix belongs to the pair repeater and network, never to the network or its directory: the same TGIF
   directory serves a TGIF repeater (no prefix) and a hotspot (prefix 5).
2. Empty is the default, and an entry without a prefix behaves exactly as a plain repeater.
3. The form is the hotspot's, not fixed by the radio: a digit and a width. WPSD's lists use one digit ahead of a
   six-digit number. To be confirmed that this covers Pi-Star and other set-ups.
4. Control numbers go through the same rule: SystemX's Disconnect is 4000 in its directory and `4004000` on the
   hotspot.
5. With prefixes, a hotspot fits one entry with a network menu: the radio can tell from the prefix of a call heard
   which network it came from. Several entries, one per network, still work, each with its own prefix.

To check when designing: private calls and IDs (does the hotspot prefix those too?), and whether hearing "the
whole slot" should show calls of every network on the hotspot or only the one selected.

### 11.3d Where the repeater's new fields go (checked 2026-11-25)

No change of layout is needed: every field has a place in records the format already defines
(`build/current/docs/spec/channel-modes.md` 2 and 7, `codeplug-settings.md`). What is added is two registry
numbers, a new channel kind and a new system type.

| Information | Where it goes | New? |
|---|---|---|
| Frequencies, color code, slot, power | The channel's ordinary DMR record | No |
| The default talkgroup | The ordinary record's contact, as today; or a number in the tag, so it need not be a contact | No, or a tag field |
| "This repeater is on a network" | The channel's tag: its System byte names the network record | The tag exists; a kind number for "repeater on a network" is registered |
| The prefix | The tag's parameter block, which each kind lays out for itself and grows by appending | A field in a new kind's block |
| Further networks of a hotspot, each with its prefix and default | The same parameter block, as a short list | The same |
| The network: name, type, command numbers, which directory | A system record (16-character name, then the type's own block) | The record exists; a system type "network" is registered |
| Favorites | Targets and target lists, or a block in the network record | Defined, unused so far |
| The directory itself | The data flash, beside the RadioID database. Not in the codeplug area | New, outside the codeplug |

Compatibility that comes with it:

- A tag can say the ordinary record "stands on its own". Then software that knows nothing of networks (an older
  firmware, another programming tool) sees a normal DMR channel on the repeater's frequency with its default
  talkgroup, and can use it as a classic channel.
- Writers keep keys they do not know, byte for byte, so this firmware's editor and the radio do not lose the new
  records. Other tools (qdmr, the stock CPS) are not covered by that rule and may drop them; to be checked.
- If another tool renames or rewrites the channel, its tag goes stale and the channel becomes a plain one, never a
  mix.

The limit is room, not layout. All keyed records share one 4 KB sector: tags of every tagged channel (P25, NXDN,
YSF, M17 and D-STAR channels have them too), system records, and settings.

| Record | Size, roughly |
|---|---|
| A repeater's tag: header, prefix, default talkgroup | 12 to 16 bytes with its key |
| Each further network on a hotspot entry | 6 to 8 bytes |
| A network record | 40 to 60 bytes |

So some tens of repeaters and a handful of networks fit easily; a codeplug with a few hundred network repeaters
would fill the sector. The format already reserves a way to continue into further sectors
(`codeplug-settings.md` 2.4), described as planned; whether the code has it is to be checked before relying on it.
How full the sector is in a real codeplug has not been measured.

### 11.3e A network definition per list (the owner's proposal, 2026-11-25)

Every talkgroup or reflector list gets a small **network definition** that travels with it. A repeater or hotspot
entry then needs only two things: which network (by name), and optionally a prefix. No network is special in the
firmware; AmComm, FreeDMR or a network that appears next year is a definition and a list, nothing more.

| Field of the definition | Meaning | BrandMeister | TGIF | SystemX | FreeDMR | DMR+ | XLX on a hotspot |
|---|---|---|---|---|---|---|---|
| Name | What the user picks on the repeater entry | BrandMeister | TGIF | SystemX | FreeDMR | DMR+ | XLX |
| List | The directory file | `TGList_BM` | `TGList_TGIF` | `TGList_SystemX` | `TGList_FreeDMR` | `DMRp_Refls` | the XLX list |
| Kind | Talkgroups or reflectors | TG | TG | TG | TG | reflectors | reflectors with modules |
| Selecting | **Direct**: PTT uses the chosen number. **Dialed**: the radio calls the number, then PTT uses the gateway talkgroup | direct | direct | dialed | direct or dialed | dialed | dialed |
| Connect call | Private or group, when dialed | | | to confirm | private | to confirm | private (memory) |
| Gateway talkgroup | Where you talk after dialing | | | 9 | 9, slot 2 | 9 | 6 |
| Disconnect | Number and call type | 4000 | none known | 4000 | 4000, private | 4000 | 64000 |
| Status | Number and call type | | | 5000, private | 5000, private | 5000 | 65000 |
| Echo | Number | 9990 | | 9990 | 9990 | | |
| Module base | For reflectors with modules: A is this number plus 1 | | | | | | 64000 |

An empty field means the Link screen does not show that row. A network with nothing but a name and a list (TGIF,
and AmComm until its commands are known) is simply a talkgroup directory.

**The prefix applies to every number the definition holds, not only to talkgroups.** The owner's hotspot shows it:
with SystemX on prefix 4, its list has `4000009` Dial-A-TG, `4004000` Disconnect, `4005000` Status and `4009990`
PARROT. So the radio forms each number as prefix, then the number padded to six digits, for the talk target, the
gateway talkgroup and the commands alike. On a real repeater there is no prefix and the numbers go out as they are.

**AmComm:** no special treatment. It looks aimed at linking Fusion to DMR and at hotspot users. It gets a
definition like any other; its command fields stay empty until someone confirms them.

Where a definition is kept:

| Place | Holds | Why |
|---|---|---|
| The editor | A catalog of ready definitions, one per known list, and a form to make or change one | New networks need no firmware change |
| The codeplug | Only the definitions the user's repeater entries refer to: a system record each (name, flags, the numbers above), about 40 bytes | Fits the existing keyed area (11.3d) |
| The firmware | The meaning of the fields; no network names | Nothing to maintain per network |

**Networks with both ways in (FreeDMR): decided by the owner, 2026-11-25.** Two entries in the codeplug for the
same repeater or hotspot:

| Entry | Slot | Network definition | What it gives |
|---|---|---|---|
| "FreeDMR TS1" | 1 | FreeDMR (direct) | Plain talkgroups: pick one from the directory and key up |
| "FreeDMR TS2" | 2 | FreeDMR Dial-a-TG (dialed, gateway TG 9) | The Link screen: connect, disconnect 4000, status 5000, echo 9990 |

Both definitions read the same list, so the directory is stored once. The doubling is two repeater entries where a
traditional codeplug has one channel per talkgroup per slot. What follows from it:

- The definition needs no "gateway slot" field: the slot is the repeater entry's.
- **Slot lock (decided 2026-11-25):** the definition has a "slot locked" setting. When it is set, the slot toggle
  key (section 9, second round) is not offered on entries that use the definition, so slot 1 never gets link
  commands; the user changes to the other entry of the pair instead. It is a field of the definition, so any
  network can use it.
- FreeDMR's pages say direct talkgroups work on both slots; the split by slot is the owner's convention, chosen to
  keep the two behaviors apart.

Still to settle:

1. Whether P25, NXDN, D-STAR, M17 and YSF use the same record with other fields (URCALL commands in place of
   numbers) or a record type each. The existing system record has a type byte, so a type each costs nothing.

### 11.3f Where the directories and the saved state go (decided 2026-11-25)

**Directories: the same method as the RadioID database** (the owner). How that database works today, read from
`build/current/docs/spec/iddb-compact.md` and `core/codeplug/dmr_iddb.c`:

| Question | Answer |
|---|---|
| Raw, compressed or compact? | A compact format made for the radio, not the raw CSV and not general compression. IDs are stored as the difference from the one before (about 1 byte), text at 6 bits a character, and repeated names and cities as a code into a dictionary. 133,148 records take about 1.45 MB where the older format took 3.6 MB |
| Compression on the cable | LZ4, only while it travels (the fast codeplug protocol). It gains 8 % because the data is already packed |
| How the radio reads it | In place from the data flash: a binary search of an index, then one 4 KB page through a 32-byte window. No RAM buffer |
| Where it lives | The data flash's database space: 256 KB at image 0x30000, then from 0xB8000 to the end of the open-firmware image. On the DM-32UV that is about 7.7 MB in all |
| Who writes it | The web editor (`site/static/js/codeplug/iddb.js`), and `tools/iddb_write.py` over the fast codeplug protocol. TFTP takes the older format only |
| Safe against a cut write | The header page is erased first and written last, so a broken write leaves no database, never a wrong one |

There is no separate talkgroup file today: talkgroups are contacts in the codeplug (1,024 at most).

What the directories need:

| Fact | Value |
|---|---|
| All the lists on the owner's hotspot, as text | 316 KB (BrandMeister 52, TGIF 82, YSF 69, the rest under 25 each) |
| Characters | 207 lines have characters outside ASCII (accents, bullets), so the database's 6-bit alphabet does not fit. Names are stored as bytes |
| Room | The database space is 7.7 MB and one country of RadioID uses 1.45 MB. A 1 MB "native codeplug" area at 0xF00000 is reserved and unused |

Proposed, to confirm when the specification is written:

1. One **directory file** holding every network's list, in its own area of the data flash (the top of the database
   space, or the reserved 1 MB area; to be chosen from the flash map).
2. Format: a header page listing the networks in the file (the name that the network definition refers to, the
   kind, the count, where its pages are); then per network, pages of records sorted by number, each a number and a
   name as bytes, never crossing a page; a small index of first numbers, as the database has. Read in place.
3. No dictionary and no bit packing: at about 350 KB the whole set fits many times, and plain bytes keep accents.
   Names are cut to a fixed limit (to be set from what the screen shows, with a second line for reflectors).
4. The same write order as the database (header erased first, written last).
5. A script, `tools/dir_write.py`, on the pattern of `tools/iddb_write.py`: it takes list files (the hotspot's
   `TGList_*.txt` form and CSV) and a definitions file, builds the directory file, and writes it over the fast
   codeplug protocol. A second script, or the same one, writes the network definitions and repeater fields into
   the codeplug's keyed area. The editor takes both over later.
6. A host test builds a file from the specification and checks the radio's lookup against it, as the database has.

**Saved state: a third settings page** (the owner agreed). The settings record is full at 472 bytes in two pages.
The current talkgroup per network, the "keep talkgroup" switch and the favorites per network go in a third page.
The record exists in five copies in RAM, so every 100 bytes added costs 500 bytes of the 10,056 free; the new
fields are to be kept small (a target of 64 bytes, 320 bytes of RAM). `settingsTest` checks the page count and
changes with it.

### 11.3g D-STAR descriptions found (2026-11-26)

Read in the owner's browser and over plain HTTP. The browser would not open the sites that have no HTTPS (it
upgrades the address and fails), so those pages were fetched directly; the DCS dashboards do have HTTPS and were
read in the browser.

| Family | Source | What it gives | Size read |
|---|---|---|---|
| REF | `http://apps.dstarinfo.com/reflectors.aspx` (the table inside dstarinfo's Reflectors page) | A row per **module**: its use and the reflector's location | 309 modules of 93 reflectors; 256 have a use, 303 a location |
| DCS | Each reflector's own dashboard, `dcsNNN.xreflector.net/_monitor.html` | A row per module: the group's name, its DTMF code and the link command | 2,691 named modules on 393 reflectors after reading every dashboard in a hotspot's host files (2026-11-26); XRF 2,503 and XLX 2,626 the same way. `docs/data/dstar/README.md` has the method |
| XRF | The XLX list (`xlxapi.rlx.lu`, 11.3): an XRF number is the XLX reflector of the same number | Country and the operator's comment, for the reflector, not per module | 907 reflectors |

Examples of what a directory row would show:

| The radio sends | Name shown | Second line |
|---|---|---|
| `REF001CL` | Worldwide Users | The Cloud |
| `REF003AL` | Georgia Statewide Voice Repeaters | Chicago, IL, United States |
| `REF004CL` | General Rag Chew (English only please) | United States |
| `REF009BL` | Emergency Communications - Arizona | AZ, United States |
| `REF010BL` | Practice for New D-Star Users | MI, United States |
| `REF011CL` | Yorkshire Net | Yorkshire, UK |
| `DCS001CL` | Deutschland | DCS001 |
| `DCS002GL` | Poland | DCS002 |
| `DCS006BL` | USA-Preferred-channel | DCS006 |
| `DCS012ZL` | Echo-Function | DCS012 |
| `DCS017EL` | Emergency-TG-119 | DCS017 |
| `XRF757AL` | QuadNet Multiprotocol Reflector | USA |
| `XRF208AL` | French D-Star XLX Multiprotocol Reflector... | France |

What this settles and what it leaves:

- **Module descriptions exist** for REF and DCS, which was the open question of 10.1. A D-STAR directory is
  therefore a list of reflector-and-module entries, each with a name: the same record as a talkgroup directory, with
  the link command's eight characters where a talkgroup has a number.
- **An echo module can be found by name** on DCS ("Echo-Function", usually Z), so the Link screen's Echo row could
  use the reflector's own.
- **Names need cleaning.** REF uses are up to about 40 characters; DCS names use hyphens for spaces and some carry
  stray bytes after the name. Names over 24 characters are cut, with the full text as the second line.
- **XRF has no per-module names** in any list found. The reflector's comment sometimes says ("Module A Transcoder
  DMR-DStar TG 31012").
- **Reuse terms** are not stated on any of the three. The DCS pages are each reflector operator's own.
- DCS dashboards have to be read one reflector at a time (about 80 in the host list; 29 are named on
  xreflector.net's own menu). **Two kinds of dashboard** carry the names. Seven hosts run the DCS software and list
  them on `_monitor.html` (107 modules). Most of the others are XLX reflectors answering on the DCS name, and their
  `index.php?show=modules` page names the modules: six more hosts gave 52 names (DCS004 Denmark, DCS005 UK, DCS007
  Netherlands, DCS014 Australia, DCS023, DCS033 France). Examples: `DCS007B` Nederland, `DCS014B` Australia Wide
  (National), `DCS033G` Ile de France, `DCS005L` UK FreeDMR London TG 2358.
- **Some D-STAR modules are bridges to DMR talkgroups** and say so in the name (all of DCS005). The name is the
  only place the radio's user would learn that.
- Of the remaining hosts, seven did not answer at all, and the others show no module names (an XLX dashboard without
  them, a default web server page, or a dashboard of another make).

### 11.4 How it might be assembled

A proposal, to work through:

1. The editor builds each network's directory from the best source for names, not from the host files.
2. Where a source has no description (D-STAR, P25, NXDN, M17), it joins in what another list knows (11.3), and
   leaves the identifier alone as the name when nothing is known.
3. The owner's own names always win: a favorite keeps the name typed for it whatever a later download says.
4. Module descriptions are the owner's own, typed per favorite, until a source is found.
5. Names are cut to what the screen shows; free-text comments are kept as a second line, not as the name.

### 11.5 Questions

| # | Question |
|---|---|
| J | Which networks does the owner actually use? That sets which lists are worth the work first |
| K | Answered: the hotspot (WPSD) was read; see 11.3a |
| N | SystemX: how is a talkgroup dialed (a private call to the number, then talk on TG 9?), and is that what the owner uses it for? |
| O | Is redistributing DVRef's data in an editor allowed by its use policy? A person has to read `dvref.com/aup/`; it refuses automated readers. WPSD shows it is done with attribution |
| L | Is a download of whole lists wanted (thousands of entries, searchable), or the lists as a catalog in the editor from which entries are picked into the radio? |
| M | Free-text comments from reflector operators: shown as they are, or only names? |

## Log

| Date | Change |
|---|---|
| 2026-11-26 | D-STAR descriptions found: REF and DCS per module, XRF per reflector (11.3g) |
| 2026-11-25 | The specification written (network-link-spec.md): tile 9 for Link, DMR first, the plans merged |
| 2026-11-25 | Directories stored like the RadioID database; a third settings page for the saved state; slot lock in the definition (11.3f, 11.3e) |
| 2026-11-25 | FreeDMR as two entries: slot 1 direct, slot 2 dialed (11.3e) |
| 2026-11-25 | A network definition per list, with the prefix applied to commands too (11.3e); FreeDMR, ADN and AmComm read |
| 2026-11-25 | QuadNet dropped as a network (11.2); TGIF confirmed to work like BrandMeister |
| 2026-11-25 | First version, from the owner's description |
| 2026-11-25 | The owner's answers (section 9); the editor's source found in the firmware tree |
| 2026-11-25 | Where the repeater's fields go: existing tags and system records, no layout change; the 4 KB keyed sector is the limit (11.3d) |
| 2026-11-25 | The prefix decided: optional, per network on a repeater entry, for hotspots (11.3c) |
| 2026-11-25 | The owner's hotspot read: per-network talkgroup lists, prefixes, named reflector data; SystemX is a network, not XLX; P25 and NXDN as a hybrid |
| 2026-11-25 | Working notes on the lists (section 11): what a hotspot downloads, what each list holds, why QuadNet appears in several |
| 2026-11-25 | Third round: one default talkgroup per repeater; talkgroups and reflectors kept apart; list sources, as far as found |
| 2026-11-25 | Second round of answers: assignable slot key, no talkgroup carried across networks, P25 and NXDN included, zones kept |
