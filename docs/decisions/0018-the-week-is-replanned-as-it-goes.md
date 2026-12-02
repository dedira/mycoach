# 0018: The current week is planned again as it goes, and a new version applies at once

- **Status:** Accepted
- **Date:** 2026-12-01
- **Related needs:** N-02, N-03, N-06, N-12
- **Related:** AC-111, AC-112, AC-113, AC-114, AC-121; issues #95, #96, #97; supersedes the acceptance step of issue #64

> **TL;DR**
> - The rest of the current week can be planned again: the days already past, and today once a session is done, stay as they were, and what was done in them counts in every rule in place of what was planned.
> - A new version becomes the plan at once, with the days it changed and the coach's reason. Earlier versions stay stored, so a change can be undone. AC-113 and AC-114 (accept or decline first) are deprecated.
> - The athlete asks for it with "Replan this week" (#95); the coach will also do it by itself after a change that touches the days to come (#96).

## Context

Only next week could be proposed. Once a week started, its plan stayed as it was, whatever the athlete recorded: an indoor ride announced in place of today's run, a practice skipped, a day without time. Today's brief kept showing the planned session. The athlete wants a plan that adapts all the time: the best week for the days left, given the weeks before and what is already done this week.

A version of the week takes minutes of the reasoning model, a paid call.

## Options considered

The athlete chose on 2026-12-01.

1. **When to plan again.** By itself after a relevant change, plus a button to ask (chosen); by itself only; on demand only. By itself keeps the plan true without effort; the button covers what code cannot detect and costs a call only when asked.
2. **Who decides.** A new version applies at once, explained and reversible (chosen); or the athlete accepts each one first (AC-113, #64). Accepting each version adds a step to every change the athlete asked for, and a plan that waits for an answer is not a plan that adapts.
3. **What the brief does.** It follows the latest version, explains the session, and lets the athlete say done, skipped or something else (all chosen, #97).

## Decision

- `planning_history.first_day_to_plan` gives the first day a new version decides: today, or tomorrow once a session is done today. Next week starts on its Monday as before.
- `History.week_so_far` carries what was done before that day: the days with a session, the running distance and the strength sessions. The guardrails check only the days from that day on, and count what was done instead of what was planned for the days past. Hard sessions and runs done this week already counted through the history.
- `mycoach.replanning` asks the model with the planning instructions plus a section on the week so far, the sessions announced for the days to come, and the current version's sessions for them, which the model keeps unless the new inputs call for a change. The words the athlete used for an announced session are left out. Code keeps the days past from the current version and sends back a session placed on one of them. The request of a whole week is unchanged.
- `POST /api/v1/week-replans` runs it as a job, like `/week-proposals`. A version that passes is stored with the coach as author and is the plan at once; the answer lists the days whose sessions changed.

## Consequences

- Reading the current week now checks only its days to come: a rule broken on a past day can no longer be fixed, so it is no longer shown.
- AC-113 and AC-114 are deprecated; restoring an earlier version (#96) replaces declining one. AC-115 holds trivially.
- Each new version is a paid call: the triggers of #96 must be few and written as a rule.
- Update, 2026-12-02 (#99): the week so far tells the running done from the running still planned today and counts the runs without a distance apart; when the current week has no plan, the commitments declared until Sunday count, and a running one still to come today is said as a notice.
- The model sees only what the athlete recorded. A skipped session that nobody reports still looks planned; the brief actions of #97 make it one tap.
