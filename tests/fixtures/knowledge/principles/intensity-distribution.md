---
id: principles/intensity-distribution
title: Training intensity distribution: pyramidal, polarised, threshold
domain: principles
status: draft
evidence: moderate
applies_to: [running, trail, cycling, swimming, water-polo]
related: [principles/intensity-zones-and-session-types, principles/periodisation-double-peak, principles/progressive-overload, load/session-load-methods, disciplines/water-polo-demands, disciplines/cross-training-transfer]
last_reviewed: null
---

# Training intensity distribution: pyramidal, polarised, threshold

## Summary
Well-trained endurance athletes do most of their training at low intensity, below the first threshold [1][2][3]. How the rest is spread defines the model: pyramidal (more between the thresholds than above), polarised (more above than between) or threshold (most of the hard work between) [3][4]. Polarised beats threshold in small trials [5][6], but against pyramidal it shows no clear advantage on performance [7]; distance runners mostly train pyramidal [8]. The athlete's pyramidal guideline is therefore consistent with the evidence, with the share of easy training as the point that matters most.

## Key points
- **Three-zone model.** Zone 1 below the first lactate or ventilatory threshold, zone 2 between the two thresholds, zone 3 above the second [1][3]. In the seven zones of `principles/intensity-zones-and-session-types`, zone 1 covers about levels 1 and 2, zone 2 about levels 3 and 4, zone 3 levels 5 and above (approximate mapping, practice).
- **Descriptive studies.** Elite athletes training 10 to 13 times a week converge on about 80 % of sessions at low intensity [1]; well-trained junior skiers had about 75 % in zone 1, 8 % in zone 2 and 17 % in zone 3 [2]. Most retrospective studies describe a pyramidal distribution [3].
- **Distance runners.** A systematic review of highly trained and elite distance runners found mainly pyramidal training, moving towards polarised near competition, with threshold and short-interval sessions each at least weekly [8]. Another review found pyramidal and polarised more effective than threshold-heavy training [6].
- **Trials.** In 48 well-trained athletes over 9 weeks, polarised training improved VO2peak and time to exhaustion most [4]. Runners with more low-intensity training improved more over 5 months than a group with more zone 2 [9]. Over 16 weeks in well-trained runners, pyramidal, polarised and both sequences all improved, the pyramidal then polarised sequence most (about 3 % on VO2peak, about 1.5 % on a 5 km time trial) [10].
- **Meta-analyses.** Polarised beat threshold on time-trial performance in a 3-study meta-analysis (ES -0.66) [5]. A 2024 meta-analysis of 14 studies found polarised better only for VO2peak, with a small effect (SMD 0.24), mainly under 12 weeks and in highly trained athletes, and no advantage on time trials, time to exhaustion or threshold speed; head-to-head with pyramidal, no difference [7].
- **Measuring the distribution.** Time in heart rate zone and session goal measure different things: in elite skiers, about 96 % of training time fell in zone 1, against 86.6 % of sessions classed by their goal, a share of time against a share of sessions, with published conversion factors [11]. Heart rate and session RPE gave similar three-zone splits of sessions in [2] (75/8/17 and 76/6/18 across 318 sessions). The polarisation index, log10(zone 1 % x zone 3 % / zone 2 %), with zones as shares of training volume (time or distance), calls a distribution polarised above 2.00 a.U. [12]. It applies only when zone 1 > zone 3 > zone 2; it is 0 when zone 3 is 0, and a special equation is used when zone 2 is 0 [12]. It comes from a Hypothesis and Theory article.

## Nuances and limits
- Trials are short (mostly under 16 weeks), small, often in well-trained athletes and with poorly reported distributions [7].
- No trial addresses trail or ultra runners; applying road and lab evidence to 40 to 60 km mountain races is an extrapolation.
- A long trail race is itself mostly zone 1 and 2 effort with climbs above, so race-specific work sits naturally in a pyramidal shape (practice).
- In multi-sport weeks, no study counts the distribution across sports. Water-polo is intermittent with short maximal bursts: time in zone and session goal disagree most for such sessions (practice).

