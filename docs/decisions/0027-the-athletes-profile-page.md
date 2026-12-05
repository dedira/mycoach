# 0027: The athlete's profile is shown on a page of its own, read-only, by section

- **Status:** Accepted
- **Date:** 2026-12-04
- **Related needs:** N-06, N-08, N-12, N-14
- **Related:** AC-1100 to AC-1102, AC-1103, AC-1104 (deprecated), AC-1105 to AC-1115, AC-1123, AC-1124, AC-1120 to AC-1122, AC-125; issues #158 (this page), #162 (training zones), #159 to #166 (one edit per section), #174 (the effort bands of power and speed follow the zones); ADR 0002 (data storage location), ADR 0022 (the coach replans by itself)

> **TL;DR**
> - A Profile link in the header opens `/profile`: what the coach reads about the athlete, in eight sections; each section is edited in place, one section per issue.
> - Each value comes from one file of the private folder, validated into a typed model. A missing value is said missing with what it is used for; a file that cannot be read is named, and the other sections still show.
> - `heart_rate.json` is the one source of the heart rate references; the copy in the training references is not shown.
> - The training zones are computed by code from the Performance references with rules of `knowledge/rules/`: heart rate from the reserve, for running and for cycling, speed from the VMA, power from the FTP. A missing reference leaves its ranges empty and is named.
> - Sections whose content is only free text today (Profile, Health, Interaction preferences) say that nothing the coach reads is recorded there yet: their typed fields come with their edit.

## Context

The athlete's personal data lives in files of the private folder, outside the repository: the heart rate profile, the training references, the races and the constraints, plus a free-text profile. Only the code reads them; to check a value, the athlete opens the files by hand, and nothing shows what the coach bases its plans on. The free-text profile is read by nobody.

The POC scope has no profile screen, so it needs this record.

## Options considered

The athlete chose on 2026-12-03 (one issue for the page, one per section to edit it; free text becomes typed fields the coach actually reads, a field nobody reads is not added; a value computed by code updates at once after an edit) and on 2026-12-04:

