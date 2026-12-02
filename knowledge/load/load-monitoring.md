---
id: load/load-monitoring
title: Monitoring load over weeks for one athlete
domain: load
status: draft
evidence: moderate
applies_to: [running, trail, cycling, swimming, water-polo, strength]
related: [load/session-load-methods, load/systemic-vs-mechanical, principles/progressive-overload]
last_reviewed: null
---

# Monitoring load over weeks for one athlete

## Summary
Plain sums of each load channel over the last 7 and 28 days, kept apart and never coupled, show what one athlete is doing; monitoring internal and external load is the consensus [1], the sums themselves are practice. The acute:chronic workload ratio, popular after 2016 [2][3], has fundamental flaws and shows no useful signal in runners [4][5][6][7]. The "10 % rule" did not prevent injuries in a randomised trial [8].

## Key points
- **IOC consensus.** Load must be monitored, internal and external, and changes should be gradual [1].
- **Acute:chronic workload ratio.** Linked to injuries in one rugby league club [2][3], but the coupled ratio creates a spurious correlation that falls to about zero once uncoupled [4]; it has no causal estimate [5]; made-up chronic loads give similar associations [6]; in 5,205 runners it showed no useful signal [7].
- **Rolling sums or EWMA.** Murray et al. report EWMA as more sensitive [9], but this rests on the acute:chronic ratio, itself flawed [4][5], and the question remains open [10]; EWMA has a start-up problem [11].
- **Monotony and strain** (weekly mean / standard deviation of daily load; weekly load x monotony) clustered with illness in one study [12]: limited evidence, unstable with uniform rest days.
- **Fitness-fatigue models** (Banister, CTL/ATL) need time constants fitted to each athlete [13]; generic constants are practice.
- **The 10 % rule.** A graded programme gave 20.8 % injured against 20.3 % with a standard one in 532 novices [8].

## Bounds of a week too heavy or too light
No source gives, for one amateur athlete, a bound that marks a week of session RPE or on-foot load as too much or too little, against its plan or against the athlete's own weeks:
- **Against the plan.** Coaches' planned and athletes' perceived session RPE do not differ overall, but athletes rate planned-easy sessions harder [14][15][16]; no study bounds the gap.
- **Against the athlete's own weeks.** Beyond the 10 % rule [8] and the acute:chronic ratio [4][5][6][7], already ruled out, nothing bounds a week-to-week change. Foster's monotony and strain clustered with illness above thresholds identifiable for each athlete, with no figure valid for all [12].
- **Too little.** A taper cutting volume by 41 to 60 % over two weeks, intensity and frequency kept, improves performance in competitive athletes [17]; volume may fall by 60 to 90 % if intensity is kept and frequency falls by 20 % at most [18]. Endurance was kept for up to 15 weeks with two sessions a week, or volume cut by a third to two thirds, intensity kept, in untrained or recently trained people [19][20][21]; cutting intensity by a third lost it [22]. Stopping altogether lowers maximal oxygen uptake within 3 to 4 weeks and markedly beyond 4 [23][24]. Session RPE folds intensity into one number, so a week's total cannot tell a taper from a loss of intensity.
- **Too much.** Overreaching and overtraining are diagnosed by a fall in performance and its recovery time, after other causes are ruled out; no load figure or marker meets the criteria [25]. In trained triathletes, the same three weeks of sessions 30 % longer overreached about half of them and not the others [26].

## Nuances and limits
- All the evidence on load and injury is observational, in groups; it does not predict one athlete's injury.
- Sums hide how load is spread within the week.

## How the coach uses it
- For each channel, sum the last 7 and the last 28 days, using the windows of `rules/load-windows.toml` (the usual convention, practice), and show how much of the period has an unknown load. The "weekly load" of the acceptance criteria is the rolling short window.
- No acute:chronic ratio, no injury-risk score, no fitness-fatigue prediction.
- Running progression is watched session by session (see `load/systemic-vs-mechanical`), not with a weekly percentage.
- The weekly load chart sets each week against its plan's target and draws no zone of too much or too little load: no bound is sourced for one athlete (see above). A week without any load, or a cut of taper size, could be shown as a fact, not an alarm, once the athlete asks for it and a rule cites this card.

## Safety notes
Load figures never stand for an injury risk score. Pain or unusual fatigue reported by the athlete takes precedence over any load figure.

