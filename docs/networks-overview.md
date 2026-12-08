# How the amateur digital voice networks work

An overview of each network a repeater or hotspot can be on, what a user chooses on it, and how that maps to the
radio's screens under [repeater-network-plan.md](repeater-network-plan.md). The design built from it is
[network-link-spec.md](network-link-spec.md).

**As of:** 2026-11-25. **Status:** reference for the plan; nothing here is built.

**Basis.** Each statement is one of:

- **lists**: seen in the lists on the owner's WPSD hotspot or on pistar.uk (plan, section 11);
- **read**: from a page or source read in this work (the F4FXL article, the firmware's own specs);
- **memory**: general knowledge of the network, not checked here. These need confirming before code depends on
  them.

"XLX" below is what the owner called the reflectors with a host and rooms A, B, C and so on (QuadNet runs one,
XLX757).

## 1. Two kinds of thing to choose

Everything a user picks on any network is one of two kinds. Keeping them apart is what makes the rest simple.

| | Talkgroup | Reflector |
|---|---|---|
| What it is | A number carried inside each call | A server the node (repeater or hotspot) is connected to |
| How it is chosen | Talk to the number; the network delivers the call | The node is told to connect; then the user talks to a fixed destination |
| How many at once | Several can be active on a repeater | Usually one per node |
| Lasting state | None, or a timer on the repeater | The node stays connected until told otherwise |
| Parts | None | Often modules or rooms (A-Z), each a separate conversation |

A third thing exists only in D-STAR: **call sign routing**, a call addressed to a station, found by the network
wherever it last transmitted. It is not part of this plan.

## 2. Summary

| Network | Mode | Kind | An entry is | Parts | Connect | Disconnect | Status | Echo | Names available |
|---|---|---|---|---|---|---|---|---|---|
| BrandMeister | DMR | Talkgroups | A number | | Key up on it | 4000 (lists) | | 9990 (memory) | Good: 1,849 |
| TGIF | DMR | Talkgroups | A number | | Key up on it, as on BrandMeister (owner) | | | | Good: 3,301 |
| FreeDMR | DMR | Talkgroups, keyed or dialed | A number | | Key up on it, or dial it by private call and talk on TG 9 slot 2 (read) | 4000, private call; not required (read) | 5000, private call (read) | 9990, private call, then TG 9 slot 2 (read) | Good: 752 on its own page, with a country |
| ADN Systems | DMR | Talkgroups | A number | | Not read; a FreeDMR derivative, so probably the same | not read | not read | 9990 is in its list | Good: about 800, number and name |
| AmComm | DMR | Talkgroups | A number | | Not stated by the network | not stated | not stated | 9990 is in its list | Good: 1,135, number and name |
| SystemX | DMR | Talkgroups, dialed | A number | | Dial it; talk on TG 9 | 4000 | 5000, private call | 9990 | Good: 439 |
| DMR+ | DMR | Reflectors, and talkgroups | A number 4001-4999 | | Call the number; talk on TG 9 | 4000 | 5000 | | Good: 390 reflectors |
| XLX, from DMR | DMR | Reflector with modules | Reflector and module | A-Z | Module: 64001-64026 on a WPSD or Pi-Star hotspot; talk on TG 6 | 64000 | 65000 | | Country and a comment |
| P25 | P25 | Reflectors, one talkgroup each | A number | | Key up on it | 9999 | | 10 | 438 of 482 |
| NXDN | NXDN | Reflectors, one talkgroup each | A number | | Key up on it | 9999 | | 10 | 387 of 437 |
| D-STAR REF | D-STAR | Reflector with modules | `REF001` and module | A-Z (commonly A-E) | URCALL `REF001CL` | 7 spaces and `U` | 7 spaces and `I` | 7 spaces and `E` | None in the lists |
| D-STAR XRF | D-STAR | Reflector with modules | `XRF012` and module | A-Z | URCALL `XRF012AL` | the same | the same | the same | None in the lists |
| D-STAR DCS | D-STAR | Reflector with modules | `DCS001` and module | A-Z | URCALL `DCS001CL` | the same | the same | the same | None in the lists |
| XLX, from D-STAR | D-STAR | Reflector with modules | Reached as `DCS`, `XRF` or `REF` and its number | A-Z | As the family used | the same | the same | the same | Country and a comment |
| YSF reflectors | YSF | Rooms | A 5-digit ID | | Wires-X connect | Wires-X disconnect | Wires-X status | | Good: 1,717 with descriptions |
| FCS | YSF | Rooms on servers | `FCS00101`: server and room | Rooms of a server | Wires-X connect | the same | the same | | Good: 3,001 |
| Wires-X (Yaesu's own) | YSF | Rooms | A 5-digit ID | | Wires-X connect | the same | the same | | The node lists them itself |
| M17 | M17 | Reflector with modules | `M17-USA` and module | A-Z | Destination `M17-USA A` | `UNLINK` | `INFO` | `ECHO` | 190 of 209, with their modules |

Sources of the numbers: the lists. The command numbers for XLX from DMR are from community guides and differ on an
openSPOT (plan for reflector control, section 5).

## 3. DMR networks

A DMR repeater carries two timeslots. A call has a talkgroup number, and the repeater's network decides who else
hears it. The radio's codeplug has no idea of a network, which is the gap the plan fills.

### 3.1 BrandMeister

| | |
|---|---|
| What it is | A worldwide network of linked servers ("masters"). Repeaters and hotspots connect to one |
| What you choose | A talkgroup, from one flat list of numbers with names ("91 World-wide", "3100 USA-Bridge") |
| On a repeater | Its owner makes some talkgroups **static** on a slot: always on. Any other can be keyed up by a user and stays for a while after the last transmission (**dynamic**), then drops (memory) |
| Disconnecting | A call to 4000 drops the dynamic talkgroups (the list has 4000 "DISCONNECT") |
| Echo | 9990, a parrot, as a private call (memory) |
| Reflectors | The list carries two reflector entries; BrandMeister's reflectors are a remnant and can be ignored |
| The node answers | Nothing readable. What is active is seen only by listening |

### 3.2 TGIF, FreeDMR, ADN, AmComm

The same idea as BrandMeister: a list of talkgroups, each network with its own numbers. Talkgroup 91 on one is not
91 on another.

**TGIF works like BrandMeister** (the owner, 2026-11-25): pick a talkgroup and key up. On a real TGIF repeater the
numbers are used as they are. The owner's hotspot puts a prefix in front only so that TGIF and BrandMeister can be
used at the same time (3.6).

**FreeDMR, ADN Systems and AmComm, as their own pages describe them** (read 2026-11-25; none of it tried):

| | FreeDMR | ADN Systems | AmComm |
|---|---|---|---|
| Describes itself as | "A DMR Network for Amateur radio users around the world", open source, where repeater and hotspot keepers have "full control" | Its pages gave no text to an automated reader. Others describe it as the Amateur Digital Network, started April 2024, software derived from FreeDMR and HBlink, servers meshed with no center | "AmComm DMR/C4FM Network". A third-party page says it bridges Yaesu repeaters (IMRS, DG-ID to talkgroup) and has no talkgroup time limits |
| How the hotspot lists it | `FreeDMR_<country>` hosts | `FD_ADN_<id>` hosts at `<id>.adn.systems` | `DMR+_IPSC2-AmComm`, that is, a DMR+ type server |
| Choosing a talkgroup | Two ways: a channel per talkgroup, keyed for up to 3 seconds; or "Dial-a-TG": call the number as a private call, hear "Linked to", then talk on TG 9, slot 2 | Not read | Not stated. As a DMR+ type server, talkgroups are probably keyed directly (memory) |
| Disconnect | 4000 by private call. The site says "Unlink is not required" | Not read | Not stated |
| Status | 5000 by private call; the node says the linked talkgroup | Not read | Not stated |
| Echo | 9990 by private call, then talk on TG 9; "only works on Slot 2" | 9990 "ECHO" is in the list | 9990 "ECHO" is in the list |
| How long a link lasts | A hotspot stays linked 999 minutes unless its options line sets a timer | Not read | A third party says no time limits |
| Its own talkgroup list | A web table with a CSV download: country, number, name; 752 entries. A name starting with `#` is a bridge | `adn.systems/files/tgid.csv` and `talkgroup_ids.json`: number and name | `amcomm.network/talkgroups`, 1,135 entries, with a CSV download: number and name |
| Reuse terms | None found | None found | None found |

What this means for the radio:

- All three have a list of talkgroups with names, and the hotspot already downloads each. The directory part works
  for all three as it does for BrandMeister.
- FreeDMR is the SystemX pattern as well as the BrandMeister pattern: its Dial-a-TG is the same "call a number, then
  talk on TG 9" that the Link screen is planned around, with 4000, 5000 and 9990. One network profile ("dialed
  talkgroups") would serve SystemX and FreeDMR, and very probably ADN.
- Many entries in all three lists are bridges to other things (an XLX module, a YSF room, AllStar, EchoLink). They
  are still plain talkgroups to the radio.
- Sources: `freedmr.uk` (home, "Linking to talk groups via TG9", "Call a talk group", "4000 Unlink", "Echo",
  "World wide talk groups"); `adn.systems/files/`; `amcomm.network` and `amcomm.network/talkgroups`;
  `n6jet.com/amcomm.html` and `github.com/Amateur-Digital-Network/ADN-DMR-Peer-Server` for the third-party parts.

**QuadNet is not offered as a network** (the owner's decision, 2026-11-25). It is a community reached through its
reflector, and each system has its own way in: a talkgroup on BrandMeister (31012) and on TGIF (320), the XLX
reflector XLX757 from D-STAR or DMR, and so on. In the radio it is therefore an entry in those networks'
directories, not a network with a directory of its own. The hotspot's `TGList_QuadNet.txt` is not used.

### 3.3 SystemX

| | |
|---|---|
| What it is | A DMR network (FreeSTAR). The owner's "System X" |
| What you choose | A talkgroup, but by dialing it, and then talking on TG 9: the list names 9 "Dial-A-TG" |
| Disconnect | 4000 |
| Status | 5000, "private call only" |
| Echo | 9990 "PARROT" |
| The node answers | By voice (memory) |

So it is a talkgroup network that behaves like a reflector: a choice that persists, with explicit disconnect and
status. How the talkgroup is dialed (which kind of call, to which number) is to be confirmed with the owner.

### 3.4 DMR+

| | |
|---|---|
| What it is | An older network with both talkgroups and numbered reflectors |
| Reflectors | 4001-4999, each with a name ("4001 Germany"); 4000 is "No Link" |
| Connect | A short call to the reflector's number; then talk on TG 9 (memory; sources disagree on private or group call) |
| Status | 5000 (memory) |

### 3.5 XLX reached from DMR

| | |
|---|---|
| What it is | An XLX reflector (section 5), used through a hotspot whose gateway software speaks to it |
| What you choose | A module of the reflector the hotspot is set up for |
| Connect | A private call to 64001 (module A) through 64026 (Z); talk on TG 6 (guides, for WPSD and Pi-Star) |
| Disconnect, status | 64000, 65000 |
| The node answers | By voice, made by the hotspot from what it asked for. The reflector confirms nothing |
| Changing reflector from the radio | No: the hotspot links the one reflector its DMRGateway `Startup` names (checked on the owner's hotspot, 2026-12-08). The radio picks the module. `net_write.py --from-dmrgateway` makes the network and its module list |

### 3.6 A hotspot on several DMR networks

A real repeater is on one network. A hotspot can be on several at once, and tells them apart by a **prefix**: on
the owner's hotspot SystemX is 4, TGIF 5, and ADN, DMR+ and FreeDMR 8 (QuadNet too, not used here), ahead of a six-digit number
(SystemX's TG 91 is keyed as `4000091`). BrandMeister has none. The hotspot strips the prefix.

## 4. P25 and NXDN

Both work the same way through a hotspot (the gateway behavior is from memory; the numbers are in the lists).

| | |
|---|---|
| What it is | Independent reflectors, each run by someone, each carrying exactly **one** talkgroup. The number is the reflector |
| What you choose | A number from a list ("10200 P25-America") |
| Connect | Just key up on the number. The hotspot's gateway finds the reflector's host and links to it |
| How many at once | One. Keying another number moves the link |
| Disconnect | 9999 |
| Echo | 10, the parrot |
| Rooms | None: one talkgroup per reflector |
| The host | The lists map each number to a server address. That is the hotspot's business; the radio never needs it |

It feels like BrandMeister (pick a number, talk) and behaves like a reflector (one link, which stays).

## 5. XLX reflectors

| | |
|---|---|
| What it is | Reflector software that anyone can run. Each instance is one reflector: `XLX307`, hosted on its operator's server |
| Identity | Three characters after `XLX`: usually digits, sometimes letters (148 of 907 in the list) |
| Rooms | Modules A to Z. Each is a separate conversation. What each is for is the operator's choice: one linked to a DMR talkgroup, one for a club, sometimes one for echo |
| Many protocols | The same module can be reached from D-STAR, DMR, YSF and others, with the reflector converting between them where it has transcoding hardware (read: F4FXL) |
| From D-STAR | Linked under a D-STAR family name with the same number: `DCS307C` or `XRF307C`, not `XLX307C` (read: F4FXL) |
| From DMR | Section 3.5 |
| Description | The central list has a country and a free-text comment per reflector ("Powell Wyoming Multimode Reflector A-Z. Module A Transcoder DMR-DStar TG 31012"). Module uses are not listed anywhere central |

## 6. D-STAR

D-STAR has no talkgroups. A repeater or hotspot is linked to one reflector module, and everyone on it talks with
URCALL `CQCQCQ`. The radio sends three fields with every transmission: URCALL (the destination or a command), RPT1
(the node) and RPT2 (the node's gateway).

There are several reflector families. They grew up separately, but to the radio they are the same: a six-character
name, a module letter, and the same commands.

| Family | Protocol | Origin | Notes |
|---|---|---|---|
| REF | DPlus | The first reflectors, an add-on to the Icom repeater gateways, tied to the US Trust registration system | A user must be registered to use it (read: F4FXL). `REF001C`, `REF030C` are the famous ones (memory) |
| XRF | DExtra | An open alternative, independent of the Icom gateway and its registration | |
| DCS | DCS | A later family, from Germany | |
| XLX | all three | Section 5 | Reached as one of the three above |

For all of them (read: guides and the Icom manual):

| Action | URCALL |
|---|---|
| Link | Name, module, `L`: `REF001CL` |
| Unlink | 7 spaces and `U` |
| Status | 7 spaces and `I` |
| Echo | 7 spaces and `E` |
| Talk | `CQCQCQ` |

Each reflector is a name that stands for a host; the hotspot's lists hold the addresses, and the radio never needs
them. The node answers a command by voice and with a 20-character text.

Descriptions are the weak point: none of the hotspot's lists says what `DCS034` is. A page such as dstarinfo.com's
reflector list has them for the REF family.

## 7. YSF (System Fusion)

| | |
|---|---|
| YSF reflectors | Independent servers, each one room, with a 5-digit ID, a name and a description |
| FCS | Servers with numbered rooms: `FCS00101` is server 001, room 01 |
| Wires-X | Yaesu's own network of rooms and nodes, with 5-digit IDs |
| What the radio does | The same in all three cases: it asks the node with Wires-X messages. A hotspot's gateway presents YSF and FCS reflectors as if they were Wires-X rooms (read: this firmware's Wires-X work) |
| The difference from every other mode | The node can list and search its rooms, and it confirms a connection with data. The radio needs no list |

## 8. M17

| | |
|---|---|
| What it is | Independent reflectors, `M17-USA`, each with modules A to Z |
| Connect | A transmission whose destination is the reflector and module, `M17-USA A` |
| Disconnect, status, echo | Destinations `UNLINK`, `INFO`, `ECHO` |
| The node answers | By voice |
| Description | Name, sponsor, country and which modules exist, for most |

## 9. How each maps to the radio

One model for all of them: a **repeater** entry names its **network**; the network has a **directory**; one key
opens the directory and one screen (Link) holds the network's commands.

### 9.1 What the directory shows

| Network | A row in the picker | Second line | After choosing |
|---|---|---|---|
| BrandMeister, TGIF and the like | "3100 USA-Bridge" | | That talkgroup is the one PTT uses |
| SystemX | "91 X Worldwide" | | The radio dials it; PTT then uses TG 9 |
| DMR+ | "4001 Germany" | | The radio calls the number; PTT uses TG 9 |
| P25, NXDN | "10200 P25-America" | Sponsor, country | PTT uses that number |
| XLX from DMR | "XLX307 Powell Wyoming" then its modules "A", "B" | The operator's comment | The radio calls the module's number; PTT uses TG 6 |
| D-STAR | "REF001 name", then its modules "C main" | Country, comment | The radio sends the link command; PTT uses `CQCQCQ` |
| M17 | "M17-USA name", then its modules | Sponsor, country | The radio sends the link; PTT uses the channel's destination |
| YSF | Favorites; "Browse rooms" asks the node | The node's member count | Wires-X connect |

A reflector with modules is two steps (reflector, then module); a favorite is one step, since it stores both.

### 9.2 The Link screen, by network

| Row | BrandMeister | TGIF and the like | SystemX | DMR+ | XLX on DMR | P25, NXDN | D-STAR | M17 | YSF |
|---|---|---|---|---|---|---|---|---|---|
| Status | | | 5000 | 5000 | 65000 | | `I` | `INFO` | data |
| Directory | yes | yes | yes | yes | yes | yes | yes | yes | favorites |
| Dial a number | yes | yes | yes | yes | | yes | by name | by name | by ID |
| Disconnect | 4000 | FreeDMR 4000; others open | 4000 | 4000 | 64000 | 9999 | `U` | `UNLINK` | yes |
| Echo | 9990 | 9990 in the FreeDMR, ADN and AmComm lists | 9990 | | | 10 | `E` | `ECHO` | |
| Browse and search on the node | | | | | | | | | yes |

Every command is sent by the radio itself, and PTT always talks afterwards.

### 9.3 What Home shows

| Network kind | The destination line | Can the radio know it is true? |
|---|---|---|
| Talkgroups | "USA-Bridge" (3100), the talkgroup PTT uses | Yes: it is the radio's own choice |
| Dialed talkgroups, reflectors on DMR, P25, NXDN, M17 | "X Worldwide", marked as last asked | No: the answer is voice |
| D-STAR | The reflector's name, last asked; confirmed once the node's text reply is read | Later |
| YSF | The room's name, confirmed | Yes |

During a call, every kind shows the caller and the talkgroup or room heard, by name from the directory.

### 9.4 What differs behind the same screen

| Point | Talkgroup networks | Reflector networks |
|---|---|---|
| Choosing costs airtime | No. Nothing is sent until PTT | Yes: a short command transmission |
| Changing repeater | The talkgroup may be kept within the same network | The link belongs to the node; the radio shows nothing until asked or told |
| Slot | The user's toggle | Fixed by the node |
| The default on the entry | The repeater's default talkgroup | Nothing is sent on arrival. The entry may name the reflector the node is normally on, for display only |
| Prefix on a hotspot | Added to every number sent, removed from every number shown | The same for DMR; not used in D-STAR, YSF, M17 |

## 10. Open points

| # | Point |
|---|---|
| 1 | SystemX: how a talkgroup is dialed |
| 2 | FreeDMR read (3.2): keyed talkgroups and Dial-a-TG, 4000, 5000, 9990. ADN: its own description of use not readable; confirm it matches FreeDMR. AmComm: the network states no control numbers; owner to check. TGIF answered: it works like BrandMeister; whether it has disconnect and echo numbers is still open. QuadNet dropped as a network |
| 3 | DMR+: private or group call for connect and for 4000 |
| 4 | XLX from DMR: the numbers on the owner's hotspot, and whether the reflector itself can be changed from the radio |
| 5 | P25 and NXDN: the gateway's behavior on the owner's hotspot (does the link persist, does it return to a start-up reflector) |
| 6 | D-STAR: a source of descriptions for XRF and DCS, and of module uses for any family |
| 7 | Everything marked "memory" above |
