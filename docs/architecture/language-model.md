# Language model

How MyCoach calls Mistral: which tasks, through which gateway, with which safeguards, and how tests replay real answers without calling it.

> **TL;DR**
> - Two tasks are built: extracting facts from a message (Mistral Small) and proposing a training week (Mistral Large). Both return typed JSON that code validates.
> - Every call goes through one gateway: identifiers removed, monthly token budget, one repair when the answer does not match, tokens logged.
> - A proposed week is checked by deterministic guardrails; a rejected one goes back to the model with the rules it breaks and is never shown.

## Tasks

| Task | Model role | Model | Settings | Status |
| --- | --- | --- | --- | --- |
| Extract facts and memory changes from a message | `EXTRACTION` | Mistral Small 4 | Temperature 0, 1,000 output tokens, 60 s | **Built**, `understanding` |
| Propose the coached sessions of a week | `REASONING` | Mistral Large 4 | Reasoning effort medium, 32,000 output tokens (thinking included), 300 s | **Built**, `planning` |
| Write briefs, debriefs and answers | `WRITING`, `CONVERSATION` | Mistral Small 4 | Pinned, unused | **Planned** |

Models are pinned in `providers.mistral` and chosen in [ADR 0005](../decisions/0005-model-provider-and-client.md). The EU endpoint is used, with training on API data disabled and zero data retention granted.

## The gateway (Built)

```mermaid
sequenceDiagram
    participant Task as understanding or planning
    participant Gateway as model_gateway
    participant Privacy as privacy
    participant Log as usage_log
    participant Model as providers.mistral
    participant Mistral as Mistral EU

    Task->>Gateway: complete_structured(role, messages, output type)
    Gateway->>Privacy: remove identifiers from user and assistant turns, check every message
    Privacy-->>Gateway: protected messages, or refusal
    Gateway->>Log: tokens of this month
    Log-->>Gateway: under budget, or refusal
    Gateway->>Model: complete_json(role, messages, output type)
    Model->>Mistral: chat completion, JSON schema response format
    Mistral-->>Model: answer, token usage
    Model-->>Gateway: text (thinking left out), usage
    Gateway->>Log: record the tokens
    alt the answer matches the type
        Gateway-->>Task: typed value and usage
    else cut at the output cap
        Gateway-->>Task: error, no repair
    else no text
        Gateway->>Model: the same request, once
    else it does not match
        Gateway->>Model: answer plus the fields and rules broken, once
        Model-->>Gateway: second answer
        Gateway-->>Task: typed value, or an error naming no content
    end
    Note over Gateway,Log: the budget check and the token log apply to each attempt
```

- **Identifiers:** the athlete's identifiers (`private/identifiers.json`) are removed from the messages; any message still carrying one is refused, so code that would leak one fails instead.
- **Budget:** 3,000,000 tokens per calendar month, input and output together, checked before each call (`MONTHLY_TOKEN_BUDGET`).
- **Repair:** one repair turn names the failing fields and rule messages, never the athlete's text.
- **Usage:** every call is logged in `data/usage/model_usage.jsonl` with role, model, tokens and time.

## Extraction (Built)

The model says what a message states, in a fixed schema: sessions, check-in, unavailable days, and memory changes. It never computes a date: it says "yesterday", "Saturday, past" or "the 19th, past", and code resolves the date. Code also decides what it can: a session dated before today is done; an effort on a session not done is sent back for repair; the kind of a weekly commitment is left to code. For a water-polo session it also says practice or match, only when the athlete says which; a practice or match on another sport is sent back for repair (ADR 0026). See [Flows](flows.md) for what happens next.

## Planning (Built)

```mermaid
sequenceDiagram
    participant Plan as application.plans propose_next_week
    participant Planning as planning
    participant Gateway as model_gateway
    participant Guard as guardrails
    participant Store as plan_store

    Plan->>Planning: context built by code
    Note over Planning: days, slots, minutes, commitments placed,<br/>unavailable days, recent sessions with where each effort<br/>comes from, races without names,<br/>training references, heart rate from its own file,<br/>rules with numbers, card decision rules
    loop at most 3 proposals
        Planning->>Gateway: REASONING, ProposedWeek
        Gateway-->>Planning: sessions by weekday, rationale
        Planning->>Guard: the week, dates and commitments added by code
        Guard-->>Planning: violations and notices
        alt no violation
            Planning-->>Plan: accepted week
        else violations
            Planning->>Planning: add the rules broken to the conversation
        end
    end
    Plan->>Store: store the accepted week only
```

The model never sees commitment names, activity identifiers or race names, and never places a fixed commitment: code does. A week that never passes is not stored, and the athlete only sees which rules it broke.

## Tests never call Mistral

- Recording scripts (`scripts/record_extraction_responses.py`, `scripts/record_planning_responses.py`) send invented messages, or an invented athlete with anonymised activities, to the real models, and store each exact request with its response; the planning script replaces the model's thinking by a placeholder. `scripts/record_mistral_response.py` records the adapter's unit test answers, and `scripts/anonymise_garmin_payload.py` turns a real activity into a test fixture.
- The functional tests replace the HTTP transport and answer only a request identical to a recorded one, so a change of prompt, schema, rule or frozen knowledge card fails until it is recorded again.
- Unit tests use scripted models.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
