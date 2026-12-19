# Data

Which files hold what, who writes them, and what is private. There is no database: JSON and JSON Lines files, readable and portable ([ADR 0003](../decisions/0003-poc-technical-choices.md), D-6).

> **TL;DR**
> - `private/` holds what the athlete writes; `data/` holds what MyCoach records; both are ignored by git and never enter the image.
> - Messages, outcomes, plans, usage and memory records are only appended: plans keep every version.
> - Every write takes one lock, `data/.write.lock`, so the server's threads, and any other process writing the same data such as a test, do not interleave writes or lose an update; the two rewrites of the athlete's choices also check the file did not change, in case the lock did not exclude the other writer.
> - Three things are rewritten: `facts.jsonl` when the athlete removes a fact (copied first to `removed_facts.jsonl`), an activity payload or its original file when it is fetched again, and the constraints file when a memory change is accepted (logged before and after).

## Files (Built)

| Path | Written by | Holds |
| --- | --- | --- |
| `private/identifiers.json` | Athlete | Identifiers to keep out of every model call |
| `private/heart_rate.json` | Athlete, or the profile page (`PUT /profile/performance`), which removes it when the section gives no heart rate | Maximum, resting and lactate threshold heart rate, each with the day it was tested (`max_bpm_tested_on`, `resting_bpm_tested_on`, `lactate_threshold_bpm_tested_on`, `YYYY-MM-DD`, optional), coefficient set; the one source of the heart rate references the profile page shows and the planner reads (ADR 0027) |
| `private/constraints.json` | Athlete, an accepted proposal (`POST /memory/proposals/{proposal_id}/accept`), or the profile page (`PUT /profile/constraints`), which rewrites it whole; every write holds the write lock and the last one wins, an acceptance that read the file before a profile save being refused to be tried again | Weekly and dated commitments, availability, facilities, preferences: the coach's memory |
| `private/races.json` | Athlete, or the profile page (`PUT /profile/goals`) | Target races, rewritten whole by the Goals save, soonest first; may hold no race once the athlete removed the last one, the season then having no phases (ADR 0027) |
| `private/sports.json` | The profile page (`PUT /profile/sports`) | Each sport the athlete names, with its role in the season and the level in a goal sport; read by the profile page, by the guardrails, which refuse a coached session in a sport said not practised, and given to the planner, left out of its context when the file does not exist or lists no sport (ADR 0027) |
| `private/health.json` | The profile page (`PUT /profile/health`) | Each body area at risk the athlete records, from a fixed list, with its history in a line, its status (fine, to watch, painful) and the day of its last episode; read by the profile page, by the guardrails, which keep a painful area in conservative mode, by today's check-ins, and given to the planner, left out of its context when the file does not exist or lists no area (ADR 0027) |
| `private/interaction.json` | The profile page (`PUT /profile/interaction`) | How the athlete likes the coach to talk to them: the answer length (short, detailed) and when the reasons are given (always, on demand); read by the profile page and added to the system message and the context of each planning and replanning request, left out when the file does not exist (ADR 0027) |
| `private/training-references.json` | Athlete, or the profile page (`PUT /profile/morphology`, `PUT /profile/performance`) | Free-form training references sent to the planner; rewritten whole by the profile page under the write lock, every key it does not edit kept; the profile page shows its weight (`weight_kg`) with the day it was set (`weight_set_on`, `YYYY-MM-DD`), FTP (`ftp_w`) and VMA (`vma_kmh`) with the day each was tested (`ftp_tested_on`, `vma_tested_on`), each read on its own key, and a date of all the tests (`tested_on`) written by hand before the first Performance save, shown as the day of the FTP or the VMA that has no day of its own. The Performance save removes `tested_on` and the copy of the heart rate (`heart_rate`), which the page never shows (ADR 0027) |
| `data/garmin_connect/activities/<id>.json` | A fetch (`POST /fetches`) | Raw activity payloads |
| `data/garmin_connect/quarantine/<id>.json` | A fetch | Payloads with an impossible measurement, with the reasons |
| `data/garmin_connect/removed/<id>.json` | A removal from the activities table (`POST /activities/{activity_id}/removal`); deleted by its undoing or a new fetch of it | The removed activity's payload and the facts removed with it (ADR 0023) |
| `data/garmin_connect/files/<id>.zip` | Planned (AC-704): nothing writes it since the commands were removed | Original FIT files |
| `data/coach/messages.jsonl`, `outcomes.jsonl` | A message (`POST /messages`) | The athlete's messages, and whether each was understood |
| `data/coach/facts.jsonl` | A message, an effort tapped in the activities table (`POST /efforts`), a removal (`POST /facts/removals`), an activity removed or brought back, a session of today said done or skipped from the brief, a water-polo session added, corrected, removed or brought back from the activities table (`/water-polo/...`) | Facts recorded from messages, and from taps (ADR 0015); a reported session carries the practice or match of a water-polo session when said, and the identifier of a session added from the table, shared by its corrections (ADR 0026) |
| `data/coach/removed_facts.jsonl` | A removal, of facts, of an activity or of a water-polo session | Facts the athlete removed, with when; those of a water-polo session also carry the identifier of their removal, which its Undo names. Kept there even once an activity or a session is brought back |
| `data/coach/memory_proposals.jsonl`, `memory_decisions.jsonl`, `memory_changes.jsonl` | A message, a decision on a proposal | Proposed changes, decisions, and each written change before and after |
| `data/plans/<monday>.jsonl` | A week proposal (`POST /week-proposals`) or a replanning (`POST /week-replans`) | Every version of a week's plan, with its author |
| `data/usage/model_usage.jsonl` | Every model call | Tokens per call |
| `data/jobs/<id>.json` | The API server | One slow operation run in the background (week proposal, fetch, message): its kind, status, when it was asked for and ended, and its result or why it failed; rewritten when it starts and ends. A file that cannot be read stops new jobs, its name in the server log: remove it to go on |
| `knowledge/` and `knowledge/rules/*.toml` | Contributors, reviewed | Coaching knowledge and the numbers code applies; public |

