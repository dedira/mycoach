# 0021: Each planned week states its axis, the energy system it works

- **Status:** Accepted
- **Date:** 2026-12-01
- **Related needs:** N-01, N-03, N-04
- **Related:** AC-1000, AC-1001; ADR 0018 (the week replanned as it goes), ADR 0019 (the design prototype); card `physiology/energy-systems`

> **TL;DR**
> - Every week the coach plans or replans states its goal: the energy system it mainly develops or maintains (aerobic, anaerobic lactic or anaerobic alactic), the sport it targets or a general week, and a one or two sentence summary.
> - The planner writes it, grounded in a new knowledge card on the energy systems; the schema checks its shape. The daily view shows it on top of the week.
> - A plan stored before this change has no goal, and the view says so rather than guessing one.

## Context

The athlete wants to see at a glance what a week is for: whether it builds or keeps the aerobic base, or develops an anaerobic quality, across sports or for the sport of the next race. The plan held a rationale, free text about the intent, but nothing the view could show as a short, stable label. The athlete defined the axis as the energy systems: aerobic, anaerobic lactic, anaerobic alactic.

## Options considered

1. **The planner writes the goal (chosen).** The model chooses the sessions and the intent of the week already; the goal is the same judgment, made explicit as an energy system, a sport or none, and a summary. Pros: the label and the sessions come from one decision; the summary can say why now. Cons: a paid call already made carries a few more tokens; the recordings were made again.
2. **Code derives it from the sessions.** The zones of the key sessions give the dominant system. Pros: no model. Cons: the axis is an intent, not a count: an aerobic week holds strides inside easier sessions, a lactic week is mostly aerobic minutes. Code can still check the goal against the sessions later (see Consequences).
3. **Leave it in the rationale.** Pros: nothing to build. Cons: no label to show, no field to check.

## Decision

Option 1, chosen by the athlete on 2026-12-01, with the axis they defined: the energy systems.

- `WeekGoal`: `energy_system` (`aerobic`, `anaerobic_lactic`, `anaerobic_alactic`), `sport` (one sport, or null for a general week), `summary`. It is required in every proposal and replan the model returns, and stored with the plan.
- The card `physiology/energy-systems` (reviewed by the athlete on 2026-12-02) joins the planning knowledge: what each system is, how the 7 zones map to them, and how the coach picks the axis by phase.
- A replan sees the current goal and keeps it unless the new inputs call for another axis; when it changes it, its reason says so.

## Consequences

- The daily view shows the goal above the days; a plan stored before this change shows that it has none.
- The goal was not checked against the sessions at first: a lactic axis without a zone 6 session would be stored, until the card was reviewed (issue #109). The planning and replanning recordings were made again, and the scenario of a memory change during a proposal used the evening of Monday, where that answer placed its session.
- Update, 2026-12-02: the athlete reviewed the card, and `rules/week-axis-sessions.toml` now checks the goal against the sessions: a lactic week needs a zone 6 session, an alactic week a zone 7 session, and an aerobic week has none above zone 5. A week that breaks it goes back to the model to repair. The recordings were made again, and the scenario of a memory change during a proposal now uses the morning of Monday, where the new answer places its session.
