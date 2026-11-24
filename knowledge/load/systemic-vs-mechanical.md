---
id: load/systemic-vs-mechanical
title: Systemic and mechanical load across sports
domain: load
status: draft
evidence: moderate
applies_to: [running, trail, cycling, swimming, water-polo, strength]
related: [load/session-load-methods, load/load-monitoring, disciplines/cross-training-transfer (to write)]
last_reviewed: null
---

# Systemic and mechanical load across sports

## Summary
Training stresses two pathways that adapt and fail separately: the physiological one (heart, lungs, metabolism) and the biomechanical one (bones, tendons, muscles) [1]. A running injury happens when the load on a structure exceeds its capacity [2]. Cycling and swimming load the cardiovascular system but put little impact on the running tissues [3][4]; water-polo is assumed alike (practice), so the two loads are tracked apart and never merged into one number.

## Key points
- **Two channels.** Physiological and biomechanical load-adaptation pathways, each with internal and external measures [1].
- **Running injury model.** Injury follows when the cumulative load on one structure during a session exceeds its capacity, which itself drops during the session [2].
- **Low impact elsewhere.** Road cycling brings no bone-building benefit and swimmers have bone density close to sedentary people, attributed to the absence of impact [3][4]. This is indirect evidence for tendons and muscles.
- **Running exposure is what the evidence measures.** In a single cohort of 5,205 runners (limited evidence for this number), a single run longer than 110 % of the longest run of the previous 30 days raised the overuse injury rate (hazard ratios 1.64, 1.52 and 2.28 for spikes of more than 10-30 %, 30-100 % and 100 %); week-to-week ratios showed no link [5]. A weekly distance increase above 30 % was associated with injury without reaching significance [6].
- **Downhill running** is the standard model of eccentric muscle damage, and repeated exposure protects [7]; it changes step mechanics [8]. No validated formula weights metres of descent into a load (practice only).
- **Watch impact metrics** correlate weakly with tibial bone load across speeds and slopes [9]: not a measure of tissue load.
- **Effort-adjusted distance** (ITRA km-effort = km + D+/100, grade-adjusted pace from Minetti) describes metabolic cost or race difficulty, not mechanical load [10][11].

## Nuances and limits
- The cycling and swimming evidence concerns bone, not tendon or muscle.
- The running studies are observational, on road or mixed terrain, not trail specifically.
- Mountain biking has more impact than road cycling [3], still far from running.

## How the coach uses it
- Systemic load: every sport, through sRPE (see `load/session-load-methods`).
- Mechanical load: activities on foot only (running, trail, hiking), as raw exposure: distance, elevation gain, elevation loss and duration, without a weighted index. Cycling and swimming add no running mechanical load [3][4]; water-polo and strength are treated alike (practice: jumps and heavy lower-body work do load the legs, not tracked yet).
- Each run (running or trail) longer than the ratio of `rules/running-session-spike.toml` times the longest run in its look-back window is flagged, with the numbers. Hiking counts as exposure but is neither flagged nor used as the reference: the source studied runners only. With no run in the look-back window there is no reference: the run is not flagged, and the missing reference is shown. The flag informs the coach; it is not an injury prediction.
- Elevation loss is shown as its own trail exposure, never weighted.

## Safety notes
A flagged spike combined with reported pain follows the pain protocol (`injury-prevention/pain-red-flags`, to write).

## Sources
1. Vanrenterghem J et al., *Training load monitoring in team sports: a novel framework separating physiological and biomechanical load-adaptation pathways*, Sports Med, 2017, 47(11):2135-2142. doi:10.1007/s40279-017-0714-2
2. Bertelsen ML et al., *A framework for the etiology of running-related injuries*, Scand J Med Sci Sports, 2017, 27(11):1170-1180. doi:10.1111/sms.12883
3. Olmedillas H et al., *Cycling and bone health: a systematic review*, BMC Med, 2012, 10:168. doi:10.1186/1741-7015-10-168
4. Gómez-Bruton A et al., *Is bone tissue really affected by swimming? A systematic review*, PLoS One, 2013. doi:10.1371/journal.pone.0070119
5. Frandsen JSB et al., *How much running is too much? Identifying high-risk running sessions in a 5200-person cohort study*, Br J Sports Med, 2025, 59(17):1203-1210. doi:10.1136/bjsports-2024-109380
6. Nielsen RO et al., *Excessive progression in weekly running distance and risk of running-related injuries*, J Orthop Sports Phys Ther, 2014, 44(10):739-747. doi:10.2519/jospt.2014.5164
7. Bontemps B et al., *Downhill running: what are the effects and how can we adapt? A narrative review*, Sports Med, 2020. doi:10.1007/s40279-020-01355-z
8. Vernillo G et al., *Biomechanics and physiology of uphill and downhill running*, Sports Med, 2017, 47(4):615-629. doi:10.1007/s40279-016-0605-y
9. Matijevich ES et al., *Ground reaction force metrics are not strongly correlated with tibial bone load when running across speeds and slopes*, PLoS One, 2019, 14(1):e0210000.
10. Minetti AE et al., *Energy cost of walking and running at extreme uphill and downhill slopes*, J Appl Physiol, 2002, 93(3):1039-1046. doi:10.1152/japplphysiol.01177.2001
11. ITRA, *Discover trail running*, https://itra.run/About/DiscoverTrailRunning (practice source)