## Concurrent writes (Built)

The server writes from several threads, and another process, such as a test or a script, may write the same data at the same time ([ADR 0008](../decisions/0008-concurrent-writes.md)). Every store write goes through `mycoach.write_lock`:
- one lock file, `data/.write.lock`, locked with the operating system's own lock through filelock (`flock` on Linux and macOS, `LockFileEx` on Windows), and a lock between the threads of the process; it is never read as data;
- held across a whole read and write: accepting or rejecting a memory proposal, removing facts, storing a new version of a week; never during a model call;
- a write that waits more than 30 s stops with an error naming the lock file;
- readers do not take it.

Accepting a memory proposal and removing facts read the file again under the lock before replacing it, and stop with an error if it changed. That only happens when the lock did not exclude the other writer, as reported for bind mounts of Docker Desktop on macOS; the athlete then tries again. The check makes a lost update unlikely and visible, not impossible: two writers can still pass it at the same moment, and appends are protected by the lock alone.

The monthly token budget is read before a model call and the usage appended after it, so that read and write cannot hold the lock: two calls at the same time may overshoot the budget by one call.

## Main records (Built)

```mermaid
erDiagram
    ATHLETE_MESSAGE ||--o{ FACT : "states"
    ATHLETE_MESSAGE ||--|| MESSAGE_OUTCOME : "processed as"
    ATHLETE_MESSAGE ||--o{ MEMORY_PROPOSAL : "may propose"
    FACT ||--o| REMOVED_FACT : "moved to when removed"
    MEMORY_PROPOSAL ||--o| MEMORY_DECISION : "accepted or rejected"
    MEMORY_DECISION ||--o| MEMORY_CHANGE : "writes when accepted"
    MEMORY_CHANGE }o--|| ATHLETE_CONSTRAINTS : "rewrites"
    ATHLETE_CONSTRAINTS ||--o{ PLANNED_COMMITMENT : "placed in a week"
    STORED_PLAN ||--|| WEEK_PLAN : "wraps one version of"
    WEEK_PLAN ||--o{ PLANNED_COMMITMENT : "holds"
    WEEK_PLAN ||--o{ PLANNED_SESSION : "holds"
    ACTIVITY ||--o{ FACT : "rated by, matched on day and sport family"

    ATHLETE_MESSAGE {
        string message_id
        datetime received_at
        string text
    }
    FACT {
        string kind "session, check_in, unavailability"
        string message_id
        date day
    }
    ACTIVITY {
        string source_id
        string sport_family
        datetime start_local
        float duration_s
    }
    STORED_PLAN {
        int version
        string author "coach or athlete"
        datetime created_at
    }
    PLANNED_SESSION {
        date day
        string slot
        string sport
        int zone
        int duration_minutes
    }
```

Facts are matched to activities when the load is computed, not stored together: an effort reported for a day and a sport family rates the one activity of that family that day.

## Privacy (Built)

- The repository holds no personal data; public docs describe the athlete generically (NFR-P4).
- What leaves the computer is described in [Language model](language-model.md) and [Context](context.md).
- Where the data live: the athlete's computer during the POC; for the MVP, a shared folder of the home NAS, with an encrypted copy off it ([ADR 0002](../decisions/0002-data-storage-location.md), [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md)); not built yet. Full export is a copy of the two folders (NFR-P3).

## Planned

- **Restoring a week version:** every version of a week is stored and the latest is the plan, applied at once (ADR 0018); restoring an earlier one stores it again with the athlete as author (issue #96).
- **Evening-out facts:** the day, alcohol or not and the bedtime when given (AC-105 to AC-108). They are health data: kept private, never proposed for memory, never sent to the planning model as text.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