## Sources
1. Soligard T et al., *How much is too much? (Part 1) International Olympic Committee consensus statement on load in sport and risk of injury*, Br J Sports Med, 2016, 50(17):1030-1041. doi:10.1136/bjsports-2016-096581
2. Hulin BT et al., *The acute:chronic workload ratio predicts injury: high chronic workload may decrease injury risk in elite rugby league players*, Br J Sports Med, 2016, 50(4):231-236. doi:10.1136/bjsports-2015-094817
3. Gabbett TJ, *The training-injury prevention paradox: should athletes be training smarter and harder?*, Br J Sports Med, 2016, 50(5):273-280. doi:10.1136/bjsports-2015-095788
4. Lolli L et al., *Mathematical coupling causes spurious correlation within the conventional acute-to-chronic workload ratio calculations*, Br J Sports Med, 2019, 53(15):921-922. doi:10.1136/bjsports-2017-098110
5. Impellizzeri FM et al., *Acute:chronic workload ratio: conceptual issues and fundamental pitfalls*, Int J Sports Physiol Perform, 2020, 15:907-913. doi:10.1123/ijspp.2019-0864
6. Impellizzeri FM et al., *What role do chronic workloads play in the acute to chronic workload ratio? Time to dismiss ACWR and its underlying theory*, Sports Med, 2021, 51:581-592. doi:10.1007/s40279-020-01378-6 (pages to check)
7. Frandsen JSB et al., *How much running is too much? Identifying high-risk running sessions in a 5200-person cohort study*, Br J Sports Med, 2025, 59(17):1203-1210. doi:10.1136/bjsports-2024-109380
8. Buist I et al., *No effect of a graded training program on the number of running-related injuries in novice runners: a randomized controlled trial*, Am J Sports Med, 2008, 36(1):33-39. doi:10.1177/0363546507307505
9. Murray NB et al., *Calculating acute:chronic workload ratios using exponentially weighted moving averages provides a more sensitive indicator of injury likelihood than rolling averages*, Br J Sports Med, 2017, 51(9):749-754. doi:10.1136/bjsports-2016-097152
10. Sampson JA, Fullagar HHK, Murray A, *Evidence is needed to determine if there is a better way to determine the acute:chronic workload*, Br J Sports Med, 2017, 51(7):621-622.
11. Wang C et al., *Analyzing activity and injury: lessons learned from the acute:chronic workload ratio*, Sports Med, 2020, 50(7):1243-1254. doi:10.1007/s40279-020-01280-1
12. Foster C, *Monitoring training in athletes with reference to overtraining syndrome*, Med Sci Sports Exerc, 1998, 30(7):1164-1168. doi:10.1097/00005768-199807000-00023
13. Banister EW et al., *A systems model of training for athletic performance*, Aust J Sports Med, 1975, 7:57-61.
14. Inoue A, Dos Santos Bunn P, do Carmo EC, Lattari E, da Silva EB, *Internal training load perceived by athletes and planned by coaches: a systematic review and meta-analysis*, Sports Med Open, 2022, 8(1):35. doi:10.1186/s40798-022-00420-3
15. Voet JG et al., *Differences in execution and perception of training sessions as experienced by (semi-) professional cyclists and their coach*, Eur J Sport Sci, 2022, 22(10):1586-1594. doi:10.1080/17461391.2021.1979102
16. Brink MS et al., *Coaches' and players' perceptions of training dose: not a perfect match*, Int J Sports Physiol Perform, 2014, 9(3):497-502. doi:10.1123/ijspp.2013-0009
17. Bosquet L, Montpetit J, Arvisais D, Mujika I, *Effects of tapering on performance: a meta-analysis*, Med Sci Sports Exerc, 2007, 39(8):1358-1365. doi:10.1249/mss.0b013e31806010e0
18. Mujika I, Padilla S, *Scientific bases for precompetition tapering strategies*, Med Sci Sports Exerc, 2003, 35(7):1182-1187. doi:10.1249/01.MSS.0000074448.73931.11
19. Spiering BA, Mujika I, Sharp MA, Foulis SA, *Maintaining physical performance: the minimal dose of exercise needed to preserve endurance and strength over time*, J Strength Cond Res, 2021, 35(5):1449-1458. doi:10.1519/JSC.0000000000003964
20. Hickson RC, Rosenkoetter MA, *Reduced training frequencies and maintenance of increased aerobic power*, Med Sci Sports Exerc, 1981, 13(1):13-16.
21. Hickson RC et al., *Reduced training duration effects on aerobic power, endurance, and cardiac growth*, J Appl Physiol, 1982, 53(1):225-229. doi:10.1152/jappl.1982.53.1.225
22. Hickson RC et al., *Reduced training intensities and loss of aerobic power, endurance, and cardiac growth*, J Appl Physiol, 1985, 58(2):492-499. doi:10.1152/jappl.1985.58.2.492
23. Mujika I, Padilla S, *Detraining: loss of training-induced physiological and performance adaptations. Part I: short term insufficient training stimulus*, Sports Med, 2000, 30(2):79-87. doi:10.2165/00007256-200030020-00002
24. Mujika I, Padilla S, *Detraining: loss of training-induced physiological and performance adaptations. Part II: long term insufficient training stimulus*, Sports Med, 2000, 30(3):145-154. doi:10.2165/00007256-200030030-00001
25. Meeusen R et al., *Prevention, diagnosis, and treatment of the overtraining syndrome: joint consensus statement of the European College of Sport Science and the American College of Sports Medicine*, Med Sci Sports Exerc, 2013, 45(1):186-205. doi:10.1249/MSS.0b013e318279a10a
26. Aubry A, Hausswirth C, Louis J, Coutts AJ, Le Meur Y, *Functional overreaching: the key to peak performance during the taper?*, Med Sci Sports Exerc, 2014, 46(9):1769-1777. doi:10.1249/MSS.0000000000000301
