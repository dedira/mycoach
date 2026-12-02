# 0024: The brief of the day follows the plan, and its sessions can be said done, skipped or replaced

- **Status:** Accepted
- **Date:** 2026-12-02
- **Related needs:** N-03, N-09, N-12
- **Related:** AC-300, AC-315, AC-316, AC-317; ADR 0018 (the week replanned as it goes), ADR 0022 (the coach replans by itself); issue #97

> **TL;DR**
> - The daily view opens on the brief of the day: today's sessions in the latest version of the week, why each is there, how to run it, what was done or announced today, and the week's intent.
> - Each session still planned can be said done, with its effort in one tap, skipped, or replaced by something else told to the coach in the chat.
> - A session skipped is a new fact: only that session falls, and the coach plans the rest of the week again without putting it back on its day.

## Context

The week strip showed each session's description from today on, but nothing said what today held, why, or let the athlete act on it. A session skipped that nobody reports still looked planned (ADR 0018). The coach now replans by itself after a change that departs from the plan (ADR 0022), so a tap on the brief can drive it.

## Options considered

The athlete chose on 2026-12-02.

1. **What "skipped" means.** Only this session falls, as a new kind of fact (chosen); or the athlete cannot train today, recorded as the existing unavailable day. Skipping one session must not close the day to another.
2. **What "done" does.** Done and the effort in one tap (chosen); or done only, the effort waiting for an activity's debrief, which never comes without a watch.
3. **What "something else" does.** Opens the chat with "Today, instead: " to complete (chosen); or a small form of sport, duration and intensity. A message is more flexible and is understood as any other.

## Decision

- `GET /api/v1/today` adds `brief`: the latest version of the current week for today, each session with its place, band, purpose, description and state (planned; done once a session of its family is recorded or reported today, the sessions done matched to the planned ones of their family one each, in the plan's order, first to those not skipped; skipped once said so, unless more sessions of its family are done than the others), today's commitments, what was done and announced today, the rationale and the goal; `null` when the week has no plan.
- `POST /api/v1/today/sessions/done` (tap, version, place, effort) records a reported session of today, of the planned sport and duration, with the effort; `POST /api/v1/today/sessions/skip` (tap, version, place) records a `SkippedSessionFact`, named by its sport and part of the day, so another session of its family that day stays. Both are recorded by code, once per tap identifier: a tap sent again is answered with what it recorded, even after the replanning it caused; a tap whose fact was removed is refused; a new tap is refused when the version it names is no longer the plan.
- A skip is taken back by a session of the same day and sport announced after it, as when the athlete says in the chat they do it after all; a session reported done does not take it back, since it may be another one of that sport.
- A session skipped from the days to come is a fifth trigger of the replanning by itself (ADR 0022). The replanning context lists the skipped sessions, and a new version that plans a session of that sport again in that part of that day goes back to the model.
- "Something else" opens the chat tab with its box holding "Today, instead: ", focused; nothing is sent until the athlete completes it.

## Consequences

- A session said done with an effort in its band changes nothing else; outside its band it replans, as any rated effort does.
- The replanning answers were recorded again, and a third replanning scenario, after a skip, was recorded.
