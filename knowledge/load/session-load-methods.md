---
id: load/session-load-methods
title: Quantifying the load of one session
domain: load
status: draft
evidence: strong
applies_to: [running, trail, cycling, swimming, water-polo, strength]
related: [load/systemic-vs-mechanical, load/load-monitoring, load/heart-rate-effort-estimate, load/power-and-pace-effort-estimate]
last_reviewed: null
---

# Quantifying the load of one session

## Summary
The session rating of perceived exertion (sRPE) method, minutes multiplied by a 0 to 10 effort rating, is the most widely validated internal load measure across sports, water-polo, swimming and cycling included [1][2][5][6]. Heart rate methods (TRIMP) are useful cross-checks but depend on individual heart rate parameters and do not compare across sports [7][11] (see Nuances). Power and pace scores (TSS) are specific to one sport and proprietary [10].

## Key points
- **sRPE.** Load in arbitrary units (AU) = session duration in minutes x the athlete's rating of the whole session on the Foster modified CR-10 scale, asked about 30 minutes after the session ("How was your workout?") [1][2]. The rating is robust to a delay from 5 minutes to 24 hours [13], and up to two weeks according to a later review [14].
- **Scale anchors.** 0 rest, 1 very very easy, 2 easy, 3 moderate, 4 somewhat hard, 5 hard, 7 very hard, 10 maximal; 6, 8 and 9 have no label [1][2]. The modified scale derives from Borg's CR-10 [15].
- **Validity.** Correlations with heart rate load are reported in soccer, swimming, cycling, basketball and youth water-polo (up to r = 0.88 in water-polo) [1][4][5][6]; a review of 36 studies finds validity and internal consistency good [2].
- **Reliability is limited.** One laboratory cycling study of 10 people rated the test-retest variation of sRPE as poor (28 %, against 16 % for Banister TRIMP) [11]; repeated-bout r = 0.88 for sRPE against 0.98 for heart rate [12].
- **Summing across sports** is the accepted use of sRPE [1][2][14], but no study shows that one unit of water-polo equals one unit of running for adaptation or injury.
- **Banister TRIMP.** Load = minutes x ΔHR x 0.64 e^(1.92 ΔHR) with male coefficients, or x 0.86 e^(1.67 ΔHR) with female coefficients, where ΔHR = (average HR - resting HR) / (maximum HR - resting HR), the fraction of heart rate reserve [8] (limited evidence for the coefficients until checked against the full text). It needs correct maximum and resting heart rates, and an average hides intervals.
- **Edwards TRIMP** sums minutes in five zones of 50-60, 60-70, 70-80, 80-90 and 90-100 % of maximum heart rate, weighted 1 to 5 [9] (weights to check in the original book). It only applies to zones defined that way, and is not used here.
- **No validated mapping** turns a verbal level into an RPE number [1][2]. Foster's CR-10 words would give easy 2, moderate 3, hard 5 [1], but a verbal "hard" can mean anything from 5 to 10. The coach therefore uses the athlete's own four-band reading of the 0 to 10 scale (practice, not validated): easy 1-3, moderate 4-6, high (sustained) 7-8, maximal 9-10, each counted at the middle of its band, rounded half up.
- **Missing heart rate.** sRPE stands alone as an internal load measure [2][3][14]; no source supports inventing a heart rate.

## Nuances and limits
- For water-polo, sRPE agreed with heart rate methods (r = 0.88 overall, 0.69 to 0.92 by session) [6]; whether some session types bias it is to check in the full text.
- Heart rate is lower in water and maximum heart rate differs by sport, so TRIMP from swimming or water-polo does not compare with running.
- A band is a range, not a rating: a load estimated from it is shown with its range, and its middle can be off by up to 1 point of effort.

