# DMR group monitor: plan

A screen that shows which members of a small, hand-picked group of DMR radios are in range, kept current by the
radio by itself. It is the DMR counterpart of Yaesu's Group Monitor (GM), built from DMR's radio check so that the
other radios need no special firmware.

**Status:** proposal, 2026-11-23. Nothing is written. Item 43 in [mode-gaps.md](mode-gaps.md).

**Why DMR and not YSF:** the YSF version (item 5) is blocked, because no description of Yaesu's GM messages was
found. The DMR version needs no reverse engineering: every part it sends is already in the firmware.

## What the user gets

- A list of up to 16 radios chosen for the outing (a hike, a convoy, an event team).
- For each: in range, no answer, or not checked yet; how long ago it last answered; the round-trip time.
- Later (phase 2): distance and bearing, when the other radio's position is known.

## Decisions so far

| # | Decision | Reason |
|---|---|---|
| D1 | Members are picked by the user, one ID at a time. The RadioID database only supplies the name shown beside an ID | The database is far too large to poll, and polling someone who did not agree is rude |
| D2 | Simplex channels only. The monitor will not start on a channel with a repeater offset and stops when the radio moves to one | Through a repeater, "in range" means in range of the repeater, not of the user. Each poll would key the repeater, and on a networked talkgroup would go out to every linked repeater |
| D3 | Presence is found with a radio check to each member in turn | The other radio answers by itself and needs no setting beyond "answer radio checks", which most DMR radios have on by default |
| D4 | Off by default; the user starts it and it stops at power-off | It transmits without PTT |

## What the firmware already has

Checked in the built tree (`build/current`) on 2026-11-23.

| Piece | Where | Note |
|---|---|---|
| Send a radio check, with retries | `dmr_signal_radio_check(dst)` in `core/dmr/dmr_data_api.h` | Tries up to 3 times |
| Result of a check | Events `DMR_DATA_EV_RADIO_CHECK_OK` and `_FAILED`; the UI gets `UI_EV_RADIO_CHECK` with the round-trip time | |
| Motorola and ETSI forms of the check | Setting `radioCheckEtsi` | Which form a given brand answers is to be found by trial |
| Answering other radios' checks | Setting "Answer radio checks", on by default | So two radios with this firmware see each other |
| Name for an ID | The ID database and the contact list | |
| A caller's position, with distance and bearing | `radio_view_t.heard` | Only when that radio sends position in a voice call |

**Not there:** asking another radio for its position. The firmware answers LRRP location requests
(`core/dmr/dmrLrrp.h` is the radio's side only) and does not send them.

## Phases

### Phase 1: presence

1. A member list of up to 16 IDs, kept in the settings record (appended at the end, as the record's rule requires:
   16 x 3 bytes).
2. A way to add a member: from a contact's or a heard station's actions, and by typing an ID.
3. A poller in the radio task: one member per turn, the whole list once per interval (choices: 2, 5, 10 minutes;
   default 5).
4. A "Group monitor" screen: the list, each member's state and the time since its last answer; start, stop, check
   now, remove.
5. The rules of D2 and D4, and the polite-transmit rules below.

### Phase 2: position

Open, to be chosen between when phase 1 works:

- **A.** Show distance only for members whose position was heard in a voice call. No new protocol work; often empty.
- **B.** Write the requesting side of LRRP and ask each member that answered. Works with Motorola-style radios that
  answer LRRP; more airtime per round.

### Phase 3: maybe

- A text message to all members in one action.
- An alert (beep, banner) when a member that was in range stops answering.

## Polite transmitting

- Never poll while a call is being received or the channel is busy; wait for it to clear.
- Never poll while the user holds PTT, and give PTT priority over a poll in progress.
- Skip a member that was heard on the channel within the interval: hearing them is proof enough.
- Space the checks of one round a few seconds apart, so a round does not block the channel.
- After a failed round for one member, do not retry that member until the next round.

Airtime estimate, to be measured: a check and its answer are a few bursts each, well under a second. Sixteen members
answering at once per 5 minutes is under 1 % of the channel. Members that do not answer cost more, because each is
tried 3 times.

## Cost

Estimates, before any code:

| Resource | Estimate | Room now |
|---|---|---|
| Flash | 3 to 4 KB (screen, poller, strings) | 77 KB free |
| RAM | about 0.3 KB (16 members: ID, state, last answer, round-trip time) | 2.7 KB free in the default image ([ram-report.md](ram-report.md)) |
| Settings record | 48 bytes | 472 now, which fills its second page: this would start a third |

RAM is the tight one. The member states must not go into `radio_view_t`, which is held in five copies; the screen
should read them through a call of their own.

## Open questions

| # | Question | How to settle |
|---|---|---|
| Q1 | Do common radios (Anytone, TYT, Hytera, Motorola) answer the Motorola form, the ETSI form, or both? | Try each against a radio; maybe remember the form per member |
| Q2 | Is the monitor tied to one channel, or does it follow the user across simplex channels? | Decide; one channel is simpler and matches how a group works |
| Q3 | What should happen with dual watch and scan running? | Likely: the monitor pauses while they run |
| Q4 | Should the list survive power-off, or be a per-outing list that is cleared? | Decide; the plan above keeps it |
| Q5 | Battery cost of a transmit every few seconds at the chosen power | Measure on a radio |
| Q6 | Does Yaesu block GM on repeater channels? | Its GM Edition manual; only matters as a precedent for D2 |

## Testing

- Host: poller order and timing, the busy-channel and PTT rules, the simplex rule, list edits, the settings record
  growing without losing older settings.
- UI simulator: the screen in each state, on the small and the large display.
- On the air: two radios with this firmware first, then one radio of another brand (Q1).

## Not in this plan

- The YSF version of GM (item 5), which waits for captures of two Yaesu radios.
- Any use through repeaters or networks.

## Log

| Date | Change |
|---|---|
| 2026-11-23 | First version, from the discussion of Yaesu GM and DMR radio check |
| 2026-11-25 | Cost table updated after the fork's update: less flash free, the settings page is full |
