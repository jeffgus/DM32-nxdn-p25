<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# P25 caller names: RadioFoundry #977 compared with our work, and what sending our own name takes

Written 2026-12-02. It compares RadioFoundry pull request #977, "P25: receive talker aliases and retain caller names in
Home and Recent", with this project's P25 caller-name work, and sets out what is needed to send our own name.
Nothing was posted to GitHub.

Sources: the PR (description, 15 commits, review threads, diff at head `3db8500f`), RadioFoundry `main` at `a8941a69`
(2026-12-02), this repository (`docs/p25-in-call-data.md`, `integration/current/p25-alias.patch`,
`integration/current/p25-position.patch`, the assembled tree `build/current`, `README.md`). No GPL source,
dissector or other firmware was opened. Links in the PR to such material were noted and not followed (section 1.11).
No values from the private recordings appear here.

Each statement is marked as one of the following:

- **Documented**: a standard, a maker's document, or the PR's own code or text says so.
- **Verified here**: checked during this review, by running code on published or synthetic vectors.
- **Inferred**: follows from the above, with no direct check.
- **Unknown / untested**.

## 0. Summary

1. **#977 and our work decode different messages, carried in different places.** #977 reads link control (LC)
   words: an "A4" two-part alias, and a multi-block alias under manufacturer ID 0x90 that arrives mostly in
   terminators (TDULC) on trunked systems. Ours reads the 12-octet name message in the low speed data (LSD), which a
   Motorola portable repeats throughout a conventional call. #977 does not touch the LSD. Our decoder does not read
   the 0x90 LC alias. The two decoders complement each other. Neither replaces the other.
2. **The check values are different codes, so #977 neither confirms nor contradicts our Reed-Solomon finding.** #977
   checks a CRC-16 (polynomial 0x1021, initial value 0, output inverted, called "CRC-16/GSM" in the PR) over the
   assembled 0x90 payload. Our LSD message uses RS(11,9) parity over GF(256)/0x11D. Both published worked examples of
   ours were re-computed and match (`N0CALL` gives `63 B7`; eight spaces give `81 FA`).
3. **#977 does confirm one earlier guess of ours.** Our doc reported the L3Harris (MFID A4) name opcodes as "50 to
   53, probably decimal". #977 decodes A4 at 0x32 to 0x35, which is that decimal reading. It also *contradicts* a
   reported row of ours (7.5) that put the standard user alias at opcodes 0x15 to 0x17. In #977, 0x15 and 0x17 are
   the 0x90 header and data words, and the "standard" alias is the A4 pair. Neither side has checked this against the
   standard's text.
