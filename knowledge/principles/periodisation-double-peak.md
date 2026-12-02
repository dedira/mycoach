---
id: principles/periodisation-double-peak
title: Periodising a season with two target races 12 weeks apart
domain: principles
status: draft
evidence: limited
applies_to: [running, trail, cycling, swimming, water-polo, strength]
related: [principles/progressive-overload, principles/intensity-distribution, load/load-monitoring, load/systemic-vs-mechanical, race/tapering (to write), race/post-race-recovery (to write), principles/long-runs-and-back-to-back (to write)]
last_reviewed: null
---

# Periodising a season with two target races 12 weeks apart

## Summary
The taper is the best-supported part of a season plan: about two weeks, volume cut by 41 to 60 %, intensity kept, frequency kept [1][3] or reduced by no more than 20 % [2]. Everything else in a double peak (the phase lengths, the recovery after the first race, the rebuild between races) rests on periodisation models whose evidence is thin [4][5] and on coaching practice. Block periodisation shows small advantages over traditional periodisation in small, low-quality studies [6][7]. With two equal-priority trail races 12 weeks apart, the coach plans one general base, a specific build and taper for the first race, a short recovery, a second specific build and a second taper.

## Key points
- **Taper.** A meta-analysis of 27 studies found the best gains with a taper of about 2 weeks and a 41 to 60 % volume cut, intensity and frequency unchanged, the volume falling progressively [1]. A review advises keeping intensity and reducing frequency by no more than 20 %; progressive, non-linear tapers beat step tapers, and performance usually improves by about 3 % (0.5 to 6 %) [2]. A 2023 meta-analysis of 14 endurance studies found gains for tapers of 7 days or less, 8 to 14 and 15 to 21 days, and supports tapers of up to 21 days with the same volume cut [3]. The evidence mixes sports and short events; none concerns trail races.
- **Traditional periodisation** divides the season into general, specific, pre-competition, competition and transition periods [8]. Issurin lists its limits, including difficulty in producing several peaks in one season, and proposes block periodisation: short blocks concentrated on few qualities [4]. Kiely argues that periodisation models rest more on tradition than on evidence, and that plans should adapt to the athlete's response [5].
- **Block versus traditional.** In trained cyclists, a week of five high-intensity sessions followed by three weeks of one session improved VO2max more than two sessions every week for 4 weeks [6]. A meta-analysis of 6 small studies found small advantages for block periodisation on VO2max (SMD 0.40) and maximal power (SMD 0.28), with low methodological quality (PEDro 3.7/10) [7].
- **Recovery after a long trail race.** After a 55 km trail race, maximal knee-extensor force fell by about 32 to 40 % and muscle damage markers rose, with slower recovery in master athletes [9]. In road marathoners finishing in about 3 h 35, running 40 min at moderate intensity (95 to 105 % of the heart rate at the first ventilatory threshold) at 48, 96 and 144 hours did not slow the recovery of muscle damage markers over 8 days and improved jump performance at 96 hours compared with rest [10]. Neither study gives a time to full readiness for hard training.
- **Keeping a base between peaks.** Under 4 weeks of reduced training, some aerobic adaptations already fade [11]; losses are limited when intensity is kept and frequency reduced only moderately, volume being the variable to cut [12]. A one to two week recovery after the first race therefore costs little fitness if some short intensity returns early.
- **Periodising more than training.** Recovery, nutrition and other factors can be planned with the training phases [13].

## Nuances and limits
- No study tests a double peak 12 weeks apart in trail runners; the structure below is practice.
- The first race (about 43 km) is itself a long, specific session for the second (about 58 km), and its spike reference counts: it sets the longest run of the 30-day look-back of `rules/running-session-spike.toml`. During the rebuild, the race would let the spike rule pass runs up to about 47 km; the post-race rule below therefore removes the race from the reference. Both races will likely be flagged on race day, each being longer than 1.10 times the longest training run of the 30 days before it; this is expected and the coach says so. The coach never plans a run to clear the race-day spike flag.
- Taper benefits for races of 4 to 8 hours are extrapolated from shorter events [1][3].

