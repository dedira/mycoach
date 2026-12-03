# 0026: Water-polo sessions are added, listed and corrected in the activities table

- **Status:** Accepted
- **Date:** 2026-12-03
- **Related needs:** N-02, N-04, N-07, N-12; journey J-03
- **Related:** AC-324 to AC-329; issue #144; ADR 0015 (efforts tapped in the debrief), ADR 0020 (any activity can be rated again), ADR 0023 (an activity can be removed)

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

- **The form.** Effort (1 to 10) and duration (minutes, above 0) are both required. The day is today by default, and never after today. The kind is practice or match.
- **Recorded by code, no model.** The web app draws the session's identifier, so the same form sent twice is recorded once, as a tap is (ADR 0015). The identifier is kept on every fact of that session, and the load counts the facts sharing it as one session, apart from any other report of its day: a practice and a match the same day are two rows and two loads, and a session added in the table never merges with one told in the chat (both rows show, the athlete removes one).
- **Sessions told in the chat.** The model also says, for a water-polo session, whether it was a practice or a match, when the message says it. The water-polo reports told in the chat on one day stay one session, as before, its kind the latest one said. The row reads "Water-polo practice", "Water-polo match", or "Water-polo" when no message said; a duration or an effort no message gave shows as unknown, and the debrief keeps asking for it.
- **Correction.** From its row, the athlete changes the duration and the effort. The correction is recorded as a new report of the same session, under its own identifier drawn by the web app, and the latest wins in the load, as for a rating (ADR 0020). The message the session came from is never rewritten.
- **Removal.** From its row, the session leaves the load with every report of it; they are kept apart in the journal, as any removed fact is. "Undo" stays for ten seconds and records them again, as for an activity (ADR 0023); nothing brings them back otherwise.
- **Listing.** The activities page lists the reported water-polo sessions of the days it covers beside the recorded activities, and gives the duration of the latest one, which the form starts from.
- **No replanning.** Adding, correcting or removing a session asks for none: the coach reads the new load at its next replanning.

## Consequences

- The facts list shows each added session and each correction as a fact, as it shows each rating.
- A session added in the table and the same one told in the chat both count until the athlete removes one: the coach does not guess that two reports are one session.
- Every message extraction is recorded again against the model, since the request it sends changes.
- Other sports played without a watch (a swim or a strength session) can follow the same form; listing every reported session whatever its sport is a follow-up to decide.
