# 0020: Any activity a rating can reach can be rated, or rated again, the latest effort winning

- **Status:** Accepted
- **Date:** 2026-12-01
- **Related needs:** N-06, N-07
- **Related:** AC-308, AC-310, AC-312; ADR 0015 (an effort tapped in the debrief), ADR 0019 (the design prototype)

> **TL;DR**
> - `POST /efforts` now rates any recorded activity a rating can reach, however old and whatever its effort source, not only the ones the debrief waits for.
> - A new rating of an activity already rated is recorded, and the latest one wins in the load. It used to be refused (AC-310 changes).
> - The daily view lists every recorded activity with its effort, so the athlete can correct any of them in one tap.

## Context

ADR 0015 let the athlete tap an effort on the activities the debrief waits for: those of the last 7 days whose effort is unknown or estimated. Once rated, an activity left the debrief, and a second tap was refused. The new daily view of the design prototype (ADR 0019) replaces the debrief with a table of every recorded activity, each with its effort badge; the athlete wants to correct a rating given too fast, or rate an older activity, from that badge.

The load already takes the latest rated report of a session: an effort told twice counts once, the latest winning.

## Options considered

1. **Rate again by recording a new fact (chosen).** The route accepts any activity a rating can reach and records a new reported session; the load takes the latest. Pros: no new mechanism, the facts list shows every rating and can remove any. Cons: the journal keeps the earlier rating as a fact, and the order is the order in which facts are recorded.
2. **Replace the earlier rating.** The route removes the earlier tap's fact, then records the new one. Pros: one fact per activity. Cons: a rating given in a message is part of that message's facts, and removing it rewrites the message's record; more writes for the same load.
3. **Keep the refusal.** Correcting means removing the fact in the facts list, then tapping again. Pros: nothing to build. Cons: two steps and two places for a simple correction; the athlete chose against it on 2026-12-01.

## Decision

Option 1, chosen by the athlete on 2026-12-01.

- A rating reaches a recorded activity alone of its sport family that day, in a family of one kind, whatever its day and effort source. Any other activity is still refused (404).
- The tap identifier rules of ADR 0015 are unchanged: the same tap sent twice is recorded once, and a tap whose effort was removed is refused.

## Consequences

- A tap from a view not read again since replaces an effort given meanwhile, from another tab or the chat: the athlete's latest tap wins, which is the intent of a correction.
- The latest fact recorded wins, not the latest the athlete sent: a message still being processed when the athlete taps records its effort after the tap, and wins. Rare, and visible in the table, which reads the activities again.
- A tap sent again after a lost answer is answered with the fact it recorded first, even when a later rating now wins: the view says the effort sent, then reads the activities again and shows the one that counts.
- ADR 0015's refusal of a tap on an activity rated meanwhile, and the web app's reading again of what is due after it, apply now only to an activity no rating can reach.
- The activities table replaces the debrief card of the daily view: the single question and its example answer are still served by `GET /today` and verified through the API (AC-301, AC-306, AC-307), but no screen shows them until the chat asks them (issue #105, since built: the chat of the daily view opens on them, AC-306 and AC-307).