## How the coach uses it
- Season outline (practice), counted back from each race: general base until about 16 weeks before the first race; specific build (long runs, climbing and descending, race-pace hiking) for about 6 to 8 weeks; taper; race 1; recovery 1 to 2 weeks; second specific build of about 7 to 8 weeks, longer runs, more descent; taper; race 2; transition of 1 to 3 weeks.
- Within builds, load follows `principles/progressive-overload` (unloading weeks) and intensity follows `principles/intensity-distribution` (pyramidal, more race-specific intensity near each race).
- The two races having equal priority, both get a full taper. If the second build feels short, the first taper may be shortened towards 10 days rather than cutting the second one (practice).
- After race 1: easy movement and cross-training from day 2, easy running when walking downstairs is pain-free, no hard session in the first week, first long run in the second week at the earliest, sized from the athlete's response (practice, partly supported by [10]).
- Rule exported to `rules/season-phases.toml`: the season outline the daily view shows, counted around each A race. Specific build 8 weeks (top of the 6 to 8 weeks above), taper 2 weeks ending on race day (the taper rule below), recovery 2 weeks after a race that another follows, transition 2 weeks after the last one (practice). The base therefore runs until 10 weeks before the race, not 16: the outline above says both about 16 weeks and a 6 to 8 week build, which do not add up, and the build length decides. When two A races are closer than a full cycle, the second taper keeps its length and the recovery before it ends early, as both races get a full taper above; a race more than one cycle (recovery, build, taper) before the next ends its season with a transition. Chosen by the athlete on 2026-12-02. Unit: weeks.
- Block periodisation is an option for the rebuild between races (for example one week concentrating hard sessions), never imposed: its evidence is small and in cyclists [6][7].
- Rule to export to `rules/`: taper. Length 14 days before a target race (moderate, Bosquet's optimum [1]; up to 21 days [3]); mean weekly volume during the taper = 0.40 to 0.60 x mean weekly volume of the preceding 4 weeks, falling progressively (exponentially in [1]) (moderate, [1][2]); intensity kept, session frequency kept [1][3] or reduced by no more than 0.20 [2] (moderate). This rule alone carries a moderate level; the card as a whole is limited. Unit: days, ratio of weekly systemic load and of running distance.
- Rule to export to `rules/`: post-race recovery. After a race of marathon distance or more: no session above zone 1 for 7 days, no run longer than half the race distance for 14 days; from day 15 to day 30, the spike rule is computed on training runs only, without the race as its reference. Unit: days, ratio of distance. Evidence: practice (limited support from [9][10]). Implemented as a filter on the reference of `rules/running-session-spike.toml`, whose ratio and window stay as they are.

## Safety notes
Pain that persists beyond the first days after a race, pain in the Achilles tendon or ankle that changes gait, or swelling, delays the rebuild and follows `injury-prevention/pain-red-flags`. Dark urine, marked weakness or swelling after a long race, or chest symptoms, call for medical advice at once (practice). The second race is never a reason to skip recovery.

## Sources
1. Bosquet L, Montpetit J, Arvisais D, Mujika I, *Effects of tapering on performance: a meta-analysis*, Med Sci Sports Exerc, 2007, 39(8):1358-1365. doi:10.1249/mss.0b013e31806010e0
2. Mujika I, Padilla S, *Scientific bases for precompetition tapering strategies*, Med Sci Sports Exerc, 2003, 35(7):1182-1187. doi:10.1249/01.MSS.0000074448.73931.11
3. Wang Z, Wang YT, Gao W, Zhong Y, *Effects of tapering on performance in endurance athletes: a systematic review and meta-analysis*, PLoS One, 2023, 18(5):e0282838. doi:10.1371/journal.pone.0282838
4. Issurin VB, *New horizons for the methodology and physiology of training periodization*, Sports Med, 2010, 40(3):189-206. doi:10.2165/11319770-000000000-00000
5. Kiely J, *Periodization paradigms in the 21st century: evidence-led or tradition-driven?*, Int J Sports Physiol Perform, 2012, 7(3):242-250. doi:10.1123/ijspp.7.3.242
6. Rønnestad BR, Hansen J, Ellefsen S, *Block periodization of high-intensity aerobic intervals provides superior training effects in trained cyclists*, Scand J Med Sci Sports, 2014, 24(1):34-42. doi:10.1111/j.1600-0838.2012.01485.x
7. Mølmen KS, Øfsteng SJ, Rønnestad BR, *Block periodization of endurance training: a systematic review and meta-analysis*, Open Access J Sports Med, 2019, 10:145-160. doi:10.2147/OAJSM.S180408
8. Bompa TO, Buzzichelli C, *Periodization: Theory and Methodology of Training*, 6th ed., Human Kinetics, 2019. ISBN 978-1-4925-4480-7
9. Easthope CS, Hausswirth C, Louis J, Lepers R, Vercruyssen F, Brisswalter J, *Effects of a trail running competition on muscular performance and efficiency in well-trained young and master athletes*, Eur J Appl Physiol, 2010, 110(6):1107-1116. doi:10.1007/s00421-010-1597-1
10. Martínez-Navarro I, Montoya-Vieco A, Hernando C, Hernando B, Panizo N, Collado E, *The week after running a marathon: effects of running vs elliptical training vs resting on neuromuscular performance and muscle damage recovery*, Eur J Sport Sci, 2021, 21(12):1668-1674. doi:10.1080/17461391.2020.1857441
11. Mujika I, Padilla S, *Detraining: loss of training-induced physiological and performance adaptations. Part I: short term insufficient training stimulus*, Sports Med, 2000, 30(2):79-87. doi:10.2165/00007256-200030020-00002
12. Mujika I, Padilla S, *Detraining: loss of training-induced physiological and performance adaptations. Part II: long term insufficient training stimulus*, Sports Med, 2000, 30(3):145-154. doi:10.2165/00007256-200030030-00001
13. Mujika I, Halson S, Burke LM, Balagué G, Farrow D, *An integrated, multifactorial approach to periodization for optimal performance in individual and team sports*, Int J Sports Physiol Perform, 2018, 13(5):538-561. doi:10.1123/ijspp.2018-0093
