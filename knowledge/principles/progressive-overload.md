---
id: principles/progressive-overload
title: Progressive overload and limits on load increases
domain: principles
status: draft
evidence: limited
applies_to: [running, trail, cycling, swimming, water-polo, strength]
related: [load/load-monitoring, load/systemic-vs-mechanical, load/session-load-methods, principles/periodisation-double-peak, disciplines/cross-training-transfer, injury-prevention/achilles-tendinopathy, injury-prevention/pain-red-flags]
last_reviewed: null
---

# Progressive overload and limits on load increases

## Summary
Fitness improves only if load rises over time, and the consensus is that it should rise gradually [1]. How fast is "gradual" has no firm answer: the "10 % rule" did not prevent injuries in a randomised trial [2], and reviews find the link between weekly load changes and running injuries weak or conflicting [3][4][5]. The best running signal so far is a single run much longer than the recent longest run [6]. Every other number in this card is coaching practice.

## Key points
- **Consensus.** Load should be prescribed and progressed gradually, and monitored [1]. The consensus gives no single safe percentage.
- **The 10 % rule.** A graded programme built on 10 % weekly increases gave 20.8 % injured against 20.3 % with a standard programme, in 532 novice runners [2].
- **Weekly increases above 30 %.** In 874 novice runners, with a weekly distance increase above 30 % (over two weeks), no statistically significant differences in injury rates were found across the exposure groups; for distance-related injuries alone the hazard ratio was 1.59 (95 % CI 0.96 to 2.66, P = .07), an exploratory, non-significant result [7].
- **Reviews.** Training errors could not be linked to running injuries in a 2012 review [3]; only four studies on load changes were found in 2018, with very limited evidence that sudden changes raise risk [4]; a 2022 review still found conflicting evidence and judged the 10 % rule not justified [5].
- **Single-session spikes.** In 5,205 runners, a run longer than 110 % of the longest run of the previous 30 days raised the overuse injury rate, while week-to-week ratios showed no link [6]. This evidence is the basis of `rules/running-session-spike.toml`, set out in `load/systemic-vs-mechanical` (limited evidence: one cohort, recreational runners, road and mixed terrain).
- **Acute:chronic ratio.** Not used: see `load/load-monitoring` for why.
- **Step loading and recovery weeks.** Periodisation textbooks build load in steps, several loading weeks followed by an unloading week [8]. The usual 3:1 or 2:1 pattern and a 20 to 40 % volume cut are coaching practice, not tested in endurance trials.
- **Returning after a break.** Under 4 weeks of reduced training, aerobic markers already fall; beyond 4 weeks VO2max declines markedly, and recently gained fitness can be lost entirely [9][10]. Keeping some intensity and reducing frequency only moderately limits the loss [10]. How fast to rebuild after a break has no tested rule (practice).

## Nuances and limits
- All load and injury studies are observational except [2], in groups, mostly novices on road. None studies trail running, downhill or advanced athletes.
- A percentage depends on its base: 30 % of a low week is a small absolute change, of a high week a large one.
- Cross-training: cycling and swimming load the cardiovascular system with little impact on running tissues (see `load/systemic-vs-mechanical`). Systemic load is summed across sports; running progression is judged on running exposure only. No study tells how much cycling may replace running in a progression.