## How the coach uses it
- Systemic load of a session = sRPE, summed across all sports.
- The RPE comes from the athlete's rating. Without one, a recorded activity with an average heart rate counts with an effort estimated from it, as `load/heart-rate-effort-estimate` describes, and a ride with power or a flat run with a pace counts with one estimated from them, as `load/power-and-pace-effort-estimate` describes, marked as estimated with its range; when none can be estimated, the systemic load is unknown and flagged, and the debrief asks for it.
- An imported activity without a rating still counts: its duration, its heart rate (the TRIMP cross-check, its imported intensity) and its running exposure are shown; only its sRPE waits for the rating.
- A verbal level the athlete gives about a session done, during or after it, with or without an activity recorded for it, maps to the band of `rules/rpe-category-anchors.toml`, and the load is marked as estimated from a level, with its range. A rated effort replaces it. A level announced before a session is what was expected, not what was felt: it may shape the plan (AC-203) but never becomes an effort, adds no load until the session is imported or reported, and never replaces the values of an imported activity.
- Banister TRIMP, with the coefficients of `rules/banister-trimp.toml`, is still computed apart, as a cross-check, only for activities with an average heart rate and when the athlete's maximum and resting heart rates and coefficient set are known. It is never added to sRPE and never compared across sports.
- TSS is not used.

## Safety notes
Not directly relevant: load figures inform the coach, they never diagnose. Pain and injury follow their own cards.

## Sources
1. Foster C et al., *A new approach to monitoring exercise training*, J Strength Cond Res, 2001, 15(1):109-115. doi:10.1519/00124278-200102000-00019
2. Haddad M et al., *Session-RPE method for training load monitoring: validity, ecological usefulness, and influencing factors*, Front Neurosci, 2017, 11:612. doi:10.3389/fnins.2017.00612
3. Impellizzeri FM, Marcora SM, Coutts AJ, *Internal and external training load: 15 years on*, Int J Sports Physiol Perform, 2019, 14(2):270-273. doi:10.1123/ijspp.2018-0935
4. Impellizzeri FM et al., *Use of RPE-based training load in soccer*, Med Sci Sports Exerc, 2004, 36(6):1042-1047. doi:10.1249/01.MSS.0000128199.23901.2F
5. Wallace LK, Slattery KM, Coutts AJ, *The ecological validity and application of the session-RPE method for quantifying training loads in swimming*, J Strength Cond Res, 2009, 23(1):33-38.
6. Lupo C, Capranica L, Tessitore A, *The validity of the session-RPE method for quantifying training load in water polo*, Int J Sports Physiol Perform, 2014. 9(4):656-660. PMID 24231176
7. Borresen J, Lambert MI, *The quantification of training load, the training response and the effect on performance*, Sports Med, 2009, 39(9):779-795. PMID 19691366 (to check: only the title was seen; cited for the overview of TRIMP methods)
8. Morton RH, Fitz-Clarke JR, Banister EW, *Modeling human performance in running*, J Appl Physiol, 1990, 69(3):1171-1177. doi:10.1152/jappl.1990.69.3.1171 (coefficients to check against the full text)
9. Edwards S, *The Heart Rate Monitor Book*, Feet Fleet Press, 1993 (to check: not read)
10. TrainingPeaks, *Normalized Power, Intensity Factor and Training Stress Score*, https://www.trainingpeaks.com/learn/articles/normalized-power-intensity-factor-training-stress/ (practice source)
11. Wallace LK et al., *Establishing the criterion validity and reliability of common methods for quantifying training load*, J Strength Cond Res, 2014, 28(8):2330-2337.
12. Herman L et al., *Validity and reliability of the session RPE method for monitoring exercise training intensity*, S Afr J Sports Med, 2006, 18(1):14-17. https://journals.assaf.org.za/index.php/sajsm/article/view/247
13. Christen J et al., *Temporal robustness of the session rating of perceived exertion*, Int J Sports Physiol Perform, 2016, 11(8):1088-1093. doi:10.1123/ijspp.2015-0438
14. Foster C et al., *25 years of session rating of perceived exertion: historical perspective and development*, Int J Sports Physiol Perform, 2021, 16(5):612-621. doi:10.1123/ijspp.2020-0599
15. Borg GA, *Psychophysical bases of perceived exertion*, Med Sci Sports Exerc, 1982, 14(5):377-381. doi:10.1249/00005768-198205000-00012