4. **Collisions.** Both use `CONFIG_P25_ALIAS`, `p25_call_t.alias` (9 bytes in ours, 15 in #977),
   `radio_p25_view_t.alias` and the debug key `p25.alias`. Both also edit the same branch of the call layer's LDU1
   and TDULC handling.
5. **Transmit.** The practical way to show our name on a Motorola radio on a conventional channel is the LSD name
   message: `02 08`, then eight ASCII characters, then two RS parity octets, repeated from the first LDU1. Our RS
   finding is enough to generate valid check octets for that one 12-octet form. Hooking it in is small: the TX LDU
   builder sends a fixed `00 00` today (`build/current/core/p25/p25_call.c:326`). Still unknown: whether a
   *receiving* Motorola radio displays an LSD name at all, what octet 0 means, and whether any length other than 8
   exists. Sending the 0x90 LC alias is technically possible by inverting #977's decoder, but it is the wrong first
   target for three reasons:
   - its source is inferred to be the trunking infrastructure, not the radio;
   - several header fields are unknown;
   - its text is deliberately scrambled, which creates a problem on amateur frequencies (4.5).
6. **Recommendation.** Treat #977 as the base and add to it; don't open a competing PR. Once #977 merges, and if the
   user decides to contribute upstream, offer:
   - a receive follow-up that adds the LSD name, with RS-checked single-copy acceptance, as a third source under
     #977's switch and UI;
   - a separate transmit PR.
   Locally, nothing reaches our tree until the fork moves its pin (currently `e89121e9`, 197 commits behind upstream
   `main`). Our `p25-alias.patch` will then need re-fitting onto #977's plumbing (section 5).

## 1. What #977 does

### 1.1 Identity and status

| Item | Value |
|---|---|
| Author | GitHub `djshadowxm82` (contributor) |
| Reviewer | GitHub `sfowlr` (collaborator) |
| Opened | 2026-11-23 01:03 UTC. Not a draft. Open |
| Commits | 15, from `7bc4ea60` (2026-11-23) to `3db8500f` "Exclude alias-only caller UI when P25 aliases are disabled" (2026-11-27). Last activity: UI gallery bot, 2026-12-01 |
| Size | +1,949 / -69 lines in 56 files (C, docs, translations, screenshots, host and HIL tests) |
| Review state | Changes requested 11-23 and 11-24; guidance on 11-25; a review on 11-27 listing "every ask from our last review is in", later **dismissed**. No standing approval. The reviewer's last word: "We'll test a late alias after a hang time terminator on the radios before merging." |
| Companion PRs | Hardware results came from one MD-9600 running a combined image with #978, #979 and #984. A key-function number clash with #990 and #1005 was raised; the Recent key function was then removed from #977 |
| Hardware evidence | One MD-9600 on one local MFID 0x90 trunked system. "Aliases decoded for both short and seven-digit numeric IDs." The author says other systems and late-alias timing on other systems are untested. No claim of A4 reception on air |

### 1.2 Formats decoded

**(a) "Standard A4" two-part alias** (`core/p25/p25_call.c:15-130` at the PR head; spec `docs/spec/p25.md` 7.4,
line 252):

| Item | What the code does |
|---|---|
| Recognized | LC octet 0 opcode 0x32/0x33 (pair "odd") or 0x34/0x35 (pair "even"), octet 1 = 0xA4, and octet 0 with its top two bits clear (`raw[0] == op`). Protected or other-format words are rejected |
| Payload | Octets 2 to 8 of each part: 7 characters, so 14 in all. Plain printable ASCII 0x20 to 0x7E, with NUL padding allowed only at the end. Trailing spaces cut |
| Pairing | Part A (even opcode) is held. The next Part B must be opcode A+1. A pending A expires after 12 received units, or on an LC decode failure |
| Identity | Ignored until voice LC has named the source (`no_source` counter) |
| Check value | **None.** The text is accepted from one A+B pair |
| Basis claimed | "TIA-102.AABF-D-2 7.3.35/36". The PR links TIA's publication notice. Whether the author read the clauses is not stated. Test vectors are "independently specified", with no capture |

**(b) MFID 0x90 alias** (`core/p25/p25_alias90.c`, a new file, Apache-2.0; spec
`docs/spec/p25-alias-provenance.md`):

| Item | What the code does (file line at PR head) |
|---|---|
| Header word | LC `15 90`: octets 2-3 talk group (non-zero, must match the call's), octet 4 block count 1-16, octet 5 must be `01` (format: "Unicode"), octet 7 high nibble a sequence number. Octet 6, octet 7's low nibble and octet 8 are not checked (`:67-75`) |
| Data word | LC `17 90`: octet 2 block number 1..count, octet 3 high nibble the sequence (must match the header's). The **44 bits** from bit 28 to bit 71 (octet 3's low nibble, then octets 4-8) are the block's payload (`:89`) |
| Assembly | A header is required first. Blocks are placed by number and may arrive in any order. A 16-bit `seen` mask tracks them. Up to 16 × 44 = 704 bits = 88 bytes. A new header with a different count, sequence or group restarts the assembly. Incomplete data expires after 80 units without a fragment |
| Payload layout | Bytes 0-3: system identity (the synthetic test fixture is "WACN ABCDE, system 123", which is 20 + 12 bits). Bytes 4-6: unit ID (24 bits; `:97`). Then the name, 2 bytes per character. Then a 2-byte CRC. Then zero padding to the end of the last block |
| Check value | CRC-16, polynomial 0x1021, initial 0x0000, output inverted (`:30-38`). It covers bytes 0 to the end of the name (identity plus **scrambled** name bytes) and is stored big-endian right after. The name length is not sent: the code tries every even length until the CRC matches and the rest is all zeros (`:104-111`) |
| Text | Each byte is put through a fixed 256-entry substitution table and a running affine transform with seed `0xC433 + 586 × (characters − 1)` (`:40-63`). The decoded 16-bit characters must have a zero high byte and be printable ASCII, with NUL padding only at the end. Up to 14 characters are kept after validating the whole name |
| Identity | The CRC-covered unit ID must equal the call's source when one is known. With no source known (late entry), a complete validated payload **supplies** the source and its header's group. A private call is never re-read as a group call |
| Where accepted | In an LDU1's LC (when `p25_lc_parse` rejects the word: `:214`) and in a TDULC (`:234-250`). A TDULC carrying a 0x90 alias word does not end the call. A 0x90 header in a TDULC with no call active starts a late-entry call |

**Verified here:** the table is a permutation of 0..255 (256 distinct values). A scratch Python port of the decoder
assembles and decodes the PR's own synthetic five-block fixture (`tests/host/p25Test.c`, `testAlias90`): the CRC holds
at a 14-byte name, which is 7 UTF-16BE characters, then zero padding. The fixture comes from the same author as the
decoder, so this shows only that the two agree with each other. It is not independent evidence.

### 1.3 Where the bits come from

| Carrier | #977 |
|---|---|
| LDU1 link control | Yes: both formats |
| TDULC link control | Yes: 0x90 only. The A4 path is LDU1 only |
| Low speed data | **No.** No file in the diff mentions LSD |
| HDU, LDU2 encryption sync, PDU | No |
| Phase 2 MAC | No (FDMA only) |

### 1.4 End-of-call timing (150 ms / 500 ms)

The design changed over three rounds:

1. **First version.** Any TDULC terminator started an alias tail of 2.5 to 8 s. The reviewer found that every trunked
   call then ended late and missed grants. The trunk test's terminator had been changed in a way that hid this
   (inline comments on `p25_follow.c:904` and `p25TrunkTest.c:1485`; 8 checks fail with `main`'s terminator).
2. **Second version.** A tail of up to 2 s, started only by a 0x90 alias word. The author then reported (on the MD-9600
   and in replays of captured messages) alias headers arriving **about 45 ms after an ordinary terminator**, so an
   immediate return missed them.
3. **Final version, after the reviewer's guidance of 2026-11-25.** The reviewer cited TIA-102.AABD 4.2.1.2, 4.2.1.2.2
   and 3.5.1, and AABF 7.3.8. A TDU, or a TDULC with group voice LC during hang time, ends a *transmission*. Only a
   TDULC with `LC_CALL_TRM_CAN` (LCO 15, format byte 0x4F) ends the *call*.
   - LCO 15: leave at once (`p25_follow.c:967`).
   - Any other terminator: wait up to `P25_FOLLOW_ALIAS_HEADER_MS` = 150 ms for a matching 0x90 header. If one
     arrives, wait until complete, or up to `P25_FOLLOW_ALIAS_MAX_MS` = 500 ms from the *first* terminator
     (`p25_follow.h:27-28`, `p25_follow.c:898,1005,1090`). Repeated terminators or headers never restart the
     deadline.
   - New voice cancels the window. An eligible grant update for another call preempts it, from the control channel
     or as an LCO 2 group voice channel update (format byte 0x42) in a TDULC on the voice channel
     (`p25_follow.c:973`).
   - Both durations are labelled as the project's choice, not values from the standard (spec
     `docs/spec/p25-trunking.md` 4.1, line 210).

The ~45 ms gap equals one TDULC: 216 symbols at 4800 symbols/s = 45 ms (`P25_TDULC_SYMS`). That fits "one ordinary
terminator, then the alias header" (**inferred**).

### 1.5 How names reach Home and Recent

- **Engine** (`p25_engine.c:51`): a completed name for a *selected* call (one that passes the talk group/unit filters,
  even if encrypted and muted) becomes a `p25_alias_event_t` (serial number, call number, source, destination,
  unit/group flag, 15-byte name). The event survives the call's end and a retune to the control channel.
- **Radio layer** (`radio_p25.c`): copies the event and stamps it with a receiver session number. The view gains
  `alias[15]`, `selected`, `call_session`, `call_number`, `alias_session` and `alias_event`.
- **Home** (`ui_screens.c`, `ui_app.c:484` `ui_p25_caller_alias`): the name replaces only the caller ID in the
  activity row. The talk group and the "Following TG" layout stay as on `main`, which the reviewer required. A name
  recalled from Recent (same session, source and destination) is drawn **dimmed**. After the call, a completed name
  stays dimmed for 3 s.
- **Recent** (`ui_app.c:504` `recent_p25_alias`): P25 entries with source, destination, group flag and time. A late
  name updates its entry. Selecting an entry opens a read-only details page (no callback, no contact save). Recent is
  volatile and kept apart from DMR entries.
- **Not gated** by the existing Settings > "Show talker alias" toggle (`UI_SET_ALIAS_SHOW`, present on upstream
  `main`). No reference to it appears in the diff. Our patch does honour that setting.

### 1.6 Config switches

| Switch | State at PR head |
|---|---|
| `CONFIG_P25_ALIAS ?= $(CONFIG_P25)` (`config/features.mk:344`) | The only switch. Needs `CONFIG_P25`. Guarded in `features.mk` and `core/config.h` |
| `CONFIG_P25_ALIAS_CACHE` (1.5 KB RAM names store) | Removed at review: the reviewer wants one store shared by all modes, in a separate PR |
| `CONFIG_P25_ALIAS_TRACE` and the raw `last_lc` copy | Removed. Counters `p25.alias.*` stay in every alias build |

### 1.7 Tests

| Item | Detail |
|---|---|
| Host | `p25AliasTest` (13,318 checks), `p25EngineAliasTest` (58), `p25TrunkTest` (382; `testAliasTail`: late header after both terminator kinds, LCO 15 immediate, missing/invalid header, both deadlines, repeats, new voice, tick wrap, grant preemption), alias-off trunk tests (308), `radioCoreTestP25T` (7,433), `uiFlowTest` alias on/off |
| HIL | `test_p25_alias_receive`: opt-in, only reads the debug view |
| Vectors | A4: hand-written ASCII. 0x90: synthetic fixtures (a 5-block and a 16-block name). The "audit-derived" vector was removed at review |
| Not tested | Any capture from a real A4 radio; a second 0x90 system |

### 1.8 Docs

New: `docs/spec/p25-alias-provenance.md` (0x90 format and attribution) and `docs/spec/p25-caller-history.md`.
Extended: `docs/spec/p25.md` 7.4, `docs/spec/p25-trunking.md` 4.1, `docs/spec/debuglink.md`, the user guide and the
feature matrix.

**Stale text at the head:** the user guide (`docs/user/07-channels-zones-vfo.md:329-332`) still mentions "the
optional RAM cache" and a wait "for at most two seconds". Both were removed or replaced by 150/500 ms.

### 1.9 Cost

| Measured by the reviewer against `main` | Flash | RAM |
|---|---|---|
| DM-32UV, round 2 | +4,924 B | +872 B |
| DM-32UV, round 3 | +5,284 B | +784 B |
| DM-1701, round 3 | +5,560 B | +944 B |
| DM-1701 with `P25_ALIAS=n`, round 3 | +924 B (the author then guarded UI code: "680 bytes smaller") | 0 |
| Feature matrix row | 4,296 B flash, 960 B RAM (DM-1701) |

### 1.10 Maintainer feedback, condensed

| Round | Asks | Outcome |
|---|---|---|
| 1 (11-23) | No tail on ordinary terminators; keep `main`'s Home and trunk layout; move the Recent key elsewhere (value 20 clashed with #990); dim remembered names; cache off by default; fix CI maximal builds; say "MFID 0x90", not the brand; rename `vendor_*`; remove dates; **remove the SDRTrunk section and what came from it** (clean-room: GPL source, behavior included) | All done |
| 2 (11-24) | Drop the P25-only cache and the trace switch; keep counters; remove the brand name in `features.mk` and `debuglink.md`; `home_hint` back to 32 bytes; merge `main` | Done |
| Late-alias question | Author asked how to handle aliases after the terminator. Reviewer: LCO 15 versus transmission end, plus a 150/500 ms window under named defines, host tests and spec | Done |
| 3 (11-27, later dismissed) | Alias-only UI code still in `P25_ALIAS=n` builds (+924 B) | Guarded in `3db8500f` |
| Before merge | Maintainers' bench test on a DM-32UV and a DM-1701, including a late alias after a hang-time terminator | **Pending** |

### 1.11 Open questions and provenance flags

- **Late-alias generality.** The author: "I'm not yet confident that alias reception will work reliably across
  systems."
- **A4 "standard" claim.** A message defined by a TIA standard would normally carry a standard MFID (0x00/0x01). #977
  says AABF-D-2's user alias is the MFID A4 pair. That may be right (a standard adopting one maker's format), but
  nothing public that we have checks it.
- **Provenance of the 0x90 cipher.** `core/p25/p25_alias90.c` carries an Apache-2.0 header. Its "cipher table and
  wire-format reference" are credited to GopherTrunk at commit `8b9d9477…`, a third-party decoder. That project was
  **not opened** for this review. An earlier revision of #977 had a section based on SDRTrunk (GPL), and its
  "audit-derived" handling and test vector. The reviewer had those removed. Not followed.
- **External link.** `docs/spec/p25-trunking.md` 4.1 in the PR links a copy of TIA-102.AABF-A hosted in an OP25
  mailing-list archive. Not followed.

## 2. Our implementation and findings

| Item | Ours |
|---|---|
| Message | LSD name message `02 08 c1..c8 k1 k2`: 12 octets, repeated back to back from the first LDU1 after the HDU, one copy per 6 LDUs (1.08 s) (`docs/p25-in-call-data.md:142-162`) |
| Text | 8 characters, 8-bit ASCII, right-padded with spaces. A blank name is 8 spaces (**confirmed**: a 6-character programmed name was read back letter for letter) |
| Check octets | RS parity: GF(256), field polynomial 0x11D, generator x² + 6x + 8 = (x + 2)(x + 4), over the 9 octets `08 c1..c8`. Octet 0 (`02`) is not covered and there is no constant. Found from 3 samples and confirmed on 4 more: 7 samples from 2 radios (`docs/p25-in-call-data.md:164-184`). **Verified here:** both worked examples re-computed |
| Other LSD content | A 7-octet message `82 88 F1 70 AA AA AA` on the repeater channel; no name, meaning unknown (`:196-213`). **Checked here:** `F1 70` is *not* the same RS code's parity over `88`, `82 88`, or either of those plus the `AA` filler. It is a different construction, or unrelated |
| Position (separate patch) | LC `06 90 fl la la la lo lo lo`, alternating with the normal word in LDU1, every 720 ms (`docs/p25-in-call-data.md:59-110`), behind `CONFIG_P25_GPS` |
| Collector | `build/current/core/p25/p25_lsd.c` (13 bytes of state). Finds `02 08` at any octet. Accepts a name only when **two consecutive whole copies agree in all 10 octets**; the RS check is not used (`p25_lsd.c:24-68`). LSD octets that fail their (16,8) code, and lost LDUs, reset the search |
| Where wired | `build/current/core/p25/p25_call.c:207-221`, every LDU, before the encryption check |
| Time to a name | 2.16 s from the header; up to 3.2 s on a late entry. Shorter transmissions show no name |
| UI | Name before the ID on Home's call line. Forms take turns of 3 s when narrow. Gated by "Show talker alias". No Recent integration |
| Switch | `CONFIG_P25_ALIAS ?= $(CONFIG_P25)` (the same name as #977's) |
| Tests | `p25Test` collector and call-layer cases, plus `p25TestNoAlias`; `radioCoreTest` `test_p25_alias` plus `radioCoreTestP25NoAlias`; `uiFlowTest` `p25name:` and `p25_name_checks` (patch `docs/spec/p25.md` test table) |
| Cost | About 840 B flash, 48 B static RAM, and about 40 B of engine memory (patch `docs/spec/p25.md` 4.2) |
| On air | Never run on a radio. Collector tested with made-up names |
| Transmit | Not built. Our calls send `00 00` (`build/current/core/p25/p25_call.c:326`) |

**Left unknown** (`docs/p25-in-call-data.md:186-190, 255-269`):

- why octet 0 is outside the check;
- whether receivers correct errors with the parity or only detect them;
- other lengths (only `08` seen);
- what makes a radio send the name message rather than the 7-octet one;
- whether a receiving Motorola radio displays the LSD name;
- whether other makers read it.

**Stale text in our own tree:** `build/current/core/p25/p25_lsd.h:9-14` and `docs/spec/p25.md:174, 194, 221` (inside
`p25-alias.patch`) still say the check formula is unknown. `README.md:167` says the P25 name falls back to "the stored
contact", but `docs/p25-in-call-data.md:248` says this firmware does not look P25 unit IDs up in the contacts.

## 3. Point-by-point comparison

| Point | #977 | Ours | Assessment |
|---|---|---|---|
| Format coverage | A4 two-part (14 chars); MFID 0x90 multi-block (up to 39 chars on air, 14 shown) | LSD 12-octet name (8 chars) | Disjoint. Together they cover trunked Motorola (0x90), conventional Motorola (LSD) and L3Harris-style A4 |
| Field source | LDU1 LC and TDULC LC | LDU1 and LDU2 LSD | Disjoint. No double decode |
| Evidence on air | 0x90: one trunked system, one radio. A4: none | LSD: about 1,800 LDU1 in 5 recordings; check octets from 7 samples of 2 radios. Decoder itself never run on air | Each is on-air-grounded for its own format, on one system |
| Validation | A4: none beyond printable ASCII and pairing. 0x90: CRC-16/GSM over identity and scrambled text, plus sequence/count/group/source match, zero padding, printable | Two identical consecutive copies. The RS parity is known but unused | #977's 0x90 check is strong. Its A4 check is weak: any pair of printable words under A4 0x32-0x35 is accepted. Ours is strong but slow (2 copies). Moving to an RS check (one copy, zero syndrome) halves time-to-name to 1.08 s |
| Check-value finding | CRC-16/GSM for the 0x90 payload | RS(11,9) GF(256)/0x11D for the LSD message | **No contradiction and no confirmation**: different messages, different codes |
| Opcode facts | A4 at 0x32-0x35; 0x90 header 0x15 and data 0x17 | Doc 7.2 reported A4 at "50 to 53, probably decimal"; doc 7.4 reported 0x15/0x17 under 0x90 with 44-bit blocks and a 16-bit check; doc 7.5 reported the *standard* alias at 0x15-0x17 under a standard MFID | #977 **agrees** with our 7.2 decimal reading and our 7.4 report. It **contradicts** 7.5. Our 7.5 row should be marked doubtful |
| Who sends the 0x90 alias | Not stated. The aliases arrive near or after the terminator | Doc 2.5: on conventional, the TDULC is added by the *repeater*; the portable ends with a plain TDU | **Inferred:** the 0x90 TDULC alias on trunked systems comes from the infrastructure, not the talking radio. That matters for transmit (4.5) |
| Late entry | 0x90 payload can supply an unknown source. A4 needs a known source | Name held until the call's LC names the source | Both safe |
| End-of-call timing | Transmission end versus call end (LCO 15). 150 ms header window, 500 ms total | Not needed: the LSD name arrives inside the voice | Compatible. Our name never needs a tail |
| Encryption | Metadata from selected encrypted calls is kept; voice muted | LSD read before the encryption check, on the assumption that it is clear | **Unverified on our side.** The tree's own OFB code reserves 2 keystream octets per LDU for the LSD (`build/current/core/p25/p25_aes.c:35`, `p25_call.c:51-52`), so some senders may encrypt the LSD. All our recordings were clear |
| UI | Home caller ID replaced by name; dimmed recalled names; Recent with details; 3 s hold. Ignores "Show talker alias" | Home call line with name before the ID and 3 s turns; honours "Show talker alias"; no Recent | #977's plumbing is richer. Ours honours the existing setting, which #977 should too |
| Tests | Large host suites plus HIL view test | Host collector, call layer, radio core and UI, with off-switch builds | Both good. Neither has an on-air regression vector in the repo |
| Spec docs | Provenance, trunking 4.1, p25 7.4, caller history | `docs/p25-in-call-data.md`, in-tree `docs/spec/p25.md` 4.2 | #977's user doc has stale lines; ours has a stale "formula unknown" |
| RAM / flash | DM-32UV +5,284 B / +784 B | About 840 B / about 88 B | On the DM-32UV, RAM is our tight budget (`radio_view_t` held 5 times). #977's view growth (15-byte alias plus event plus sessions) costs 5 times |
| Names in code and docs | Brand names removed at the reviewer's request | `docs/p25-in-call-data.md` and README say "Motorola" | Upstream contributions must follow #977's rule |
| Licence | MIT, plus Apache-2.0 for `p25_alias90.c` | GPL-3.0-or-later (`p25_lsd.c:1-2`) | Contributing upstream needs our code offered under MIT, which the copyright owner can do |

## 4. Transmitting our own name

### 4.1 Which format to send

| Option | Where | Who reads it (best knowledge) | Can we generate it? | Verdict |
|---|---|---|---|---|
| **A. LSD name message** | 2 LSD octets in every LDU | Sent by Motorola portables on conventional (**confirmed**, our recordings). Whether a Motorola *receiver* displays it: **unknown**. Our decoder reads it; #977's does not | **Yes**: format and RS parity known for the 8-character form | **Build first** |
| B. MFID 0x90 LC alias | LC `15 90` header + `17 90` blocks, in LDU1 LC or TDULC | #977 and (per reports) Motorola trunked radios. **Inferred** to come from the infrastructure on trunked systems | Partly: the CRC and the scrambling can be inverted (verified here). Header octets 6, 7 (low nibble) and 8, the sequence number's rules and the identity bytes on a conventional channel are **unknown** | Later, as an experiment, and not on amateur frequencies (4.5) |
| C. A4 pair (#977's "standard") | LC `32/33 A4` or `34/35 A4` in LDU1 | #977; Viking radios per a Kenwood/EF Johnson notice (doc 7.3, trunked); L3Harris (reported) | Trivially (plain ASCII, no check) | Possible later. No on-air evidence anywhere; unclear whether a conventional receiver honours it |
| D. TIA-102.AABF-D-2 user alias | LC | Unknown | Only once the standard's text is read lawfully | Preferred long term (doc 7.5) |

### 4.2 Encoding the LSD name (option A)

```
octet  0    1    2 .. 9                      10  11
       02   08   c1..c8  (ASCII, space-padded)  k1  k2
k1 k2 = remainder of (08 c1 .. c8)(x) * x^2  mod  (x^2 + 6x + 8)   over GF(256)/0x11D
```

Computation (a byte-wise LFSR, 9 steps; `gmul` is GF(256) multiply with reduction by 0x11D):

```
r0 = r1 = 0
for d in (0x08, c1..c8):  f = d ^ r0;  r0 = r1 ^ gmul(f, 6);  r1 = gmul(f, 8)
k1 = r0;  k2 = r1
```

**Verified here:** `N0CALL` + 2 spaces gives `63 B7`; 8 spaces gives `81 FA`, the same as `docs/p25-in-call-data.md:175-176`.
That is enough to generate the check octets **for the 12-octet `02 08` form only**.

| Question | Status |
|---|---|
| Check octets for 8 characters | Known (7 samples, 2 radios) |
| Octet 0 = `02` | Send as seen. Meaning unknown |
| Lengths other than 8 (octet 1) | **Unknown.** Always send `08` with space padding. Truncate longer names to 8 |
| Character set | ASCII seen. Send 0x20-0x7E only and replace anything else (`?` or drop). Whether receivers show lower case is unknown: try both on air |
| Alignment | Start with octet 0 in the first LDU1 after the HDU, as the portable does. Our receiver does not need this; a Motorola receiver might |
| Repetition | Back to back with no gap for the whole transmission (6 LDUs = 1.08 s per copy) |
| When the feature is off or the name is empty | Send `00 00`, as today. Not 8 spaces: a Motorola radio with no name sends spaces, but zeros are what every non-sending radio sends |
| The `82 88 F1 70 AA AA AA` message | Do not send. Meaning unknown |

### 4.3 Timing and length

- **Inside the voice only.** HDU, then the LSD in every LDU1/LDU2, then our plain TDU. We send no TDULC today
  (`build/current/core/p25/p25_call.c:356-358`; upstream `main` `p25_call.c:177`).
- **A press shorter than about 1.1 s carries no whole copy.** Our receiver needs one copy with an RS check, or two
  copies (2.16 s) as it stands. What a Motorola receiver needs is unknown.
- **Name length:** 8 characters. `settings_t.radio_name` holds up to 16 (`build/current/core/settings/settings.h:70`).
  An 8-character cut fits any amateur call sign.
- **Option B sizes, for reference** (**inferred** from #977's layout): payload = 7 + 2n + 2 bytes in 44-bit blocks,
  plus one header. Then:
  - 8 characters take 5 blocks, 6 LC words in all;
  - 14 characters take 7 blocks, 8 words;
  - as TDULCs, 8 words take 8 × 45 ms = 360 ms after the voice;
  - as LDU1 LC alternating with the normal word, they take 8 × 720 ms ≈ 5.8 s, which is too slow, and would compete
    with the position word for the same slots.

### 4.4 Encryption

- The OFB keystream in this tree skips 2 octets per LDU for the LSD (`build/current/core/p25/p25_call.c:51-52, 62-75`,
  `p25_aes.c:35`). The standard therefore leaves room to encrypt the LSD. **Whether a Motorola radio encrypts or
  expects an encrypted LSD name in an encrypted call is unknown.**
- Sending our name in the clear inside an encrypted call would reveal who is talking.
- **Proposal:** do not send a name on encrypted calls (`p25_call_tx_begin_enc`, `p25_call.c:407`) until this is
  tested. Our receiver's assumption that the LSD is clear in encrypted calls should be marked unverified in the spec.

### 4.5 Trunking and regulatory limits

- **Trunked (`CONFIG_P25_TRUNK`, our granted-channel transmit).** The LSD name could ride our inbound LDUs the same
  way. Whether the site passes the LSD on is unknown. The trunked alias that receivers display (0x90 in TDULC) is
  **inferred** to be created by the infrastructure, from its own alias database or provisioning. The subscriber cannot
  make the system send it by transmitting LC words. Transmit only on systems the user is licensed and authorized on;
  #977 itself keeps public-safety channels receive-only.
- **Amateur use of option B.** The 0x90 alias text is passed through a substitution table and a running transform: in
  effect, it is obscured. In the US, 47 CFR 97.113(a)(4) prohibits messages encoded to obscure their meaning, and
  97.309 expects publicly documented codes. The plain-ASCII LSD name (option A), documented in this repository, does
  not have this problem. This is a reading of the rules, not legal advice.

### 4.6 Where it hooks in

| Place (our tree / upstream `main`) | Change |
|---|---|
| `core/p25/p25.h:247-264`, `p25_call_tx_t` | Add `uint8_t lsd_msg[12]; uint8_t lsd_len, lsd_pos;` (about 14 B, in the engine's lent memory) |
| `core/p25/p25_call.c:326` (upstream `:159`), `static const uint8_t lsd[2] = { 0, 0 }` in `tx_unit` | Take the next two octets of `lsd_msg` cyclically when `lsd_len`, else `00 00`. `p25_ldu_lsd_put` already applies the LSD's own (16,8) code (`p25_unit.c:233`) |
| `core/p25/p25_call.c:364` `p25_call_tx_begin` | Take an optional name, or a `p25_call_tx_set_name(t, msg)` called before the HDU goes out. The encrypted variant at `:407` leaves the name off (4.4) |
| `core/p25/p25_lsd.c` | Add `p25_lsd_name_check(const uint8_t data[9], uint8_t k[2])` (RS parity) and make `p25_lsd_name_build` compute k1 k2 instead of taking them. The receiver can then accept one copy whose syndrome is zero, keeping two agreeing copies as a fallback if wanted |
| `core/p25/p25_engine.h:39-47` `p25_engine_cfg_t` and `p25_engine.c:217-243` `p25_engine_tx_prepare` | `cfg.tx_name[9]`. Build the message once per transmission |
| `core/radio/radio_p25.c:211` `radio_p25_params` (`:249` stored channel, `:263` VFO) | Fill `tx_name` from `sm->radio_name` (empty means the codeplug call sign), the same source as DMR's talker alias (`core/radio/radio_sm.c:2272-2276`) |
| Later, option B | A TDULC transmit state after `TX_TERM` using `p25_tdulc_put` (`p25_unit.c:293`), and an encoder that inverts #977's `p25_alias90.c` |
| Position, at the same time | The same LDU1 builder (`p25_call.c:334`) could alternate the normal LC with `p25_lc_position_build` (`06 90`) when "Send in calls" is on, closing README's "Ours sent: Not built" for P25. Open points: flag value and service-options bit 2 (doc 2.3, 5) |

### 4.7 Settings and UI

- **Which name.** `settings_t.radio_name` (My ID > Radio name), falling back to the codeplug call sign: the same
  string DMR sends. Show the 8-character cut in the setting's help line.
- **One switch for all modes** (project rule: one control does the same job in every mode). Today DMR's talker-alias
  transmit is a per-channel codeplug bit (`channel_t.alias_tx`, `CODEPLUG_ALIAS_TS1_TEXT`,
  `core/codeplug/codeplug.h:96-98`). Two choices:
  1. **Per channel, like DMR.** A P25 channel's "Talker alias" row sets the TS1 text bit, and the VFO follows a
     radio-wide default. This needs no new settings byte.
  2. **Radio-wide.** A "Send name in calls" toggle beside the location toggle "Send in calls", covering P25 and
     gating DMR's per-channel bits. `settings_t` has only 8 bytes left in its second page, so it would have to be a
     flag bit in an existing byte.

  Recommendation: option 1 now (no settings growth, matches CPS). Ask the user before adding a radio-wide toggle.
- **Default off.** It transmits identity data. Never on encrypted calls (4.4).
- **Home.** Nothing new on receive. On transmit, an optional "Name: N0CALL" in the talk-line details or the debug view
  (`p25.tx_name`).

### 4.8 Testing on the host

1. **Vectors.** RS parity for `N0CALL` and the blank name. Optionally the 7 private samples, run locally from the
   ignored `research/` folder and never committed.
2. **Round trip through our decoder.** Build a call with `p25_call_tx_*` and a name, feed every unit to `p25_call_rx`
   (the existing `nc_*` helpers in `tests/host/p25Test.c`), and check:
   - the name after the first copy (RS-checked) and its timing;
   - names of 0-8 and more than 8 characters, and non-ASCII input;
   - with the feature off, `00 00` in every LDU;
   - an encrypted call carries no name;
   - a single corrupted octet is rejected or corrected, as decided.
3. **Through the radio core.** In `radioCoreTestP25`, PTT with a radio name set, then decode the fake provider's
   symbols.
4. **Option B round trip through #977.** Encode with the inverse transform (Python sketch verified here), add the
   CRC, split into 44-bit blocks, feed `p25_alias90_lc` and expect `P25_ALIAS90_COMPLETE`. This only proves
   agreement with #977's reading.
5. **Bench (HIL).** Extend `test_p25_tx_off_air` so `tools/bench/p25tool.py` (or `tools/p25_sniff`) prints the LSD
   name from our own transmission.

### 4.9 What needs an on-air check with a Motorola radio

| Check | Why |
|---|---|
| A Motorola portable on a conventional direct channel receives our call with an LSD name: does it show it? Where, and after how long? | The central unknown: we have only seen the message *sent*, never shown on a receiver |
| The same with deliberately wrong check octets | Whether the receiver uses the RS check |
| A name shorter than 8 characters, lower case, a press under 1 s | Padding, character set, minimum copies |
| Through the Motorola repeater | The repeater passed LSD pieces unchanged (doc 3.1). Confirm with whole copies |
| Whether the receiving radio needs a personality setting to show it | Unknown |
| An encrypted call (clear LSD versus none) | 4.4 |
| Our own receiver against a real Motorola transmission (run a recording through `tools/p25_sniff`) | The collector has never seen a real transmission (doc 5.1) |

### 4.10 Known, inferred, untested

| Statement | Standing |
|---|---|
| LSD name layout, period and padding as sent by a Motorola portable | Known: own recordings |
| RS parity rule for the 8-character form | Known: 7 samples; re-verified here on the 2 published examples |
| Our TX path's LSD and LC hooks | Known: code read |
| A Motorola receiver displays an LSD name | Unknown |
| The 0x90 TDULC alias comes from the infrastructure | Inferred |
| The 0x90 cipher is invertible; CRC-16/GSM over identity and scrambled text | Verified here on #977's synthetic fixture only |
| The LSD is clear in encrypted calls | Unverified assumption |
| A4 is the TIA standard alias | #977's claim; not checked |

## 5. Recommendation

**Position: complement #977, don't compete with it.** #977 is far along (three review rounds done, waiting for a
maintainer bench test) and covers what we cannot: trunked 0x90 aliases, A4, and Recent. Our unique contribution is
the conventional LSD name and its check code, plus a transmit path.

Next steps, in order:

1. **Fix our own text now** (local, no GitHub). Update `p25_lsd.h:9-14` and the in-tree `docs/spec/p25.md` 4.2 to
   the RS formula. Fix README's P25 "stored contact" claim. Mark doc 7.5's 0x15-0x17 "standard alias" row as doubtful
   (contradicted by #977). Mark "LSD in the clear in encrypted calls" as unverified.
2. **Receiver improvement (local).** Accept a single copy whose RS syndrome is zero (name in 1.08 s), optionally
   correcting one octet. This is small, and it is the receive half of the transmit work.
3. **Transmit (local first).** Option A with per-channel control (4.6, 4.7), default off, no name on encrypted calls,
   host round-trip tests, then the on-air check list (4.9) with a Motorola radio. Consider sending the P25 position
   word in the same change under "Send in calls".
4. **Upstream, only when the user chooses to post** (nothing was posted). After #977 merges, offer:
   - "P25: read the name some radios send in the low speed data", reusing #977's `CONFIG_P25_ALIAS`,
     `p25_call_t.alias[15]`, alias event and Recent path;
   - later, a separate transmit PR.

   Before offering:
   - relicense the contributed code to MIT;
   - remove brand names ("a manufacturer-specific low speed data message");
   - remove dates from the docs;
   - state that the format came from the contributor's own receive-only recordings, with no decoder source.

   A small companion comment could point out that #977 ignores "Show talker alias", and that its user guide still
   mentions the removed cache and the 2 s wait.
5. **When the fork moves its pin past #977's merge,** re-fit `p25-alias.patch` onto #977. Use their switch and field
   size, add the LSD collector as an additional source in the same `alias_lc`/LSD branch of `p25_call.c` (ours
   `:167, 207-225`; theirs `:214, 234-250`), merge the `p25.alias` debug keys, and drop our duplicate UI path if
   theirs covers the call line. Check the RAM: #977's view fields are copied 5 times in `radio_view_t`.

**Risks:**

- **Clean room.** #977's 0x90 code credits a third-party decoder (Apache-2.0), and an earlier revision drew on GPL
  material (removed). If we build option B by inverting `p25_alias90.c`, we inherit that provenance. Permissive code
  is allowed by RadioFoundry's rules. Whether it is acceptable under this project's stricter rule is the user's call.
- **Regulatory.** Option B on amateur frequencies (4.5).
- **Interoperability.** Option A may be ignored by Motorola receivers. The only way to learn this is the on-air check.
- **Merge friction.** The same switch name and fields (section 0, point 4) mean a re-fit, not a clean apply.
- **RAM.** If #977 arrives with our fork, it costs about 784 B of RAM on the DM-32UV, where RAM is already the tighter
  budget.
