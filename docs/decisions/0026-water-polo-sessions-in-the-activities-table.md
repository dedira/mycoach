# 0026: Water-polo sessions are added, listed and corrected in the activities table

- **Status:** Accepted
- **Date:** 2026-12-03
- **Amended:** 2026-12-03, a duration over three hours asks the athlete to confirm it before it is saved (AC-333, issue #155).
- **Related needs:** N-02, N-04, N-07, N-12; journey J-03
- **Related:** AC-324 to AC-333; issue #144; ADR 0015 (efforts tapped in the debrief), ADR 0020 (any activity can be rated again), ADR 0022 (the coach replans by itself), ADR 0023 (an activity can be removed), ADR 0024 (the brief of the day can be acted on)

> **TL;DR**
> - An "Add a water-polo session" button in the activities table records a practice or a match with its day, duration and effort, by code, without a model.
> - Water-polo sessions told in the chat are listed as rows too, as practice, match or plain "Water-polo".
> - Each row can be corrected (duration and effort, the latest winning) and removed, with Undo for ten seconds.
> - Water-polo only: other sports played without a watch stay a follow-up to decide.

## Context

Water-polo is played without a watch: no heart rate, no duration, no activity on the platform. A session reached the coach only when the athlete mentioned it in the chat ("water-polo 60 min, hard"). It counted in the load, but the activities table listed only recorded activities, so the athlete could neither see it nor correct a wrong duration or effort, except by removing the fact in the facts list and writing again.

The POC scope lists activity input by import, with a description in natural language as a fallback. A form is a third way in, so it needs this record.

## Options considered

The athlete chose on 2026-12-03.

1. **Entry.** An "Add a water-polo session" button in the activities table, with the sessions told in the chat listed as rows too (chosen); practice days pre-filled as rows to confirm (waits on Q-18, the practice schedule); both; or the chat only. The button costs one tap when it is needed, and needs no schedule the coach does not have yet.
2. **Scope.** Water-polo only (chosen), or any sport played without a watch. Water-polo is the athlete's only regular session without a device.
3. **Kind.** A practice or a match told apart (chosen), or a single "water-polo". The load still comes only from effort x duration (sRPE): the kind is what the athlete sees and what the coach can read later.
4. **Duration.** Pre-filled with the duration of the latest reported water-polo session, empty the first time, moved by 5 minutes with minus and plus, or typed (chosen); always typed; or a fixed default. A practice lasts about the same each week, so the usual case is two taps.

## Decision

- **The form.** Effort (1 to 10) and duration (minutes, above 0) are both required. The day is today by default, and never after today: the athlete's own calendar day, which the server checks on its clock, set to the athlete's time zone like every other day it counts. The kind is practice or match.
- **The duration it starts from.** The latest reported water-polo session that still counts, with a known duration, by day, then by the order its reports were recorded; empty when there is none. Minus and plus move it by 5 minutes, never below 5.
- **An unusual duration.** A duration over 180 minutes, from the form or a correction, is saved only once the athlete confirms it, so a typo such as 900 for 90 minutes does not count in the load unnoticed. It is never refused: the athlete chose on 2026-12-03 a confirmation at three hours, above a long practice or a match with its warm-up. No sourced reference gives a longest water-polo session, so this is a check of the form, not a coaching rule: a duration told in the chat is not asked about, and the server still only refuses more than a day. A correction keeping a duration already recorded is not asked about again.
- **Recorded by code, no model.** The web app draws the session's identifier, so the same form sent twice is recorded once, as a tap is (ADR 0015). The session identifier is kept on every fact of that session, and the load counts the facts sharing it as one session, apart from any other report of its day: a practice and a match added the same day are two rows and two loads, and a session added in the table never merges with one told in the chat, or said done in the brief of the day (ADR 0024): both rows show, and the athlete removes one.
- **Sessions told in the chat.** The model also says, for a water-polo session, whether it was a practice or a match, when the message says it. The water-polo reports told in the chat on one day stay one session, as before, its kind the latest one said; a water-polo session said done in the brief of the day joins them, as it already does in the load. The row reads "Water-polo practice", "Water-polo match", or "Water-polo" when no message said; a duration or an effort no message gave shows as unknown, and the debrief keeps asking for it. Having no session identifier, such a row is named by its day.
- **Correction.** From its row, the athlete changes the duration and the effort. The correction is recorded as a new report of the same session: it keeps the session identifier, or for a row told in the chat its day, so it joins that session, and the latest wins in the load, as for a rating (ADR 0020). It also carries a correction identifier of its own, drawn by the web app, so the same correction sent twice is recorded once. The message the session came from is never rewritten.
- **Removal.** From its row, the session leaves the load with every report of it: those sharing its session identifier, or for a row told in the chat the water-polo reports of its day without one, and the reports without sport the load gives it. They are kept apart in the journal, as any removed fact is. "Undo" stays for ten seconds and records them again in their original order, so a correction still wins over the report it corrected, as for an activity (ADR 0023). The web app draws the removal's identifier, so a removal sent again removes nothing, even once undone. Undo names the removal, never the reports, so only what that removal took out comes back, and all of it. Sent again, Undo records nothing, also once one of its reports was removed again elsewhere. It is refused once the session would no longer be the one removed: reported again meanwhile, so an older report never wins over a newer one, or joined by a report without sport told since. Nothing brings them back otherwise.
- **Listing.** Each page of the activities lists, beside its recorded activities, the reported water-polo sessions of the days it covers: page 1 every day from today back to its oldest activity, each next page down to its own oldest activity, the last page every day before. A day shared by two pages belongs to the newer one, so each session is listed once. Without any recorded activity, the one page lists them all. The page also gives the duration the form starts from.
- **No replanning.** Adding, correcting or removing a session asks for none: the coach reads the new load at its next replanning. The athlete chose this on 2026-12-03 as an exception to ADR 0022, which replans by itself after a session out of plan or an effort out of band told in the chat or tapped: a session entered in the form replans nothing, even a hard match the day before planned intervals.

## Consequences

- The facts list shows each added session and each correction as a fact, as it shows each rating.
- A session added in the table and the same one told in the chat, or said done in the brief, both count until the athlete removes one: the coach does not guess that two reports are one session.
- A hard match added from the form leaves the rest of the week as planned until the next replanning, where the same match told in the chat would plan it again by itself (AC-201). Bringing the form under ADR 0022 is a follow-up to decide (issue #149).
- Every message extraction is recorded again against the model, since the request it sends changes.
- Other sports played without a watch (a swim or a strength session) can follow the same form; listing every reported session whatever its sport is a follow-up to decide.
