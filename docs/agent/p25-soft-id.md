<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# P25 caller name (Soft ID): what is known and the transmit design

Sources: `docs/p25-in-call-data.md` (our findings from private recordings), `docs/p25-soft-id-pr977-review.md` (the
comparison with RadioFoundry PR #977, with file:line citations), `integration/current/p25-alias.patch` (receive) and
`integration/current/p25-alias-tx.patch` (one-copy receive, transmit).

## Two forms, two kinds of system

| Form | Where | Who decodes it |
|---|---|---|
| Low speed data (LSD) name, 8 characters | Conventional channels: the portable repeats it in the LSD during the call | Ours (`p25-alias.patch`); we also send it (`p25-alias-tx.patch`) |
| MFID 0x90 multi-block alias, scrambled, CRC-16 | Trunked systems: link control, mostly in terminators; probably created by the system, not the radio | RadioFoundry #977 |
| "A4" two-part alias, 14 ASCII, no check | Link control; #977 calls it the TIA-102.AABF-D-2 alias, unverified (A4 is a maker's ID) | #977; no on-air evidence |

The TIA standard is paywalled; nobody here has read its alias clauses. Keep ours even after #977 merges: it is the only
decoder of the conventional form.

**On-air facts:** the owner saw two Motorola HTs show each other's Soft ID on direct simplex (2026-12-03), so a
Motorola receiver does display the LSD name (inferred: simplex has no infrastructure to add one; recorded in
`docs/p25-in-call-data.md` 3.1). Models and firmware: still to be collected (a pending reminder in
[state.md](state.md)). Only the 8-character form has been seen.

## The message

```
octet  0    1    2 .. 9                          10  11
       02   08   c1..c8  ASCII, right-padded with spaces   k1  k2
```

- 12 octets, two LSD octets per LDU, so one copy per 6 LDUs (1.08 s), repeated back to back from the first LDU1
  after the HDU for the whole transmission. A blank name is 8 spaces; a radio sending nothing sends `00 00`.
- Check octets: Reed-Solomon parity over GF(256) with field polynomial 0x11D, generator x² + 6x + 8 = (x+2)(x+4),
  over the 9 octets `08 c1..c8` (octet 0 not covered, no constant). Byte-wise:
  `r0 = r1 = 0; for d in (08, c1..c8): f = d ^ r0; r0 = r1 ^ gmul(f, 6); r1 = gmul(f, 8); k1 = r0; k2 = r1`.
  Worked examples: `N0CALL` + 2 spaces gives `63 B7`; 8 spaces gives `81 FA`. Found from 3 samples, confirmed on 4 more
  (2 radios).
- Unknown: why octet 0 is outside the check; other lengths; what makes a radio send the 7-octet `82 88 F1 70 AA AA AA`
  message instead (never send that); whether receivers correct errors with the parity; whether encrypted calls carry
  the LSD encrypted (our OFB code reserves 2 keystream octets per LDU for it).

## Receive (built; `p25-alias` + `p25-alias-tx`)

`core/p25/p25_lsd.c` finds `02 08` at any octet and accepts a name from **one whole copy whose check octets are
right** (recomputed parity matches: a zero syndrome), 1.08 s from the header. The two-copy rule is gone (no
fallback): every one of the 7 samples from 2 radios fits the code, and a copy with any one octet wrong fails both
check octets (distance 3). LSD octets that failed their own (16,8) code and lost LDUs still drop the copy in hand.
Gated by **Show talker alias**. Home shows the sent name first and a stored contact's name in the ID's place.

Stale text fixed with the transmit patch: `p25_lsd.h`, the in-tree `docs/spec/p25.md` (check formula, contact
lookup), the user guide, `docs/p25-in-call-data.md` 5.1 and 7.5 (marked doubtful), `docs/mode-gaps.md`,
`tools/p25_sniff`. The README's stored-contact claim was right: `radio_sm.c` looks the P25 source up in the contacts
(`air_src_name`); the docs that said otherwise were wrong.

## Transmit (built in `p25-alias-tx.patch`; never on the air)

| Item | As built |
|---|---|
| Where | `p25_call_tx_name` (`core/p25/p25_call.c`) after `p25_call_tx_begin`: each LDU takes the next two octets of the 12-octet message; `lsd_msg[0] == 0` keeps `00 00`. The engine calls it with `cfg.tx_name` for clear calls only |
| Name | `radio_sm_t.radio_name` (the settings' override, else the codeplug call sign: what DMR sends as talker alias), handed over by `radio_p25_set_name` in `apply_prefs`. First 8 characters, space padded, outside 0x20-0x7E sent as `?` (`p25_lsd_name_message`) |
| Alignment | Octet 0 in the first LDU1 after the HDU; each transmission starts at octet 0 |
| Switch | Per channel: the record's DMR talker alias bit for timeslot 1 (`channel_t.alias_tx & CODEPLUG_ALIAS_TS1_TEXT`, flag byte 1 bit 1). The P25 base record (DMR receive-only stand-in) already stores and round-trips it, so no new storage; a DMR reader sees a receive-only channel and sends nothing. Off by default. Channel editor row **Talker alias** on stored and new P25 channels (`ui_menus.c` `ced_build`), translated. Not in the VFO, a mode changed for now or trunked channels |
| Feature switch | `CONFIG_P25_ALIAS` (no separate TX switch): transmit costs about 360 B flash and 8 B static RAM |
| Off, empty name, encrypted | `00 00` (encrypted: until it is known whether the LSD is encrypted too) |
| Trunked | Not sent: whether a site passes the LSD on is unknown |
| MFID 0x90 alias transmit | Not planned: header fields unknown, probably system-sent, and its scrambled text is a likely problem on amateur frequencies (47 CFR 97.113(a)(4); not legal advice) |
| Short presses | Under about 1.1 s no whole copy goes out (user guide says so) |
| Tests | `p25Test` (check octets, collector, `testCallTxName` incl. round trip), `radioCoreTestP25` (`test_p25_alias_tx`, the encrypted case in `test_p25_aes`), `uiFlowTest` (the row, saved bit via `saved_alias_tx`) |

Open for the owner: the exact row label ("Talker alias", reusing DMR's term); whether a channel saved from P25 back
to DMR should keep the bit (it does: the same bit means TS1 talker alias there); sending in trunked calls; on-air
check with a Motorola radio (both directions).

## After on-air confirmation

Offer RadioFoundry one PR with receive and transmit. Title without the brand, e.g. "P25: caller name in the low speed
data (Soft ID) for conventional channels"; the PR text says it was tested with Motorola radios (the owner agreed).
Code under MIT. See [upstream-radiofoundry.md](upstream-radiofoundry.md).
