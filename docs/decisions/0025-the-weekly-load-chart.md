# 0025: The daily view opens on a chart of each week's load against its plan

- **Status:** Accepted
- **Date:** 2026-12-02
- **Related needs:** N-02, N-10
- **Related:** AC-218, AC-319; issues #115, #116 and #130; card `load/load-monitoring`
- **Amended:** 2026-12-02, the drawing: one chart with two axes in place of two bar series (#130)

> **TL;DR**
> - On top of the daily view, one chart with two axes: the systemic load and the distance on foot of each calendar week, the current one and the twelve before, against the target of the latest version of its plan.
> - The target is computed by code from the planned sessions and commitments, never asked of a model.
> - No threshold is drawn: no sourced bound says, for one athlete, when a week is too heavy or too light (#116).

## Context

The athlete wants to see at a glance whether they train as planned, more or less. The load summary gives rolling windows of 7 and 28 days, which do not match the weekly plans.

## Options considered

The athlete chose on 2026-12-02.

1. **Which version of a week's plan sets its target.** The latest (chosen), the first, or the one in force on Monday. A new version keeps the days past as they were planned, so the latest still holds what was planned for each day when it came.
2. **How many weeks.** Twelve before the current one (chosen), four, or eight: three months of a race build.
3. **Which weeks.** Calendar weeks, Monday to Sunday (chosen), as plans are; or the rolling 7 days, which do not match a plan.
4. **How it is drawn** (amended later on 2026-12-02, #130). First two bar series, one per reading, each target a mark on its bar. Then, chosen in their place: one chart with two axes, the systemic load on the main (left) axis and the distance on foot on the second (right) axis, each a line of its own colour and its target a dashed line of the same colour, so both readings and their targets compare at a glance. A week without plan breaks the target line rather than being joined over (chosen), or the line only starts at the first plan. A week short of sessions of unknown effort keeps its "?" above its point on the load line (chosen), or its point drawn hollow.

## Decision

- `GET /api/v1/load/weeks` gives, for each of the thirteen weeks, oldest first: the systemic load done up to today (duration x effort), the sessions of unknown load, the distance on foot done, whether it is the current week, and the target of its latest plan, or none.
- The target counts each coached session as its duration times the effort of its zone's band (`rules/zone-effort-bands.toml`, `rules/rpe-category-anchors.toml`), each commitment as its duration times the effort of its declared intensity, and the planned distance of the sessions on foot. A commitment without duration or intensity is counted apart, not guessed.
- The web app draws one chart with two axes: the systemic load on the main (left) axis and the distance on foot on the second (right) axis, each a line of its own colour, not an effort band's, with its target the dashed line of the same colour, broken over the weeks without plan. Each series also has its own point shape (circles for the load, squares for the distance) and its own target dash pattern, so the two read apart without colour. Each axis reaches a round value at or above the highest of its done and target values, so no target is cut off. The current week's points are hollow, as in progress; a week short of sessions of unknown effort has a "?" above its point on the load line. The values are kept in a table for screen readers.
- "Weekly load" in the glossary names both readings: the rolling window of the load summary, and the calendar week of the chart.

## Consequences

- No zone of too much or too little load is drawn until a sourced card gives one; #116 found none.
- A week planned again keeps its days past, so its target only changes for the days to come. Today is a day to come until a session is done on it: a session of today skipped, then dropped by the replanning that follows, leaves the target, and the shortfall it would show.
- On-foot sessions without a distance, done or planned, are left out of the distance on foot and counted apart; the chart says how many.
