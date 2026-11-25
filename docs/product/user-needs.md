# User needs

Needs are expressed from the athlete's point of view and are **solution-agnostic**.
Priority uses MoSCoW for the **first usable version** (Must / Should / Could / Won't now).

## Summary

| ID | Need | Priority |
| --- | --- | --- |
| N-01 | Goal-driven, periodised season plan toward two trail races | Must |
| N-02 | Global load management across all activities | Must |
| N-03 | Fast replanning when availability changes | Must |
| N-04 | Integration of fixed water-polo sessions | Must |
| N-05 | Facility- and environment-aware sessions | Should |
| N-06 | Automatic use of objective training data | Must |
| N-07 | Low-friction capture of subjective state | Must |
| N-08 | Conversational coach with long-term memory | Must |
| N-09 | Proactive check-ins | Must |
| N-10 | Support for regularity and consistency | Should |
| N-11 | Injury-risk detection and safe escalation | Must |
| N-12 | Expert-level, transparent reasoning | Must |
| N-13 | Affordable running cost | Must |
| N-14 | Data ownership and portability | Should |
| N-15 | Sessions delivered to the device as structured workouts | Must |
| N-16 | Race-week and race-day support | Should |
| N-17 | Post-race / post-block review and learning | Could |
| N-18 | Absorb free, competitive group sessions | Must |
| N-19 | Trail- and ultra-specific preparation | Must |
| N-20 | Simple visual plan view | Should |
| N-21 | Injury-prevention strength and mobility routines | Must |

---

## Details

### N-01: Goal-driven, periodised season plan (Must)
**As** an athlete with two equal-priority races 12 weeks apart (a ~43 km trail in early April 2027, then a ~58 km trail in late June 2027), **I want** a season plan with two peaks, each with its taper, plus the recovery and rebuild between them, **so that** I perform at my best in both.
- The plan states the goals, phases, weekly intent and key sessions.
- The plan is consistent with my current fitness, inferred from history.
- Training intensity follows a pyramidal distribution as a guideline. The coach may deviate and must explain why.
- Long-term structure persists even when individual days change.

### N-02: Global load management (Must)
**As** a multi-sport athlete, **I want** the coach to account for load from *every* activity (running, cycling, swimming, water-polo, strength), **so that** I avoid overload and injury.
- Each activity contributes to a common view of load and fatigue.
- The coach distinguishes *systemic* load (cardio) from *mechanical/impact* load
  (running-specific). Example: hard cycling ≠ hard running for the legs' tissues.
- Unplanned activities are absorbed into the plan.

### N-03: Fast replanning (Must)
**As** someone with a variable schedule, **I want** to tell the coach "this week I can only train Tuesday, Thursday and Sunday" and receive an adapted week, **so that** I stay on track without doing the planning myself.
- Replanning keeps the week's priorities: key sessions are protected and filler sessions are dropped.
- The coach explains what was dropped and why.
- Missed sessions are not blindly pushed onto later days.
- New inputs during the week (an unavailable day, a poor night, an evening out, an unplanned hard session) replan the days to come, never the days already past.

### N-04: Water-polo integration (Must)
**As** a member of a leisure water-polo team, **I want** practices and matches to be fixed anchors in my plan, **so that** hard running sessions are not scheduled where they conflict.
- Water-polo sessions are known in advance (recurring + match dates).
- Their intensity is **uncertain**: the coach plans with an estimate and adjusts after the fact from actual data and how I felt.

### N-05: Facility- and environment-aware sessions (Should)
**As** an athlete with limited facilities, **I want** sessions that fit the real context (pool hours, weather, indoor-only, travel), **so that** I can actually do them.
- I can declare constraints ("travelling, no pool, treadmill only").
- The coach can propose equivalent alternatives (e.g. indoor bike instead of outdoor ride).

### N-06: Automatic objective data (Must)
**As** an athlete with a watch, **I want** completed activities and health metrics to reach the coach without manual entry, **so that** its decisions are based on facts.
- Completed activities (sport, duration, distance, intensity, HR, pace/power).
- Recovery-related metrics when available (sleep, resting HR, HRV, etc.). These will be **partial** because the watch is only worn at night sometimes, so the coach must work with or without them.
- Gaps or missing data are detected and handled gracefully (ask, don't assume).

### N-07: Low-friction subjective input (Must)
**As** a busy athlete, **I want** to report how I feel (RPE, soreness, sleep quality, stress, pain) in a few seconds by text or voice, **so that** the coach knows what the data cannot show.
- Free-form natural language is accepted ("legs heavy, slept badly").
- The coach asks short follow-ups only when needed.

### N-08: Conversational coach with memory (Must)
**As** a user, **I want** to talk to my coach and have it remember my history, preferences, past injuries and previous discussions, **so that** I never have to repeat myself.
- Questions are answered in context ("why intervals today?", "can I swap Saturday and Sunday?").
- Long-term facts (injuries, preferences, constraints) are remembered and can be corrected.
- I can see and edit what the coach "knows" about me.

### N-09: Proactive check-ins (Must)
**As** an athlete, **I want** the coach to reach out at the right moments, **so that** I benefit from follow-up without having to ask.
- **Pre-session brief**: what, why, target intensities.
- **Post-session debrief**: compare planned with actual and collect feelings.
- **Weekly review and next-week plan.**
- **Alerts**: overload trend, missed key session, conflict with schedule.
- Default rhythm: a morning brief, a debrief after each session, and a Sunday-evening review.
- Frequency and timing can be configured. The coach should not be noisy.

### N-10: Regularity support (Should)
**As** an athlete who values consistency, **I want** the coach to favour regular, sustainable training over heroic sessions, **so that** I build fitness without breaks.
- Streaks or consistency indicators are a means, not an end.
- Minimum viable sessions are offered when time is short ("20 min easy is better than nothing").

### N-11: Injury-risk detection and safe escalation (Must)
**As** an athlete who wants to stay healthy, **I want** the coach to detect warning signs (load spikes, persistent pain, poor recovery) and react conservatively, **so that** I avoid injury.
- Reported pain triggers specific questions and a more cautious plan.
- Red flags lead to a recommendation to see a health professional. The coach never diagnoses.
- The coach is transparent about its uncertainty.
- Known areas to watch are listed in the private athlete profile (lower-limb injury history). Trail descents, technical terrain and sudden increases in volume or elevation are specific risk factors.

### N-12: Expert, transparent reasoning (Must)
**As** an advanced athlete, **I want** the coach to use proper training concepts and explain its choices, **so that** I can trust it, challenge it, and learn.
- Every plan change comes with its rationale.
- I can override any decision, and the coach adapts and remembers the override.

### N-13: Affordable running cost (Must)
**As** the person paying for it, **I want** the running cost to stay well below a human coach's fee, **so that** the project solves the original problem.
- Target: **< 10 €/month** for all running costs, monitored (see Q-21).

### N-14: Data ownership and portability (Should)
**As** the owner of my data, **I want** to export everything (plan, history, memory, conversations) in open formats and to be able to switch components, **so that** I am never locked in.

### N-15: Structured workouts on the device (Must)
**As** a watch user, **I want** planned sessions to appear on my device as structured workouts, **so that** I can follow targets during the session without memorising them.
- When the plan changes, the workouts on the device are updated.
- If automatic delivery is unavailable, the workout can still be exported or entered manually as a fallback.

### N-16: Race-week and race-day support (Should)
**As** a racer, **I want** taper guidance, a pacing strategy, and logistics/nutrition reminders, **so that** I execute well on race day.

### N-17: Review and learning (Could)
**As** a self-improving athlete, **I want** post-block and post-race reviews of what worked, **so that** the next cycle is better.

### N-18: Absorb free, competitive group sessions (Must)
**As** someone who loves riding and running hard with friends, without a plan, **I want** the coach to treat these outings as a valued part of my training, **so that** I keep the fun without wrecking the plan.
- I can announce an outing in advance ("group MTB ride Saturday, will be hard") or simply do it. The coach detects it afterwards.
- The coach assumes **high intensity** by default for these outings and rebalances the surrounding days.
- When an outing is announced, the coach may suggest how to use it (e.g. "count it as your weekly intensity") rather than forbid it.
- The coach never moralises about unplanned sessions. It adapts, and only warns when cumulative load becomes risky.

### N-19: Trail- and ultra-specific preparation (Must)
**As** a trail runner preparing 43 km / 1,530 m D+ and then ~58 km, **I want** preparation specific to these demands, **so that** I am ready for the terrain and the duration.
- Elevation work: climbing, hiking with or without poles, and **downhill resistance**, which matters for quadriceps and ankles.
- Progressive long outings (time on feet), possibly back-to-back sessions.
- **Race fueling and hydration strategy**, practised in training.
- Gear and logistics rehearsal on long outings.
- Adapted to the training terrain actually available (Q-15).

### N-20: Simple visual plan view (Should)
**As** a user, **I want** to glance at my week and season at a glance, **so that** I don't need to ask the chat for an overview.
- A read-mostly view. Changes still go through the conversation, or are simple actions like moving a session.

### N-21: Injury-prevention strength and mobility (Must)
**As** an athlete who does no strength work today, **I want** short, progressive strength and mobility routines targeting my risk areas, **so that** I reduce injury risk.
- Focus: the areas to watch from the private athlete profile, plus hips/glutes and quadriceps for descents.
- Short sessions (around 10-20 min) that fit busy days and that the coach tracks like any other session.
