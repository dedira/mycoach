# Acceptance criteria

The living specification of MyCoach's behaviour, written in Gherkin so that functional tests can execute it. Rules: [docs/practices/acceptance.md](../docs/practices/acceptance.md).

> **TL;DR**
> - One `.feature` file per capability. One scenario per behaviour, with a stable `@AC-xxx` ID.
> - Tags link each scenario to needs (`@N-xx`) and journeys (`@J-xx`), its status, and how it is verified.
> - Change a behaviour, change its scenario in the same pull request.

## Tags

| Tag | Meaning |
| --- | --- |
| `@AC-xxx` | Stable scenario ID, never reused |
| `@N-xx`, `@J-xx` | Needs and journeys covered |
| `@draft`, `@poc`, `@active`, `@deprecated` | Status |
| `@deterministic` | Verified by exact assertions on structured outputs |
| `@evaluated` | Scored by the model evaluation harness |

## Files

| File | Capability |
| --- | --- |
| [onboarding.feature](onboarding.feature) | Profile, goals, first plan |
| [planning.feature](planning.feature) | Proposing a week within the rules |
| [replanning.feature](replanning.feature) | Availability changes, overrides |
| [load-management.feature](load-management.feature) | Multi-sport load, water-polo, group sessions |
| [daily-loop.feature](daily-loop.feature) | Brief, debrief, activity import, missing data |
| [safety.feature](safety.feature) | Pain, red flags, load limits, no invented data |
| [memory.feature](memory.feature) | What the coach remembers, and editing it |
| [weekly-review.feature](weekly-review.feature) | End-of-week review and next week |
| [activity-source.feature](activity-source.feature) | Reading activities from the activity source |
| [privacy.feature](privacy.feature) | What may leave the athlete's computer, model budget |
| [understanding.feature](understanding.feature) | What is recorded from the athlete's free-text messages |
| [profile.feature](profile.feature) | What the coach reads about the athlete, shown by section |

## ID ranges

Each file owns a range so IDs stay stable: onboarding 001-099, replanning 100-199, load management 200-299, daily loop 300-399, safety 400-499, memory 500-599, weekly review 600-699, activity source 700-799, privacy 800-899, understanding 900-999, planning 1000-1099, profile 1100-1199, language 1200-1299.
