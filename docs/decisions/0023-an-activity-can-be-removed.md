# 0023: An activity can be removed from the activities table, and the removal undone at once

- **Status:** Accepted
- **Date:** 2026-12-02
- **Related needs:** N-06, N-12
- **Related:** AC-313, AC-314; ADR 0015 (efforts tapped in the debrief), ADR 0020 (any activity can be rated again)

> **TL;DR**
> - A trash button on each row of the activities table removes the activity, with the efforts the athlete gave it; it no longer counts anywhere.
> - "Undo" stays for ten seconds and brings both back as they were.
> - A later fetch of its day imports it again, without those efforts: a removal does not outlive the activity platform.

## Context

An activity recorded by mistake, or a duplicate, counted in the load, the debrief and the week with no way to take it out. The activity platform is the source of the recorded activities: the coach keeps a copy of each one it fetches.

## Options considered

The athlete chose on 2026-12-02.

1. **When the platform sends it again.** It comes back at the next fetch of its day (chosen); or it stays removed, the coach keeping a list of removed activities. Coming back keeps the platform the source of truth and needs no list to manage; a removal is for a mistake to clear now.
2. **How a removal is confirmed.** At once, with Undo for a few seconds (chosen); a confirmation asked in the row first; or at once without any. Undo costs no extra tap for the usual case and recovers a slip.
3. **The efforts given to it.** Removed with it (chosen), or kept as a session reported alone that day, which would then count without the activity.

## Decision

- `POST /api/v1/activities/{activity_id}/removal` moves the activity's stored payload to `data/<source>/removed/`, with the reported sessions that reach it, found the way the load matches reports to activities (`load.reports_reaching`), and removes those from the journal as any removed fact is kept in its file. Sent again, it removes nothing.
- `POST /api/v1/activities/{activity_id}/restore` puts the payload back and records those reports again. Sent again, or after the activity was fetched again, it brings nothing.
- A fetch that stores the activity again clears its removed copy, so Undo no longer applies.
- The web app shows a trash button per row and, once removed, "Removed <activity>, with the effort given to it." with Undo for ten seconds; both read the activities, the facts, the week and the debrief question again.
- Neither a removal nor its undoing asks for a replanning: putting back what was there must not cost a paid call.

## Consequences

- The removed copy stays in the data folder until the activity is brought back or fetched again; it is personal data, outside the repository like the rest.
- Undo lives in the open view: once the view is reloaded or ten seconds passed, only a fetch brings the activity back, without its efforts.
- Both operations resume after a crash: the copy is written first and deleted last, a fact is removed only while the journal holds it and recorded again only when it no longer does. Facts brought back are recorded at the end of the journal, in their own order, which changes nothing the coach reads.
- A removed activity's day may show nothing done, as if the session was skipped.
