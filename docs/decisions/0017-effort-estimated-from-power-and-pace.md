# 0017: A ride's power and a flat run's pace also estimate an unrated effort

- **Status:** Accepted
- **Date:** 2026-11-30
- **Related needs:** N-02, N-06
- **Amended:** 2026-12-04, a ride's power and a flat run's speed are placed in the athlete's training zones, and each zone gives its effort band (ADR 0027, issue #174)
- **Related:** AC-208, AC-210 to AC-216, AC-312, AC-318; ADR 0016 (effort estimated from heart rate), which this one extends; cards `load/power-and-pace-effort-estimate` and `load/heart-rate-effort-estimate`

> **TL;DR**
> - A ride with a normalized power, and a flat run with a moving speed, now also get an estimated effort when the athlete gave none: placed against the athlete's threshold power or maximal aerobic speed, then in one of the four effort bands, counted at the band's middle with its range.
> - On a ride, power comes before heart rate. On a run, heart rate comes before pace. A run climbing more than 10 m a kilometre is not placed by its pace.
> - The window totals count every estimated load together, as `estimated_load`, which replaces `heart_rate_load`.

## Context

ADR 0016 estimated the effort of an unrated activity from its average heart rate only. Many of the athlete's sessions have no heart rate: virtual rides recorded with a power meter and no heart rate strap, and runs without a sensor. They stayed unknown and the debrief asked for each of them. The athlete's threshold power and maximal aerobic speed are already written in the private training references.

## Options considered

The athlete chose among options on 2026-11-30.

1. **What data.** Power on rides and pace on flat runs (chosen); power only; or power and a pace corrected for gradient. The activity source gives only total climbing, not the course profile, so a gradient correction would be a guess: hilly runs without heart rate stay unknown.
2. **When two measures disagree.** Power first on a ride and heart rate first on a run (chosen), because normalized power follows the surges an average heart rate smooths, and terrain and wind change the speed an effort gives; the higher band of the two; or heart rate first everywhere.
3. **Where the bounds come from.** Published, sourced bounds in `knowledge/rules/` (chosen), as for heart rate; or the athlete's own zone table, which would still need a rule tying zones to bands. Revisited on 2026-12-04 (ADR 0027): the athlete's zones are now computed from sourced rules, and `rules/zone-effort-bands.toml` ties each zone to a band.

## Decision

- `mycoach.effort_estimate.estimate_effort` picks the first measure that places the activity in a band, in the order of option 2, and says which measure it was. `EffortSource` gains `POWER` and `PACE`.
- The Garmin adapter reads `normPower` into a new `Activity.normalized_power_w`, and reads a heart rate or power of 0, which Garmin writes when no sensor recorded it, as missing. Before, those virtual rides were flagged as having a heart rate outside the athlete's profile.
- `mycoach.performance_references.PerformanceReferences` reads `ftp_w` and `vma_kmh` from the athlete's training references, typed, leaving the other keys of the file to the model's context. Without the file or the key, nothing is estimated from that measure.
- Bounds: since 2026-12-04, the power zones (`rules/threshold-power-zones.toml`) and the speed zones (`rules/aerobic-speed-zones.toml`) of the athlete's profile, each zone giving its band through `rules/zone-effort-bands.toml`: zones 1 and 2 easy, 3 moderate, 4 and 5 high, 6 maximal. A ride is easy up to 0.75 of threshold power, moderate above it, high above 0.90, maximal above 1.20; a flat run easy up to 0.68 of maximal aerobic speed, moderate above it, high above 0.79, maximal above 1.05. A run is flat up to 10 m of climbing a kilometre (`rules/flat-run.toml`). Before, the bands had bounds of their own: maximal above 1.05 of threshold power; moderate from 0.65, high from 0.85, maximal from 0.95 of maximal aerobic speed.
- The debrief lists every estimated activity apart, named "Estimated efforts", each with the measure it came from.

## Consequences

- Fewer questions again: most indoor rides and flat runs without a sensor no longer wait for the athlete.
- An estimate from an average can be one band low on an interval session, as with heart rate; an outdated threshold power or maximal aerobic speed shifts every band.
- The window totals rename `heart_rate_load` and `heart_rate_load_highest` to `estimated_load` and `estimated_load_highest`, summing the three measures.
- Planning reads an estimated effort as the session's effort, as ADR 0016 decided. The planning answer of the test scenario was recorded again, since its flat run without heart rate now carries an effort estimated from its pace; the new answer places a trail run on Saturday, which AC-1002 now accepts as the run it needs there.
- The card and `rules/flat-run.toml` are `draft` and `practice` until the athlete reviews them; the zone rules carry the evidence of `principles/intensity-zones-and-session-types`.
