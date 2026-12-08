<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Pull requests to RadioFoundry

RadioFoundry (github.com/RadioFoundry/RadioFoundry, MIT) is the base of the fork we build on. The owner wants as many
of this branch's mode-independent changes as possible offered upstream, so they stop needing re-fits. A local
checkout is at `../RadioFoundry (a sibling checkout of this repository)`.

## Plan, smallest first

| # | PR | State |
|---|---|---|
| 1 | Units setting (metric/imperial) | Being prepared on local branch `settings-units`; not pushed |
| 2 | Repeater list: format, importers, Tools > Repeaters with Try and Add (without the D-STAR route) | Later |
| 3 | Networks, split: network/directory files and `net_write.py`; the channel editor's Network row; DMR/P25/NXDN link, unlink and status | Later |
| 4 | P25 caller position (MFID 0x90 LCF 0x06) | Later |
| 5 | P25 caller name in the low speed data, receive and transmit (Soft ID) | After on-air confirmation; see below |
| — | Possibly: the DMR part of the caller line; `uiSim --live` | Maybe |

Stays in this fork: D-STAR and Wires-X/Fusion link control, M17 and YSF interactive features, anything that needs
modes RadioFoundry has not merged (D-STAR #809, YSF #833/#999, dPMR #868 are open PRs there).

## Rules

- **The owner approves each public step**: forking under their account, pushing, opening a PR, commenting. Show the
  PR text first.
- **License.** RadioFoundry files carry `// SPDX-License-Identifier: MIT` and
  `// Copyright (c) 2026 The RadioFoundry Authors`; new files get exactly that. Our own files here are
  GPL-3.0-or-later; the owner (their author) offers the upstream copies under MIT, a dual license. Edits to existing
  MIT files are MIT already (Units). Code written by others (the fork's author, other contributors) cannot be
  relicensed by us: a PR contains only our code and RadioFoundry's.
- **No brand names** in code and docs ("MFID 0x90", not the maker), as RadioFoundry's reviewers asked of #977. The owner
  agreed: the Soft ID PR title does not name Motorola; the PR text says it was tested with Motorola radios. Suggested
  title: "P25: caller name in the low speed data (Soft ID) for conventional channels".
- RadioFoundry's own rules (`AGENTS.md` there): clean room, generic first (`core/` never names a radio), a host test
  for new behavior, a `uiFlowTest` flow for each new screen, spec and user docs, US English, zero warnings,
  translations in every catalog, `JOBS=8 tools/ci.sh` ends with "all checks passed", say "untested" for anything not
  checked on a radio, remove `build/ci` afterwards.
- Each PR is rebuilt on RadioFoundry's current main, not copied: our patches sit on an old pin.

## RadioFoundry fixes in this build

Our RadioFoundry pin (`e89121e9`, 2026-11-17) predates most DM-32UV fixes upstream. Where a later RadioFoundry fix is
in the image, it came one of two ways:

| RadioFoundry PR | How it is in | Patch |
|---|---|---|
| **#1377** (open): DM-32UV digital transmit signal (DMR, NXDN, P25) | **Pulled in by this branch, by hand.** The only RadioFoundry PR we ported ourselves | `pr1377-dm32-tx.patch` (our series) |
| **#1156** (merged 2026-11-26): FD6818 TX words, set-up B ("Board B", the newer RF section) | Through the upstream fork: donttellmeimcute ported its set-up B changes (0x7D = E92C, the 0x28 receive gate, the old 0x50 TX sequence removed) and added a DMR 0x48 level fix; we got them by merging the fork (`1dd05d4`). This is what made Board B radios heard on transmit | the fork's `dec02-radio-cps.patch` (`edc1b90`), `dec05-radio-fixes.patch` |

When telling users what changed, credit #1377 to this branch and the Board B fix to RadioFoundry #1156 via the fork.

## Related upstream work

- **#977** (open, P25 talker aliases): decodes the A4 two-part alias and the MFID 0x90 multi-block alias from link
  control; does not read the low speed data. Complements ours; collides with our `CONFIG_P25_ALIAS` names. Full review:
  `docs/p25-soft-id-pr977-review.md`. Plan: build on it, offer our low-speed-data receive and transmit after it.
- **#1377** (open, DM-32UV digital TX signal fixes, large measured eye improvement): watched until 2026-12-16 or merge.
