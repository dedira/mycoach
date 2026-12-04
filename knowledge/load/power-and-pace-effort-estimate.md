---
id: load/power-and-pace-effort-estimate
title: Estimating the effort of a session from a ride's power or a flat run's pace
domain: load
status: draft
evidence: limited
applies_to: [running, cycling]
related: [load/heart-rate-effort-estimate, load/session-load-methods, principles/intensity-zones-and-session-types]
last_reviewed: null
---

# Estimating the effort of a session from a ride's power or a flat run's pace

## Summary
A ride's power and a run's speed are external intensities: placed against the athlete's threshold power or maximal aerobic speed, they say how hard a session was, as heart rate does from the inside. No source gives a validated conversion from either to a session RPE on the 0 to 10 scale. The coach places a session in the athlete's power or speed zones (`principles/intensity-zones-and-session-types`, built on the power levels of Coggan [1] and the thresholds of runners measured as a fraction of maximal aerobic speed [2][3]), and the zone gives one of the athlete's four effort bands, as an estimate shown with its range, until the athlete rates the session. On a ride, power comes before heart rate; on a run, heart rate comes before pace, and only a flat run is placed by its pace.

## Key points
- **Power levels** [1]: active recovery below 55 % of functional threshold power (FTP), endurance 56 to 75 %, tempo 76 to 90 %, lactate threshold 91 to 105 %, VO2max 106 to 120 %, anaerobic capacity above 121 %. The levels are defined on average power, and the page notes that the same average power in a hilly or group ride does not reflect the same stress as on a flat solo ride [1].
- **Normalized power** weights the surges of a ride, which its average power and its average heart rate smooth out; normalized power over FTP is the intensity factor of the session [4] (to check against the book: no page read gives its definition).
- **Running thresholds as a fraction of maximal aerobic speed.** In 22 trained male runners and triathletes, the first ventilatory threshold lay at about 59 to 65 % of maximal aerobic speed, the maximal lactate steady state at about 72 to 74 %, and the second ventilatory threshold at about 84 to 87 % [2, Table 3] (ranges read from a summary of the page, to check against the full text). In 75 competitive runners, the lactate threshold lay at 83.6 ± 4.0 % of VO2max, at a speed of 13.6 km/h for a maximal aerobic speed of 16.4 km/h on average [3, Table 1].
- **Gradient changes the cost of running** steeply: uphill running costs much more energy per metre, and downhill less down to a gradient of about -10 to -20 % [5]. On a hilly course, average speed no longer tells the effort.

## Nuances and limits
- Coggan's levels are a coaching scheme, not a validation against perceived exertion; mapping zones to the four bands is practice (`rules/zone-effort-bands.toml`): zones 1 and 2 easy, 3 moderate, 4 and 5 high, 6 maximal. So a ride is easy up to the top of endurance (75 %), moderate for tempo, high for threshold and VO2max (above 90 %), maximal above 120 %. Until 2026-12-04 the power bands had their own maximal bound, above 105 %; they follow the zones so that the profile and the load place a ride alike.
- A whole session's normalized power includes its warm-up and recovery: an interval session can still land one band too low, as with heart rate.
- The running bounds come from a small group of trained men [2]; recreational runners and women may differ. With the speed zones, a flat run is easy up to 68 %, moderate above it, high above 79 % and maximal above 105 % of maximal aerobic speed. Before 2026-12-04 the speed bands had their own bounds: moderate from 65 %, high from 85 % [2], maximal from 95 % (practice). A whole run averaging above maximal aerobic speed is rare: a short race or a fast interval session with little recovery.
- Moving speed leaves out stops but keeps the slowing of turns, traffic or wind. An indoor run whose elevation is not recorded gets no estimate from its pace; a track session, flat, is estimated like any flat run.
- The flat bound of 10 m of climbing a kilometre is practice: it keeps rolling runs out without a profile of the course, which the activity source does not give in its summary.
- The estimate needs current references: an outdated FTP or maximal aerobic speed shifts every band.
- Running power from a foot pod is not used: its scale differs between devices and from cycling power.

## How the coach uses it
- For a recorded ride with a normalized power, when the athlete's threshold power is known (`ftp_w` in the athlete's training references) and the athlete has given no effort, the coach computes normalized power over threshold power and places it in a power zone with `rules/threshold-power-zones.toml`, the zone giving its band with `rules/zone-effort-bands.toml`: easy up to 0.75, moderate above it, high above 0.90, maximal above 1.20 [1].
- For a recorded run with a distance, a moving time and an elevation gain of at most 10 m a kilometre, when the athlete's maximal aerobic speed is known (`vma_kmh`), the coach computes the average moving speed over maximal aerobic speed and places it in a speed zone with `rules/aerobic-speed-zones.toml`, the zone giving its band with `rules/zone-effort-bands.toml`: easy up to 0.68, moderate above it, high above 0.79, maximal above 1.05 ([2, Table 4], as `principles/intensity-zones-and-session-types` sets the zones). The flat bound is `rules/flat-run.toml`.
- On a ride, power comes first and heart rate, as `load/heart-rate-effort-estimate` describes, only without power. On a run, heart rate comes first and pace only when heart rate places nothing. Every other sport is estimated from heart rate only.
- The band's effort is its middle, with its range (`rules/rpe-category-anchors.toml`), and the load is marked as estimated from power or from pace.
- An effort the athlete gives, by a tap or in a message, replaces the estimate, as does a level the athlete gives.

## Safety notes
Not directly relevant: an estimated effort informs the load, it never diagnoses.

## Sources
1. Coggan A, *Cycling Power Zones Explained: Coggan's 7-Level System*, TrainingPeaks, published 2016-04-29, updated 2026-07-18, table "Power-Based Training Zones". https://www.trainingpeaks.com/learn/articles/power-training-levels/ (practitioner source, by the author of the levels)
2. Cerezuela-Espejo V, Courel-Ibáñez J, Morán-Navarro R, Martínez-Cava A, Pallarés JG, *The relationship between lactate and ventilatory thresholds in runners: validity and reliability of exercise test performance parameters*, Front Physiol, 2018, 9:1320, Tables 3 and 4. doi:10.3389/fphys.2018.01320 (full text read; Table 4 is the authors' own zone proposal, used by the speed zones)
3. Støa EM, Helgerud J, Rønnestad BR, Hansen J, Ellefsen S, Støren Ø, *Factors influencing running velocity at lactate threshold in male and female runners at different levels of performance*, Front Physiol, 2020, 11:585267, Table 1. doi:10.3389/fphys.2020.585267
4. Allen H, Coggan A, *Training and Racing with a Power Meter*, VeloPress (to check: not read)
5. Minetti AE, Moia C, Roi GS, Susta D, Ferretti G, *Energy cost of walking and running at extreme uphill and downhill slopes*, J Appl Physiol, 2002, 93(3):1039-1046. doi:10.1152/japplphysiol.01177.2001 (to check: copies of the abstract disagree on the figures, none quoted here)
