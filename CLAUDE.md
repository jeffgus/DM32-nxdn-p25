<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Notes for coding agents (this branch)

This repository builds DM-32UV firmware as RadioFoundry at a pinned commit plus a patch series in
`integration/current/`. The upstream fork (`origin`, donttellmeimcute/DM32-nxdn-p25) adds D-STAR, YSF, M17 and
more; this branch (`jeffgus` remote) adds a series of its own on top. Read these before working:

| File | What it holds |
|---|---|
| [docs/agent/state.md](docs/agent/state.md) | Where things stand: branches, tree ids, sizes, open tasks and reminders |
| [docs/agent/patch-workflow.md](docs/agent/patch-workflow.md) | How to change, build, test and re-fit the patch series, and the traps met so far |
| [docs/agent/features.md](docs/agent/features.md) | What this branch's patches add, and the design rules the owner set |
| [docs/agent/feature-status.md](docs/agent/feature-status.md) | Our features against the fork: what it lacks, has as overlays, PRs in flight; update when a fork PR changes state |
| [docs/agent/upstream-radiofoundry.md](docs/agent/upstream-radiofoundry.md) | Plan and rules for pull requests to RadioFoundry |
| [docs/agent/p25-soft-id.md](docs/agent/p25-soft-id.md) | P25 caller name (Soft ID): what is known, and the transmit design |

To brief a sub-agent, point it at the file for its task and at `docs/agent/patch-workflow.md`; state the hard rules
below in the brief.

## Hard rules

1. **Never push to `origin`.** Its push URL is disabled on purpose. Push only to `jeffgus`
   (jeffgus/DM32-nxdn-p25), branch `research/network-link` (the default branch) and the working branch.
2. **Commit only when the owner asks.** End commit messages with the attribution lines the session gives.
3. **Clean room.** Never open, read or search GPL or other radio firmware source or dissectors: OP25, DSD/DSD-FME,
   SDRTrunk, MMDVMHost, OpenRTX, CHIRP, Wireshark. RadioFoundry's own MIT code is allowed.
4. **Privacy.** The owner's name, email, radio IDs, call signs, hotspot address and positions never go to an external
   service or into a tracked file (beyond the copyright lines already there). `research/p25-capture/` holds private
   recordings: describe them only in aggregate. Sample data uses Q-prefix call signs, which are never issued.
5. **No transmitting** and no touching a connected radio without the owner.
6. Host tests for new behavior, spec and user docs updated, SPDX headers on new files, zero new warnings, every
   `TR()` string translated (es, fr, it, zh; zh only with glyphs `tools/i18n.py --check` accepts).
7. **Opening PRs, forking repos or posting anywhere public needs the owner's go-ahead each time.**