1. **Placement.** A page of its own at `/profile`, reached from a Profile link in the header (chosen); or a tab beside the coach's tabs on the daily view. The profile is consulted now and then, not in the daily loop, and the daily view is already full.
2. **Heart rate source.** The heart rate values are written twice: in `heart_rate.json` and in a `heart_rate` block of the training references. `heart_rate.json` (chosen), which the effort estimate and the load already read; or the training references, which would move every reader. No fallback chain: the page never reads the other copy.
3. **Training zones** (issue #162, chosen on 2026-12-04):
   - Heart rate zones from the heart rate reserve, resting and maximal (chosen), already read by the effort estimate; or from the lactate threshold heart rate, which the athlete may not have measured.
   - Zone names only (chosen): recovery, endurance, tempo, threshold, VO2max, anaerobic, sprint; or the session words of each vocabulary beside them, which stay in the knowledge card.
   - Heart rate sets: running and cycling (chosen), each from a study placing the same five zones on measured thresholds; or the running set alone, which may place an endurance ride one zone too high.
   - Zone 1 from rest and from a stop (chosen), so every effort below zone 2 is zone 1; or the floors of the studies (50 % of the reserve, 43 % of VMA), which leave easy efforts in no zone.
   - Speed zone 6 above 105 % of VMA (chosen), where zone 5 ends; or above 110 %, which leaves 105 to 110 % in no zone.
   - Effort bands: state the difference (chosen) and align them in issue #174; or change the effort band rules now, which moves the load of every recorded session.
   - Effort bands, on 2026-12-04 (issue #174): power and speed take their band from the zone they fall in (chosen); heart rate keeps its own bands, as it places the average of a whole session, which hides its intervals, and its high band starts at the athlete's lactate threshold. Aligning all three would make easy any session averaging up to 77 % of the reserve and leave no maximal band from heart rate; keeping all separate would leave a ride or a run in one zone on the profile and another band in the load.

## Decision

- **Sections, in this order.** Profile, Morphology, Performance, Training zones, Goals, Constraints and availability, Health, Interaction preferences. `GET /profile` answers the six that hold values the coach reads or computes (Profile, Morphology, Performance, Training zones, Goals, Constraints and availability) in one record; the web app formats them, and shows the other two as fixed text until they hold values.
- **Where each value is read.**

  | Section | Values | File |
  | --- | --- | --- |
  | Morphology | Weight (`weight_kg`) | `training-references.json` |
  | Performance | Maximal, resting and lactate threshold heart rate, each with the day it was tested; coefficient set of the heart rate impulse | `heart_rate.json` |
  | Performance | Threshold power (`ftp_w`) and maximal aerobic speed (`vma_kmh`), each with the day it was tested (`ftp_tested_on`, `vma_tested_on`, `YYYY-MM-DD`); a date of all the tests (`tested_on`) written by hand before the first save | `training-references.json` |
  | Training zones | Computed from the Performance references and the zone rules | none |
  | Goals | The target races | `races.json` |
  | Constraints and availability | Weekly and dated commitments, availability by day, facilities, preferences | `constraints.json` |
  | Profile | Each sport with its role (goal, cross-training, fixed commitment, social, not practised) and a level in each goal sport (beginner, intermediate, advanced) | `sports.json` |
  | Profile | Usual running volume, computed from the runs recorded over the weeks the planner looks back on | none |
  | Health, Interaction preferences | Nothing typed yet: the free-text profile is read by nobody | none |

- **The page reads what the coach reads.** Each file is read with the model the coach reads it with: the heart rate file with the heart rate profile, the races and the constraints with theirs. The training references are a free JSON object the planner reads whole, so each value the page shows is read on its own key: the threshold power and the maximal aerobic speed as the effort estimate reads them, the weight as a positive number and the date of the tests as a date.
- **A missing value is said, never guessed.** A value is listed missing, with what it is used for, when its file or its key is absent, and nothing is shown in its place. Reading the page never fails because one value is missing.
- **A file or a value that cannot be read.** A file the coach refuses is named in its section, by its file name only, never its folder or its content, with the values it lacks said missing: a heart rate file without a resting heart rate is named, and the resting heart rate said missing, as the coach cannot use the file. A value of the training references written in a form the coach cannot use is said not readable on its own row. The other sections show their values.
- **Training zones.** Seven zones, each with its name and, where its system defines one, a range:
  - heart rate = resting + fraction x (maximum - resting), for running (`rules/running-heart-rate-reserve-zones.toml`) and for cycling (`rules/cycling-heart-rate-reserve-zones.toml`), from the same maximum; zones 6 and 7 have no heart rate range;
  - running speed = fraction x VMA, shown also as a pace per km (`rules/aerobic-speed-zones.toml`); zone 6 has no upper bound, zone 7 no range;
  - cycling power = fraction x FTP (`rules/threshold-power-zones.toml`), Coggan's levels; zone 6 has no upper bound, zone 7 no range.
  The bounds and their sources are in the card `principles/intensity-zones-and-session-types`, still a draft. Each range is rounded as a watch shows it: whole bpm and watts, a tenth of km/h, whole seconds per km. A system whose reference is missing or not readable shows no range and names the reference it needs; the code never estimates it from age.
- **Editing, section by section** (chosen on 2026-12-04, issues #159 to #166). Each section gets an Edit button that opens a form in place; Save writes the section's file of the private folder, Cancel leaves it unchanged. Shared rules:
  - The write takes the write lock, reads the file, applies the edit and replaces it atomically, keeping its permissions (a new file is readable by its owner only). A file the coach cannot read is never overwritten: the save is refused and names the file.
  - Every value is validated by the API into a typed record; a refused value is answered with the field it concerns and nothing is written.
  - Each value keeps only its latest figure, with the date it was set; there is no history of past values.
  - Saving a section that shapes the plan (Profile roles, Performance, Goals, Constraints and availability, Health) replans the rest of the current week when it has a plan and a day left (a sixth trigger of ADR 0022). Saving Morphology or Interaction preferences never replans.
  - `heart_rate.json` stays the one heart rate source: the first Performance save removes the `heart_rate` block from the training references.
  - `constraints.json` stays one file, written by both the edit and the coach's memory under the lock; the last write wins.
- **Performance edit** (issue #161). Each reference is typed with the day it was tested, never after today: a reference typed new starts dated today; one already recorded keeps its day, the threshold power and the aerobic speed taking the one date of all the tests when they have none of their own, and a heart rate recorded without its day starts with none, for the athlete to type, so a save never puts today in place of a real test day. A reference left empty is removed. The maximal and resting heart rates and the coefficient set (male or female, shown and editable) are saved together or not at all, which the form says before it lets the athlete save; a lactate threshold needs them, and the heart rates must stand resting, threshold, maximal. Plausible bounds: 25 to 250 bpm, 30 to 700 W, 5 to 30 km/h. The heart rate goes to `heart_rate.json`, removed when the section gives none; power and speed go to the training references, and the save removes their copy of the heart rate and their one date of all the tests. When the training references cannot be written, the heart rate file is put back as it was. The planner gets the heart rate from `heart_rate.json` in a context field of its own. The cycling power bests are left out. The efforts, the load and the zones follow at once.
- **Goals edit** (issue #163). The section lists every target race with its name, sport, date, optional start time, distance, optional climb and priority (A, B or C, the existing season phase rules giving A races the season's peaks). It is saved whole: a race left out is removed, and the file is written soonest race first. A race may not be added or moved to a day before today (422 naming `races.N.date`); a race on a day already recorded stays, and may still be renamed or reprioritised, as a race just run stays until the athlete removes it. A race needs a name, a date and a distance above zero, which the form says before it lets the athlete save. Removing the last A race is allowed: the season then has no phases, the header shows no race, and the Goals section says there is no A race. The free-text race goals (ambition, what success feels like) are left out: no code reads them. The weeks before the race and the season phases follow at once, as they are computed when read; the save replans the rest of the week (AC-1110 to AC-1112).
- **Constraints and availability edit** (issue #164). The section is saved whole: every weekly commitment (name, kind, sport, weekdays, optional start, duration and intensity) with the dates it is skipped, every dated commitment, the minutes and parts of the day available on each weekday, the facilities (indoor trainer, treadmill, pool days and length, hill access and climb per session, each one may stay unsaid) and the preferred long-run and rest days. It is validated as the coach reads `constraints.json`, so a section the planner could not read is refused naming its field: a commitment lasting no time, on no weekday or skipped on a day it does not happen, slots on a day of 0 minutes or minutes above 0 without slots, a day both a long-run and a rest day. The form says before saving when a commitment lacks its name, its weekday or date, or a duration above zero, or has an empty skipped date. The skipped dates are edited here: a one-off unavailable day stays a replanning message. The memory writes the same file when the athlete accepts a commitment told in the chat; one file, every write under the write lock, the last write wins; an acceptance that read the file before a profile save is refused, to be tried again, rather than written over it. The save replans the rest of the week (AC-1113 to AC-1115).
- **Profile edit** (issue #159). The free-text profile gives way to typed fields the planner reads: each sport the athlete names gets a role in the season (goal, cross-training, fixed commitment, social, not practised), and a goal sport a level (beginner, intermediate, advanced), required for a goal and refused for any other role; a sport left unsaid is not listed, and none is listed twice. They are saved to `sports.json` and given to the planner, which reads them in a context field left out when the file does not exist. The usual running volume is not typed: Q-02 makes the activity history the reference, so the section shows the weekly mean of the runs recorded over the weeks the planner looks back on, the baseline the planner caps the current week with, missing until a week of history is recorded and said unreadable, the other values still shown, when the activities cannot be read; a save listing no sport is given to the planner as not said, as the page says it; AC-1104, which refused a typed volume, is deprecated. A change of sport role shapes the plan, so the save replans the rest of the week (AC-1103, AC-1124).
- **Morphology edit** (issue #160). The weight, in kilograms from 30 to 250, is written to `weight_kg` of the training references with the day it was set in `weight_set_on` (`YYYY-MM-DD`), shown beside it. The other keys of the file are kept as they are. No replanning.

## Consequences

- The private folder keeps its files and formats: the page reads what the coach reads, so a value the athlete wrote but no code reads is not shown.
- The `heart_rate` block of the training references is no longer shown anywhere; it still reaches the planner with the rest of the training references until the first Performance save removes it (#161). From then on each value lives in one file.
- Where the private files finally live stays open with ADR 0002.
- A ride's power and a flat run's speed are placed in the zones the profile shows, and the zone gives the effort band (`rules/zone-effort-bands.toml`); `rules/threshold-power-effort-bands.toml` is removed and `rules/aerobic-speed-effort-bands.toml` keeps only its flat bound, as `rules/flat-run.toml` (issue #174, ADR 0017 amended). Estimates are recomputed when the load is read, so the load of past unrated sessions follows. Heart rate keeps its own bands (`rules/heart-rate-reserve-effort-bands.toml`): a session averaging zone 3 of heart rate may still be estimated moderate or high from its own bounds.
- The zone table the athlete keeps by hand in the training references is no longer needed by the page; it stays the athlete's own notes, kept by every save, which edits only its own keys.
- The zones follow a changed reference at once (AC-1121).
- Every planning and replanning request now carries the heart rate field, so their recorded answers were recorded again (#161).