## How the coach uses it
- Running progression is checked session by session with the existing spike rule. No weekly percentage blocks a plan; a weekly change is shown as information.
- Systemic load (sRPE, all sports) is progressed by adding volume first, then intensity, never both in the same week (practice). Adding a new sport or a strength routine counts as a load increase.
- The plan places an unloading week after two or three loading weeks, with lower volume and the same kind of sessions (practice). A history of tendon or ankle injury favours the shorter cycle (practice).
- After a break, the spike rule keeps its behaviour of `load/systemic-vs-mechanical`: with no run in its look-back window there is no reference, the run is not flagged and the missing reference is shown. The return cap below covers that gap.
- A break caused by injury or pain does not follow the return cap: it follows `injury-prevention/pain-red-flags` and the return-to-run criteria of the injury cards.
- Rule to export to `rules/`: running return after a break, for a break without injury. Gap with no run: 14 days or more. During the first 14 days after the gap, the longest run stays at or below 0.5 times the longest run of the 30 days before the gap; for a gap longer than 28 days, at or below 0.3 times. This cap takes precedence over the spike rule during those 14 days. After them, the spike rule applies with post-gap runs only as its reference: runs before the gap no longer count. Unit: days, ratio of distance. Evidence: practice for every number (the 28-day boundary follows the 4-week split of [9][10]). Proposed, to be decided by a human. The post-gap reference is implemented as a filter on the reference of `rules/running-session-spike.toml`, whose ratio and window stay as they are.
- Rule to export to `rules/`: recovery week. At least one unloading week in every 4 weeks (after 2 or 3 loading weeks); its 7-day sRPE sum at most 0.8 times the mean of the preceding loading weeks. Unit: weeks, ratio of 7-day sRPE sum. Evidence: practice.
- Rule exported to `rules/weekly-running-volume.toml`: running distance of a planned week at most 1.2 times the weekly mean of the weeks before, over the days the activity history covers, with at least a week of history; without it, or with no run in it, no running is planned until runs are recorded or the return-after-break rule exists. Evidence: practice, a limit chosen for the POC; the data above give no weekly threshold.
- Rule exported to `rules/rest-days.toml`: at least one day a week without any session. Evidence: practice, chosen for the POC.
- The evidence [2][5][6][7] supports no weekly running threshold: the cap of `rules/weekly-running-volume.toml` is a practice choice, not a finding. The only figure with data is 30 % over 14 days [7], at limited evidence.

## Safety notes
A rising load never overrides pain. New or worsening pain in the Achilles tendon, ankle or any loaded structure stops the progression and follows `injury-prevention/pain-red-flags`. Pain that changes the running gait, pain at rest or at night, or swelling calls for a health professional before running again (practice).

## Sources
1. Soligard T et al., *How much is too much? (Part 1) International Olympic Committee consensus statement on load in sport and risk of injury*, Br J Sports Med, 2016, 50(17):1030-1041. doi:10.1136/bjsports-2016-096581
2. Buist I et al., *No effect of a graded training program on the number of running-related injuries in novice runners: a randomized controlled trial*, Am J Sports Med, 2008, 36(1):33-39. doi:10.1177/0363546507307505
3. Nielsen RO, Buist I, Sørensen H, Lind M, Rasmussen S, *Training errors and running related injuries: a systematic review*, Int J Sports Phys Ther, 2012, 7(1):58-75. PMID 22389869
4. Damsted C, Glad S, Nielsen RO, Sørensen H, Malisoux L, *Is there evidence for an association between changes in training load and running-related injuries? A systematic review*, Int J Sports Phys Ther, 2018, 13(6):931-942. doi:10.26603/ijspt20180931
5. Fredette A et al., *The association between running injuries and training parameters: a systematic review*, J Athl Train, 2022, 57(7):650-671. doi:10.4085/1062-6050-0195.21
6. Frandsen JSB et al., *How much running is too much? Identifying high-risk running sessions in a 5200-person cohort study*, Br J Sports Med, 2025, 59(17):1203-1210. doi:10.1136/bjsports-2024-109380
7. Nielsen RO et al., *Excessive progression in weekly running distance and risk of running-related injuries: an association which varies according to type of injury*, J Orthop Sports Phys Ther, 2014, 44(10):739-747. doi:10.2519/jospt.2014.5164
8. Bompa TO, Buzzichelli C, *Periodization: Theory and Methodology of Training*, 6th ed., Human Kinetics, 2019. ISBN 978-1-4925-4480-7 (step loading chapter to check against the book)
9. Mujika I, Padilla S, *Detraining: loss of training-induced physiological and performance adaptations. Part I: short term insufficient training stimulus*, Sports Med, 2000, 30(2):79-87. doi:10.2165/00007256-200030020-00002
10. Mujika I, Padilla S, *Detraining: loss of training-induced physiological and performance adaptations. Part II: long term insufficient training stimulus*, Sports Med, 2000, 30(3):145-154. doi:10.2165/00007256-200030030-00001
