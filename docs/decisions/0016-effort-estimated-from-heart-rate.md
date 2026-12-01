# 0016: An activity the athlete did not rate counts with an effort estimated from its heart rate

- **Status:** Accepted, extended by ADR 0017 (power and pace)
- **Date:** 2026-11-29
- **Related needs:** N-02, N-06, N-07
- **Related:** AC-208, AC-209, AC-210, AC-306 to AC-312; ADR 0015 (efforts tapped in the debrief); cards `load/session-load-methods` and `load/heart-rate-effort-estimate`

> **TL;DR**
> - A recorded activity with an average heart rate, which the athlete did not rate, counts with an effort estimated from it: the average placed in the athlete's heart rate reserve, then in one of the four effort bands, counted at the band's middle with its range.
> - Easy below 40 %, moderate from 40 %, high from the athlete's lactate threshold, maximal from 90 % of heart rate reserve. Without a known threshold, an average from 60 to 90 % gets no estimate.
> - The debrief does not ask about an estimated activity: it lists it apart, correctable in one tap. The athlete's rating or level always replaces the estimate.

## Context

Until now the effort of a session came only from the athlete: a rating, or a level counted at the middle of its band. An activity without one added an unknown load, and the debrief asked for it, every session. Most activities are recorded with a heart rate, and the athlete's maximum and resting heart rates are known: the coach can compute a reasonable effort, as a placeholder the athlete corrects when it is off. The card on session load said a heart rate load is never added to sRPE; this changes it.

## Options considered

The athlete chose among options at each step, on 2026-11-29.

1. **What the estimate reads.** The time in each heart rate zone over the session was preferred first, since an average hides intervals. The activity gives the seconds in each Garmin zone but not their boundaries, and the athlete chose not to write them down: the estimate reads the average heart rate as a fraction of heart rate reserve instead, the athlete correcting it when intervals make it too low.
2. **Where the bands start.** The ACSM table [card, 3] calls 60 to 89 % of reserve vigorous, which would count most of an endurance athlete's steady sessions as high; in endurance athletes, sessions below the second threshold are rated 5 to 6 [card, 6]. The athlete chose the ACSM bounds for easy, moderate and maximal, and the lactate threshold for high.
3. **Which sports.** Every sport, water sports included, though heart rate is lower in water.
4. **Other data.** Heart rate only for now; power, pace and elevation are issue #89.
5. **The debrief.** An estimated activity leaves the questions and stays correctable, rather than staying asked with the estimate selected.

## Decision

- `EffortSource.HEART_RATE` joins rated, level and unknown. `mycoach.heart_rate_effort.estimated_band` places an average heart rate in a band, with the bounds of `knowledge/rules/heart-rate-reserve-effort-bands.toml` and the athlete's `lactate_threshold_bpm`, a new optional field of the private heart rate profile.
- The load estimates only when no rating and no level was reported for the activity; the band counts at the middle and range of `rules/rpe-category-anchors.toml`.
- The debrief lists the reachable estimated activities in `estimated`; `POST /efforts` (ADR 0015) accepts them, so a tap corrects the estimate.

## Consequences

- Fewer questions: an activity with heart rate no longer waits for the athlete to count.
- An estimate can be off, by a band for an interval session or a water sport. It is always shown as estimated, with its range, and the athlete's word replaces it.
- The estimate depends on a correct profile: an outdated maximum, resting or threshold heart rate shifts every band. A threshold outside the moderate band's bounds, such as a mistyped one, is treated as unknown.
- The window totals count estimated loads apart (`heart_rate_load`, with its highest value), as they count loads from a level.
- Planning reads an estimated effort as the session's effort, and the cap on hard days counts an estimated high or maximal band as a hard day: the safer reading, since an estimate can be low but rarely invents a hard session.
- An estimated activity that a tap cannot reach, because it shares its day and family with another, is listed with the activities no answer can reach.
- The card and the rule are `draft` and `practice` until the athlete reviews them.