## How the coach uses it
- The distribution is computed by code over the 28-day window of `rules/load-windows.toml`, all sports together and per sport, by session goal (the zone a session targets, or the band of the athlete's effort rating for unstructured sessions), and shown with time in zone when heart rate is available. Which method is used is always stated.
- Pyramidal guideline: zone 1 share > zone 2 share > zone 3 share. Hard sessions (zone 2 and 3) are placed with at least one easy day between them where the week allows (practice).
- Water-polo sessions count as hard sessions by session goal unless the athlete rates them easy (practice); the coach plans running intensity around them rather than adding a third and fourth hard day.
- Close to each race, the coach may shift towards more zone 3 and less zone 2, as elite runners do [8] (limited evidence for amateurs).
- Rule to export to `rules/`: minimum share of training time in zone 1 over the long window: 0.75, all sports, computed on time in heart rate zone for sessions with heart rate, the coverage being shown. Unit: ratio of time, window 28 days. Evidence: practice. The 0.75 comes from session shares in elite athletes training 10 to 13 sessions a week [1][2]; applied to time it is a practice value, and time shares run higher than session shares [11], so it is a loose floor. Breach is shown, not blocking. A share of sessions is not used: the about 80 % of sessions in [1] comes from 10 to 13 sessions a week and does not transfer to 4 to 6 sessions, where 3 hard sessions already bring it to 0.25 to 0.50.
- Rule exported to `rules/hard-session-cap.toml`: maximum hard sessions (zone 2 or 3 by session goal, zones 3 to 7 of the 7-zone table) per 7-day window: 3, all sports. Evidence: practice, framed by [1] (about two high-intensity sessions per week suffice in trained athletes).
- Rule to export to `rules/`: polarisation index threshold 2.00 a.U., computed on time in zone, only when its validity conditions hold, shown for information. Evidence: limited (single Hypothesis and Theory paper [12]).

## Safety notes
Not directly about injury. A run of weeks with a falling zone 1 share and rising fatigue or pain is reported to the athlete and leads to more easy sessions, never to more intensity. Heart rate zones from the wrong sport or an old test misclassify sessions (see the zones card).

## Sources
1. Seiler S, *What is best practice for training intensity and duration distribution in endurance athletes?*, Int J Sports Physiol Perform, 2010, 5(3):276-291. doi:10.1123/ijspp.5.3.276
2. Seiler KS, Kjerland GØ, *Quantifying training intensity distribution in elite endurance athletes: is there evidence for an "optimal" distribution?*, Scand J Med Sci Sports, 2006, 16(1):49-56. doi:10.1111/j.1600-0838.2004.00418.x
3. Stöggl TL, Sperlich B, *The training intensity distribution among well-trained and elite endurance athletes*, Front Physiol, 2015, 6:295. doi:10.3389/fphys.2015.00295
4. Stöggl T, Sperlich B, *Polarized training has greater impact on key endurance variables than threshold, high intensity, or high volume training*, Front Physiol, 2014, 5:33. doi:10.3389/fphys.2014.00033
5. Rosenblat MA, Perrotta AS, Vicenzino B, *Polarized vs. threshold training intensity distribution on endurance sport performance: a systematic review and meta-analysis of randomized controlled trials*, J Strength Cond Res, 2019, 33(12):3491-3500. doi:10.1519/JSC.0000000000002618
6. Kenneally M, Casado A, Santos-Concejero J, *The effect of periodization and training intensity distribution on middle- and long-distance running performance: a systematic review*, Int J Sports Physiol Perform, 2018, 13(9):1114-1121. doi:10.1123/ijspp.2017-0327
7. Oliveira PS, Boppre G, Fonseca H, *Comparison of polarized versus other types of endurance training intensity distribution on athletes' endurance performance: a systematic review with meta-analysis*, Sports Med, 2024, 54(8):2071-2095. doi:10.1007/s40279-024-02034-z
8. Casado A, González-Mohíno F, González-Ravé JM, Foster C, *Training periodization, methods, intensity distribution, and volume in highly trained and elite distance runners: a systematic review*, Int J Sports Physiol Perform, 2022, 17(6):820-833. doi:10.1123/ijspp.2021-0435
9. Esteve-Lanao J, Foster C, Seiler S, Lucia A, *Impact of training intensity distribution on performance in endurance athletes*, J Strength Cond Res, 2007, 21(3):943-949. doi:10.1519/R-19725.1
10. Filipas L, Bonato M, Gallo G, Codella R, *Effects of 16 weeks of pyramidal and polarized training intensity distributions in well-trained endurance runners*, Scand J Med Sci Sports, 2022, 32(3):498-511. doi:10.1111/sms.14101
11. Sylta Ø, Tønnessen E, Seiler S, *From heart-rate data to training quantification: a comparison of 3 methods of training-intensity analysis*, Int J Sports Physiol Perform, 2014, 9(1):100-107. doi:10.1123/ijspp.2013-0298
12. Treff G, Winkert K, Sareban M, Steinacker JM, Sperlich B, *The polarization-index: a simple calculation to distinguish polarized from non-polarized training intensity distributions*, Front Physiol, 2019, 10:707. doi:10.3389/fphys.2019.00707
