# 0027: The athlete's profile is shown on a page of its own, read-only, by section

- **Status:** Accepted
- **Date:** 2026-12-04
- **Related needs:** N-06, N-08, N-12, N-14
- **Related:** AC-1100 to AC-1102; issues #158 (this page), #159 to #166 (one edit per section); ADR 0002 (data storage location), ADR 0022 (the coach replans by itself)

> **TL;DR**
> - A Profile link in the header opens `/profile`: what the coach reads about the athlete, in eight sections, read-only.
> - Each value comes from one file of the private folder, validated into a typed model. A missing value is said missing with what it is used for; a file that cannot be read is named, and the other sections still show.
> - `heart_rate.json` is the one source of the heart rate references; the copy in the training references is not shown.
> - Sections whose content is only free text today (Profile, Health, Interaction preferences) say that nothing the coach reads is recorded there yet: their typed fields come with their edit.

## Context

The athlete's personal data lives in files of the private folder, outside the repository: the heart rate profile, the training references, the races and the constraints, plus a free-text profile. Only the code reads them; to check a value, the athlete opens the files by hand, and nothing shows what the coach bases its plans on. The free-text profile is read by nobody.

The POC scope has no profile screen, so it needs this record.

## Options considered

The athlete chose on 2026-12-03 (one issue for the page, one per section to edit it; free text becomes typed fields the coach actually reads, a field nobody reads is not added; a value computed by code updates at once after an edit) and on 2026-12-04:

1. **Placement.** A page of its own at `/profile`, reached from a Profile link in the header (chosen); or a tab beside the coach's tabs on the daily view. The profile is consulted now and then, not in the daily loop, and the daily view is already full.
2. **Heart rate source.** The heart rate values are written twice: in `heart_rate.json` and in a `heart_rate` block of the training references. `heart_rate.json` (chosen), which the effort estimate and the load already read; or the training references, which would move every reader. No fallback chain: the page never reads the other copy.

## Decision

- **Sections, in this order.** Profile, Morphology, Performance, Training zones, Goals, Constraints and availability, Health, Interaction preferences. `GET /profile` answers the four that hold values the coach reads (Morphology, Performance, Goals, Constraints and availability) in one record; the web app formats them, and shows the other four as fixed text until they hold values.
- **Where each value is read.**

  | Section | Values | File |
  | --- | --- | --- |
  | Morphology | Weight (`weight_kg`) | `training-references.json` |
  | Performance | Maximal, resting and lactate threshold heart rate | `heart_rate.json` |
  | Performance | Threshold power (`ftp_w`), maximal aerobic speed (`vma_kmh`), date of the tests (`tested_on`, `YYYY-MM-DD`) | `training-references.json` |
  | Training zones | Computed from the Performance references (issue #162) | none |
  | Goals | The target races | `races.json` |
  | Constraints and availability | Weekly and dated commitments, availability by day, facilities, preferences | `constraints.json` |
  | Profile, Health, Interaction preferences | Nothing typed yet: the free-text profile is read by nobody | none |

- **The page reads what the coach reads.** Each file is read with the model the coach reads it with: the heart rate file with the heart rate profile, the races and the constraints with theirs. The training references are a free JSON object the planner reads whole, so each value the page shows is read on its own key: the threshold power and the maximal aerobic speed as the effort estimate reads them, the weight as a positive number and the date of the tests as a date.
- **A missing value is said, never guessed.** A value is listed missing, with what it is used for, when its file or its key is absent, and nothing is shown in its place. Reading the page never fails because one value is missing.
- **A file or a value that cannot be read.** A file the coach refuses is named in its section, by its file name only, never its folder or its content, with the values it lacks said missing: a heart rate file without a resting heart rate is named, and the resting heart rate said missing, as the coach cannot use the file. A value of the training references written in a form the coach cannot use is said not readable on its own row. The other sections show their values.
- **Read-only.** Nothing is edited on the page; each section gets its edit in its own issue, which adds the typed fields a section needs.

## Consequences

- The private folder keeps its files and formats: the page reads what the coach reads, so a value the athlete wrote but no code reads is not shown.
- The `heart_rate` block of the training references is no longer shown anywhere; it still reaches the planner with the rest of the training references until the Performance edit (#161) leaves each value in one file.
- Where the private files finally live stays open with ADR 0002.
