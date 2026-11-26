# Back-end modules

How the Python package `mycoach` is split, and the rules on what may import what. Module level only; the docstrings carry the details.

> **TL;DR**
> - Four layers: entry points (`mycoach.cli`), a domain that imports no store, adapter or network client (it may read the athlete's private files and `knowledge/`), adapters to external services, and stores for the files under `data/`.
> - The rules are checked by import-linter on commits that change Python code and in CI (`pyproject.toml`): a violation means the code is in the wrong place.
> - Every model call goes through one gateway; only the entry points may reach a provider.

## Layers (Built)

```mermaid
flowchart TB
    cli["Entry points<br/>mycoach.cli"]
    subgraph domain["Domain: no store, adapter or network client"]
        understanding["understanding"]
        planning["planning, planning_history,<br/>guardrails, week_plan"]
        load["load, run_spikes,<br/>debrief, heart_rate"]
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
    end

    cli --> domain
    cli --> adapters
    cli --> stores
    understanding --> gateway
    planning --> gateway
    gateway -. "LanguageModel protocol" .-> mistral
    gateway -. "UsageLog protocol" .-> usage
```

## Rules checked on commit and in CI (Built)

| Contract | What it means |
| --- | --- |
| Only the entry point wires the application | Nothing imports `mycoach.cli`; the commands assemble the rest |
| The domain does not depend on input or output | Domain modules import no store, adapter, `httpx` or `mistralai`; some read files themselves (`constraints`, `races`, `heart_rate`, `rules`, `knowledge`, `privacy`) |
| The gateway depends on the model boundary, never on a provider | `model_gateway` knows the `LanguageModel` protocol, not Mistral |
| Only the entry point reaches a model provider | `providers` is imported by `mycoach.cli` only, so every call goes through the gateway |
| Adapters and stores are independent | None of them imports another |

## Modules (Built)

| Group | Modules | Role |
| --- | --- | --- |
| Entry points | `cli.fetch`, `cli.say`, `cli.load`, `cli.open`, `cli.plan`, `cli.memory`, `cli.facts` | One command each; parse arguments, wire the parts, print |
| Entry point helpers | `cli.settings`, `cli.training`, `cli.model`, `cli.describe` | Paths from the environment, shared inputs, the gateway wiring, fact descriptions |
| Activities | `activities`, `quality` | The source-independent activity record; plausibility checks that send impossible payloads to quarantine |
| Understanding | `understanding`, `facts`, `days`, `fact_references` | Model extraction of a message into typed facts, days resolved by code, references to correct facts |
| Load | `load`, `run_spikes`, `heart_rate`, `rules` | Per-session load (sRPE, TRIMP), mechanical exposure, windows, run spikes; rules read from `knowledge/rules/` |
| Debrief | `debrief` | Recent activities without effort that an answer can reach |
| Planning | `planning`, `planning_history`, `guardrails`, `week_plan`, `planning_rules`, `knowledge`, `races`, `constraints`, `clock` | Context for the model, proposal and repair loop, deterministic checks, the week model, the athlete's inputs |
| Memory | `memory` | Changes the coach may propose to the constraints, applied and validated by code |
| Model boundary | `language_model`, `model_gateway`, `privacy` | The protocol, the single gateway (identifiers, budget, schema repair), identifier redaction; the gateway has its own contract and is not in the domain contract |
| Adapters | `providers.mistral`, `sources.garmin_personal_api` | Mistral SDK client; Garmin Personal API client and payload parsing |
| Stores | `store`, `journal`, `plan_store`, `memory_store`, `usage_log` | Files under `data/`, and `private/constraints.json` for `memory_store`; see [Data](data.md) for which are rewritten |
| Errors | `errors` | One hierarchy, `MyCoachError` and its subclasses |

## Planned

- **An application layer** holding the wiring (today's entry point helpers: settings, stores, model provider) and one function per operation, called by the commands and by an API entry point beside `mycoach.cli` ([ADR 0007](../decisions/0007-back-end-api.md), accepted, not built). The contracts "Only the entry point wires the application" and "Only the entry point reaches a model provider" change as that record lists, in the change that builds the layer.
- **Writing and conversation** tasks: their model roles exist in `language_model` (`WRITING`, `CONVERSATION`), no module uses them yet.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
