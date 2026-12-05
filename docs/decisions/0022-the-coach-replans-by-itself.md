# 0022: The coach plans the rest of the week again by itself, on four triggers

- **Status:** Accepted
- **Date:** 2026-12-02
- **Related needs:** N-03, N-06, N-12
- **Related:** AC-116, AC-117, AC-122, AC-123; ADR 0018 (the week replanned as it goes); issue #96
- **Amended:** 2026-12-03, a water-polo session added, corrected or removed from the activities table asks for no replanning (ADR 0026, follow-up issue #149)

> **TL;DR**
> - After a message, a fetch, an effort tapped or a memory change, the coach plans the rest of the current week again by itself when the change departs from the plan in a way it did not before.
> - Four triggers, chosen by the athlete: a day said unavailable that holds a session to come, a session the plan does not hold, an effort outside the planned band, a rule the plan breaks after a memory change.
> - One replanning at a time, plus at most one waiting. The athlete can restore the previous version, as their own decision, if it still passes the rules.

## Context

ADR 0018 made the current week replannable on demand and planned for the coach to do it by itself after a relevant change (#96). Each new version is a paid call of the reasoning model, so the triggers must be few and stated explicitly. A version made without asking must also be reversible.

## Options considered

The athlete chose on 2026-12-02.

1. **Which changes trigger a replanning.** Any subset of: a day said unavailable, a session out of plan, an effort out of band, a memory change. All four were chosen.
2. **How many calls.** One at a time, plus one waiting that covers every change made while one runs (chosen); the same with a daily cap; or nothing new while one runs, which can miss a change read too late.
3. **How a trigger is detected.** By event, each source deciding on its own; or by comparing the deviations of the week before and after a change (chosen). The comparison reads the same rules whatever the source, and a change already accounted for, such as an activity imported after the athlete reported it, or an effort rated again in the same band, never costs another call.

## Decision

- `plan_deviations` lists how the current week departs from its latest version, each deviation named by its trigger, day and a detail without exact figures:
  - **Unavailable day:** a day from the first day to plan on, said unavailable, that holds a coached session.
  - **Unplanned session:** a session done this week up to today, or announced for a day to come, on a day without a session of its sport family, coached or fixed; one without a sport counts only on a day without any session.
  - **Effort outside the band:** an effort the athlete gave, rated or as a level, whose band differs from the band of every coached session of that family on that day, through `rules/zone-effort-bands.toml` and `rules/rpe-category-anchors.toml`. Efforts estimated from a device are left out. A fixed commitment holds its session whatever the effort.
  - **Rule broken:** after a memory change only, each violation of the current version on the days to come.
- `application.auto_replan.replan_after` reads the deviations before and after a change and asks for a replanning when a new one appears. A week without a plan, or with no day left to plan, has none. Reading the week never blocks the change: a failure is logged and nothing is asked.
- `JobRunner.start_follow_up` queues the replanning after the one running, or joins the one waiting; a job reads its inputs when it starts, so one waiting covers every change before it. "Replan this week" returns the replanning already pending, the running one first.
- `POST /api/v1/weeks/{week}/restore` brings the version before the current one back for the days to come: the days past stay as they are, the commitments are the ones declared now, the goal and rationale are the earlier version's. It is checked by the guardrails; one that breaks a rule now is refused with the reasons. It is stored with the athlete as author; restoring again brings back the version it replaced. The request names the version it replaces, so one sent twice restores once: the second, such as one sent again after its answer was lost, finds the plan is the athlete's restore of that version and gets the same answer, nothing stored. One that names any other version that is no longer the plan gets a conflict. Once no day is left to plan, nothing is restored.
- A replanning or a proposal that ends after the athlete restored a version of its week is not stored, and its job says so: a restore is the athlete's decision and is never overwritten by a version asked for before it. A version asked for after it, by the athlete or by a change that departs from it, is stored as any other.

## Consequences

- A deviation names a rule broken by its check and day, not the figures of its reason, so a day that breaks a rule a little more after a memory change asks for nothing new.
- A replanning that stores a version between the two reads of a change of another kind compares two plans: at most one extra replanning, or rarely a missed one.
- Update, 2026-12-02 (#97, ADR 0024): a session to come skipped from the brief of the day is a fifth trigger.
- Update, 2026-12-03 (#137, decided by the athlete): a change made while the athlete restores a version replans over the restore when it brings a deviation to the restored version. The restored version is read again on the inputs as they were before the change; only what the inputs after it add counts, so the restore alone never asks for anything. The athlete preferred this to asking before replanning over a restore, and to keeping the deviations pending until a later read. AC-124.
- Update, 2026-12-04 (#161, ADR 0027, decided by the athlete): saving a profile section the plan is built from (sport roles, performance references, goals, constraints and availability, health) is a sixth trigger. It always asks for a replanning of the rest of the week when the week has a plan and a day left, with no comparison of deviations: the references the whole plan rests on changed. Saving Morphology or Interaction preferences never does. AC-125.
- No coaching threshold is added: the bands come from existing rules.
- A change may now cost one paid call without the athlete asking; the log names the deviations that caused it.
- The replanning request is unchanged: the model sees the new inputs, not the trigger.
- The week strip follows a replanning made by itself, through the latest one read again after each change, says which version is the plan and who made it, and offers to restore the previous one. AC-117 imports a recorded ride, shifted to a Tuesday the plan does not hold, and replays the answer recorded for the replanning that follows; the effort of a ride without a heart rate profile is unknown, so the scenario checks the replanning, not a hard-session count.
