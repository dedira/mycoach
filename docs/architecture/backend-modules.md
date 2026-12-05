# Back-end modules

How the Python package `mycoach` is split, and the rules on what may import what. Module level only; the docstrings carry the details.

> **TL;DR**
> - Five layers: the entry point (`mycoach.api`, the HTTP API, which also serves the web app; [ADR 0014](../decisions/0014-api-only-entry-point.md)), an application layer (`mycoach.application`) with the wiring and one function per operation, a domain that imports no store, adapter or network client (it may read the athlete's private files and `knowledge/`), adapters to external services, and stores for the files under `data/`.
> - The rules are checked by import-linter on commits that change Python code and in CI (`pyproject.toml`): a violation means the code is in the wrong place.
> - Every model call goes through one gateway; only the application layer may reach a provider.

## Layers (Built)

```mermaid
flowchart TB
    entry["Entry point<br/>mycoach.api"]
    application["Application layer<br/>mycoach.application"]
    subgraph domain["Domain: no store, adapter or network client"]
        understanding["understanding"]
        planning["planning, planning_context, replanning,<br/>planning_history, recorded_runs, guardrails,<br/>running_guardrails, axis_guardrails, sport_guardrails,<br/>conservative_mode, hardness, pain_check_ins,<br/>guardrail_report, week_plan,<br/>plan_deviations, season"]
        load["load, run_spikes,<br/>debrief, heart_rate,<br/>heart_rate_effort"]
        memory["memory, constraints,<br/>races, clock, days"]
        facts["facts, fact_references"]
        rules["rules, planning_rules,<br/>knowledge"]
        gateway["model_gateway, privacy,<br/>language_model"]
    end
    subgraph adapters["Adapters"]
        mistral["providers.mistral"]
        garmin["sources.garmin_personal_api"]
    end
    subgraph stores["Stores"]
        store["store: activities"]
        journal["journal: messages and facts"]
        planstore["plan_store"]
        memstore["memory_store"]
        usage["usage_log"]
        jobs["job_store"]
        lock["write_lock"]
    end

    entry --> application
    entry --> domain
    application --> domain
    application --> adapters
    application --> stores
    understanding --> gateway
    planning --> gateway
    gateway -. "LanguageModel protocol" .-> mistral
    gateway -. "UsageLog protocol" .-> usage
```

## Rules checked on commit and in CI (Built)

| Contract | What it means |
| --- | --- |
| Nothing imports the entry point | Nothing imports `mycoach.api`; it validates requests and shapes answers |
| The entry point reaches stores, sources and providers only through the application layer | `mycoach.api` imports no store, source, provider or the write lock itself |
| Only the entry point runs an operation | `mycoach.application` is imported by `mycoach.api` only |
| The domain does not depend on input or output | Domain modules import no store, write lock, adapter, application or entry point, `httpx`, `mistralai` or the web framework; some read files themselves (`constraints`, `races`, `heart_rate`, `rules`, `knowledge`, `privacy`) |
| The gateway depends on the model boundary, never on a provider | `model_gateway` knows the `LanguageModel` protocol, not Mistral |
| The application layer does not depend on the web framework | `mycoach.application` imports no `fastapi`, `starlette` or `uvicorn`, so changing the framework replaces only `mycoach.api` |
| Only the application layer reaches a model provider | `providers` is imported by `mycoach.application` only, so every call goes through the gateway |
| Adapters and stores are independent | None of them imports another |

## Modules (Built)

| Group | Modules | Role |
| --- | --- | --- |
| HTTP API | `api.app`, `api.reads`, `api.writes`, `api.brief_writes`, `api.water_polo_writes`, `api.profile_writes`, `api.jobs`, `api.week_jobs`, `api.errors`, `api.docs`, `api.web`, `api.server` | The FastAPI application under `/api/v1` and its OpenAPI document (committed in `docs/api/openapi.json`); the read routes (`/today`, `/load`, `/load/weeks`, `/activities`, `/weeks/{week}`, `/season`, `/memory`, `/facts`, `/profile`) and the quick writes (`POST /memory/proposals/{proposal_id}/accept` and `/reject`, `POST /facts/removals`, `POST /efforts`, `POST /weeks/{week}/restore`, `POST /activities/{activity_id}/removal` and `/restore`, in `api.brief_writes` `POST /today/sessions/done` and `/skip`, and in `api.water_polo_writes` `POST /water-polo/sessions`, `/corrections`, `/removals` and `/restores`, none asking for a replanning, and in `api.profile_writes` `PUT /profile/morphology`, `PUT /profile/performance`, `PUT /profile/goals`, `PUT /profile/constraints`, `PUT /profile/sports`, `PUT /profile/health` and `PUT /profile/interaction`, answering the profile read again, the five before the last asking for a replanning of the rest of the week when it has a plan), each calling one application function and safe to send twice; the jobs, `/week-proposals`, `/week-replans`, `/fetches` and `/messages` (`POST` answers 202 with a job, `GET .../{job_id}` polls it, `GET .../latest` finds it again, its failure said as a `Problem`); the one place that answers each error, domain error, invalid request or bug, with an HTTP status and a `Problem` body (`kind`, `detail`), keeping messages that name server files in the log; the documentation page at `/api/v1/docs`, Swagger UI served from a pinned package by the API itself, never from a CDN; the built web app at every path outside `/api`, a read of a path naming no file opening its entry page (never cached without a check), a missing file of the build not found, a write refused, and every request under `/api` routed by the API as without the app; the `mycoach-api` command that serves it with Uvicorn |
| Operations | `application.fetching`, `application.messages`, `application.today`, `application.plans`, `application.replanning`, `application.auto_replan`, `application.replan_on_save`, `application.profile`, `application.profile_writes`, `application.performance_writes`, `application.constraints_writes`, `application.sports_writes`, `application.restore`, `application.activity_removal`, `application.load_history`, `application.season`, `application.brief_actions`, `application.week_inputs`, `application.memory`, `application.facts`, `application.efforts`, `application.water_polo` | One function per operation, typed inputs, typed records returned; the load is `application.training.current_summary` |
| Jobs | `application.jobs` | Runs the slow operations in a worker thread per kind, one at a time and in order, kinds side by side; a week proposal or a replanning asked again while pending returns the pending one, a replanning after a change is queued after the one running or joins the one waiting (ADR 0022), a fetch only when asked for the same days (other days are refused until it ends), messages queue under the identifier the app gives them; records each job when asked for, started and ended; on first use, takes back what a stopped server left: an unprocessed message is queued again in order, any other pending job is failed |
| Wiring | `application.settings`, `application.training`, `application.model` | Paths from the environment, shared inputs, the gateway wired to the provider |
| Activities | `activities`, `quality` | The source-independent activity record; plausibility checks that send impossible payloads to quarantine |
| Understanding | `understanding`, `facts`, `days`, `fact_references` | Model extraction of a message into typed facts, days resolved by code, references to correct facts |
| Load | `load`, `report_matching`, `water_polo_reports`, `run_spikes`, `heart_rate`, `heart_rate_effort`, `effort_estimate`, `performance_references`, `rules`, `load_rules` | Which session each report describes, which water-polo report, removal or undo from the table is new and what it takes, per-session load (sRPE, TRIMP, the effort estimated from heart rate, a ride's power or a flat run's pace when the athlete gave none), mechanical exposure, windows, run spikes; rules read from `knowledge/rules/` |
| Debrief | `debrief` | Recent activities without effort that an answer can reach, and the single question asking their efforts with an example answer the extraction understands, so every client shows the same |
| Planning | `planning`, `planning_context`, `replanning`, `planning_history`, `recorded_runs`, `guardrails`, `running_guardrails`, `axis_guardrails`, `sport_guardrails`, `conservative_mode`, `hardness`, `pain_check_ins`, `guardrail_report`, `week_plan`, `plan_deviations`, `season`, `brief`, `weekly_load`, `planning_rules`, `knowledge`, `races`, `constraints`, `clock` | Context for the model, proposal and repair loop, deterministic checks, the week model, the season's phases around the A races, the athlete's inputs |
| Memory | `memory` | Changes the coach may propose to the constraints, applied and validated by code |
| Profile | `athlete_profile`, `profile_reading`, `profile_performance`, `profile_value`, `training_zones`, `profile_edits`, `goals_edit`, `constraints_edit`, `athlete_sports`, `profile_sports`, `athlete_health`, `profile_health`, `athlete_interaction`, `profile_interaction`, `interaction_instructions`, `private_record` | What the coach reads about the athlete, by section: each value from its one private file, a missing value said with its use, a file that cannot be read named; the training zones computed from the performance references with the zone rules of `knowledge/rules/`, a system without its references naming what it needs; each section's edit, validated and applied to its private file; an optional private file read into its record, a file that cannot be read named (ADR 0027) |
| Model boundary | `language_model`, `model_gateway`, `privacy` | The protocol, the single gateway (identifiers, budget, schema repair), identifier redaction; the gateway has its own contract and is not in the domain contract |
| Adapters | `providers.mistral`, `sources.garmin_personal_api` | Mistral SDK client; Garmin Personal API client and payload parsing |
| Stores | `store`, `journal`, `plan_store`, `memory_store`, `usage_log`, `job_store` | Files under `data/`, and `private/constraints.json` for `memory_store`; see [Data](data.md) for which are rewritten |
| Write lock | `write_lock` | The one lock every store write takes, between processes and threads; the application layer holds it across a read and a write ([Data](data.md#concurrent-writes-built)) |
| Errors | `errors` | One hierarchy, `MyCoachError` and its subclasses |

## Planned

- **Writing and conversation** tasks: their model roles exist in `language_model` (`WRITING`, `CONVERSATION`), no module uses them yet.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
