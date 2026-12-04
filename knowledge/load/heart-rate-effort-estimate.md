---
id: load/heart-rate-effort-estimate
title: Estimating the effort of a session from its average heart rate
domain: load
status: reviewed
evidence: limited
applies_to: [running, trail, cycling, swimming, water-polo, strength]
related: [load/session-load-methods, principles/intensity-zones-and-session-types]
last_reviewed: 2026-11-30
---

# Estimating the effort of a session from its average heart rate

## Summary
No source gives a validated conversion from a session's heart rate to a session RPE on the 0 to 10 scale. Session RPE and heart rate loads are strongly correlated across sports [1][2], a consensus table classifies relative intensity by the fraction of heart rate reserve (%HRR) [3], and in endurance athletes session RPE turns hard above the second ventilatory threshold [6]. The coach uses both to place a session's average heart rate in one of the athlete's four effort bands, hard only above the athlete's lactate threshold, as an estimate shown with its range, until the athlete rates the session.

## Key points
- **Session RPE and heart rate agree.** Foster et al. found session RPE strongly correlated with a summated heart rate zone load across exercise bouts, session RPE giving the larger score [1]. Later studies report strong correlations across sports [2][7], up to 0.96 in diving sessions [8] (ranges to check against the full texts).
- **Relative intensity by heart rate reserve** [3, Table 5]: very light below 30 %HRR (RPE below 9 on the 6 to 20 scale), light 30 to 39 % (9 to 11), moderate 40 to 59 % (12 to 13), vigorous 60 to 89 % (14 to 17), near maximal to maximal 90 % and over (18 and over). %HRR = (heart rate - resting heart rate) / (maximum heart rate - resting heart rate).
- **The 6 to 20 and 0 to 10 scales** share verbal anchors but their conversion is not linear and not settled [4][5]; on the modified CR-10 used for session RPE, 3 is moderate, 5 hard and 7 very hard [1] (Borg's own CR-10 says strong and very strong [5]).
- **Endurance athletes' zones.** Below the first ventilatory threshold, session RPE is 4 or less; between the two thresholds, 5 to 6; above the second, 7 or more [6] (bounds to check against the full text).
- **Averages hide intervals.** A session of hard intervals and easy recoveries has a moderate average heart rate: an estimate from the average can be one band too low. Heart rate methods also tend to give loads that differ from the athlete's rating, more so in some athletes than others [7].

## Nuances and limits
- The table [3] is built for exercise prescription in healthy adults: it calls vigorous anything from 60 to 89 %HRR, while an endurance athlete rates most of that range 5 to 6, below the second threshold [6]. The coach follows [6] for the hard band and [3] for the other bounds; the mix is practice, not evidence.
- The lactate threshold heart rate stands in for the second ventilatory threshold; the two are close but not equal.
- These bands are not the heart rate zones of the profile (`principles/intensity-zones-and-session-types`): an average hides the intervals of a session, so a session averaging zone 3 may be estimated moderate or high from these bounds. Power and speed, by contrast, take the band of their zone (`load/power-and-pace-effort-estimate`); the athlete chose to keep heart rate apart on 2026-12-04.
- The relationship between %HRR and perceived exertion varies with the mode of exercise and the test protocol [3]. Heart rate is lower in water for the same effort, so a swimming or water-polo estimate is likely too low; the athlete chose to estimate those sports too, knowing it.
- The estimate needs a correct maximum and resting heart rate: an outdated profile shifts every band.
- An estimate is never a rating. The athlete's own effort, given later, replaces it.

## How the coach uses it
- For a recorded activity with an average heart rate, when the athlete's maximum and resting heart rates are known and the athlete has given no effort, the coach computes %HRR of the average and places it in a band, with the thresholds of `rules/heart-rate-reserve-effort-bands.toml`: easy below 40 % (the very light and light classes of [3]), moderate from 40 % (moderate of [3], and up to the second threshold [6]), high from the athlete's lactate threshold heart rate [6], maximal from 90 % (near maximal of [3]).
- The lactate threshold heart rate comes from the athlete's heart rate profile. When it is unknown, an average from 60 % (where [3] and [6] disagree) up to 90 % gets no estimate: the debrief asks for it.
- The band's effort is its middle, with its range, as for a level the athlete gives (`rules/rpe-category-anchors.toml`), and the load is marked as estimated from heart rate.
- Without an average heart rate or a known profile, no effort is estimated: the debrief asks for it.
- An effort the athlete gives, by a tap or in a message, replaces the estimate. A level the athlete gives (easy, hard) also replaces it, since the athlete felt it.

## Safety notes
Not directly relevant: an estimated effort informs the load, it never diagnoses. An unusually high heart rate for an easy session may hint at fatigue or illness; the coach does not conclude that from one session.

## Sources
1. Foster C et al., *A new approach to monitoring exercise training*, J Strength Cond Res, 2001, 15(1):109-115. doi:10.1519/00124278-200102000-00019
2. Haddad M et al., *Session-RPE method for training load monitoring: validity, ecological usefulness, and influencing factors*, Front Neurosci, 2017, 11:612. doi:10.3389/fnins.2017.00612
3. Garber CE et al., *American College of Sports Medicine position stand. Quantity and quality of exercise for developing and maintaining cardiorespiratory, musculoskeletal, and neuromotor fitness in apparently healthy adults: guidance for prescribing exercise*, Med Sci Sports Exerc, 2011, 43(7):1334-1359, Table 5 p. 1341. doi:10.1249/MSS.0b013e318213fefb
4. Arney BE et al., *Comparison of RPE (rating of perceived exertion) scales for session RPE*, Int J Sports Physiol Perform, 2019, 14(7):994-996. doi:10.1123/ijspp.2018-0637 (to check: only its summary was seen)
5. Borg GA, *Psychophysical bases of perceived exertion*, Med Sci Sports Exerc, 1982, 14(5):377-381. doi:10.1249/00005768-198205000-00012
6. Seiler KS, Kjerland GØ, *Quantifying training intensity distribution in elite endurance athletes: is there evidence for an "optimal" distribution?*, Scand J Med Sci Sports, 2006, 16(1):49-56. doi:10.1111/j.1600-0838.2004.00418.x (to check: zone bounds seen in summaries only)
7. Borresen J, Lambert MI, *Quantifying training load: a comparison of subjective and objective methods*, Int J Sports Physiol Perform, 2008, 3(1):16-30. doi:10.1123/ijspp.3.1.16 (to check: only its abstract and citing reviews were seen)
8. Minganti C et al., *The use of session-RPE method for quantifying training load in diving*, Int J Sports Physiol Perform, 2011, 6(3):408-418. PMID 21911865
