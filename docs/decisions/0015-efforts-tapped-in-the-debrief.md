# 0015: An effort tapped in the debrief is a fact of its own, recorded without a model

- **Status:** Accepted; which activities a tap reaches, and the refusal of a second rating, superseded by ADR 0020
- **Date:** 2026-11-29
- **Related needs:** N-06, N-07
- **Related:** AC-308, AC-309; ADR 0007 (the back-end API), ADR 0008 (concurrent writes), ADR 0014 (the API as the only entry point)

> **TL;DR**
> - Tapping an effort on an activity of the debrief calls `POST /efforts`, which records a reported session of that activity's day and sport, with the effort, by code: no message, no model.
> - The fact names its source with the tap's identifier, drawn by the web app, in place of a message identifier. The same tap sent twice is recorded once.
> - The facts list shows it and can remove it like any other; the chat, which shows messages, does not.

## Context

The debrief lists the recorded activities of the last 7 days whose effort is unknown, each with the ten efforts of the scale, and asks for them in one question. Until now an effort reached an activity only through a message: the model extracted a reported session with an effort, and the load matched it to the activity by day and sport family. The buttons were a mock. Rating an effort is computable: the activity, its day and its family are known, and the effort is the button tapped, so a model adds cost and a chance of error for nothing.

Every fact so far comes from a message, and holds that message's identifier. A tapped effort comes from none.

## Options considered

1. **A fact of its own, named by the tap.** The route records a reported session whose `message_id` is the tap's identifier. Pros: no message the athlete did not write; the fact goes through the same journal, load matching, facts list and removal. Cons: `message_id` names a tap for these facts, and no message carries their words.
2. **A message written by the code.** The tap also records a message such as "RPE 5 pour le vélo de vendredi dernier" and its fact, processed without a model. Pros: everything existing works as is. Cons: the chat history (planned) would show a message the athlete never typed.

## Decision

Option 1, chosen by the athlete on 2026-11-29.

- `POST /efforts` takes `tap_id`, `activity_id` and `effort` (1 to 10). It only rates an activity the debrief asks about (404 otherwise), and records a reported session of its day, with its own sport when the athlete can name it, otherwise the sport recorded for its family (`TAPPED_SPORTS`), so the load matching reaches it as an answer would.
- The write lock is held from reading the journal to recording the fact. A tap whose identifier already recorded the same effort on the same activity's day and family answers that fact again (`recorded: false`); one that recorded another effort, activity or fact answers a conflict, and so does one whose effort the athlete removed since, so a late retry never records it again.
- The web app draws a new identifier for each tap, and keeps it when the same effort is tapped again after a failed send. When a tap is refused because the activity was rated meanwhile, it reads what is due again, so the row leaves.

## Consequences

- An effort is recorded in one tap, at no model cost; the debrief, the load and the week checks read it at once.
- `message_id` holds a message or a tap identifier: a fact whose source is not among the messages came from a tap.
- An activity that shares its day and family with another, or whose family mixes sports, still cannot be rated, in one tap or in a message: it stays apart in the debrief.
