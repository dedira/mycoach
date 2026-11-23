# Responsibilities and separation of concerns

- **Status:** Draft
- **Date:** 2026-11-20
- **Scope:** POC and beyond. Components are logical. Their technology is decided in decision records.

## Core principle

> **Use a language model only where language or judgment is needed. Everything that
> can be computed, validated or scheduled deterministically is done by code, with
> established methods and libraries. The models never reinvent the wheel.**

Consequences:
1. **No number comes from a model.** Load, zones, paces, dates and durations are computed by code. The model reads them through tools and explains them.
2. **No model decision is applied unchecked.** Every plan change proposed by a model is validated by deterministic rules (safety, constraints) before it is shown.
3. **Knowledge is curated, not improvised.** Coaching knowledge lives in a reviewed, sourced knowledge base. The model reasons *from it* instead of its own recollection.
4. **Use proven tools.** File parsing, physiology formulas and training-load models use existing, recognised methods and libraries.
5. **Right-sized models.** Each model task has an explicit purpose, so simple tasks can use a small model (local or hosted, see ADR 0005) and only demanding ones need the best available.

## Component map

```mermaid
flowchart TB
    subgraph Sources["Activity sources (adapters)"]
        GC[Garmin Connect Personal API]
        FI[FIT / GPX file import]
    end

    subgraph Core["Deterministic core (code)"]
        NORM[Normalisation]
        STORE[(Athlete data store)]
        METRICS[Training metrics engine]
        RULES[Rules & safety guardrails]
        SCHED[Scheduler & check-in trigger]
    end

    subgraph Knowledge["Coaching knowledge base (curated docs)"]
        KB[(Knowledge cards)]
    end

    subgraph AI["Model-powered capabilities (purpose-bound)"]
        EXTRACT[Understanding & extraction]
        COACH[Coaching reasoning]
        EXPLAIN[Explanation & dialogue]
    end

    UI[Web app: chat + week view]

    GC --> NORM
    FI --> NORM
    NORM --> STORE
    STORE --> METRICS
    UI <--> EXPLAIN
    EXPLAIN --> EXTRACT
    EXTRACT -->|structured facts| STORE
    COACH -->|reads via tools| METRICS
    COACH -->|reads via tools| STORE
    COACH -->|retrieves| KB
    COACH -->|proposal| RULES
    RULES -->|validated or rejected + reasons| COACH
    RULES -->|accepted plan| STORE
    SCHED -->|due brief / debrief / review| EXPLAIN
    STORE --> SCHED
```

## Responsibilities

| # | Component | Responsibility | Implemented by | Must not |
| --- | --- | --- | --- | --- |
| 1 | **Activity sources** | Fetch activities and health data from a source. Each source is a replaceable adapter | Code: Garmin Connect Personal API (POC), FIT/GPX parsers | Leak source-specific formats beyond the adapter |
| 2 | **Normalisation** | Convert to one internal activity model: sport, time series, HR, pace, power, elevation | Code | Guess missing values |
| 3 | **Athlete data store** | Profile, health notes, constraints, plans (versioned), activities, check-ins, memory, conversations | Code, behind a storage boundary (ADR 0002) | Live in the repository |
| 4 | **Training metrics engine** | Zones, per-session load (systemic and mechanical/impact), elevation-adjusted effort, fitness/fatigue trends, acute/chronic ratio, monotony, intensity distribution, adherence | Code, using **established, documented formulas**, unit-tested | Use a model for any computation |
| 5 | **Rules & safety guardrails** | Hard rules: load-increase limits, pain protocol, red-flag escalation, protected key sessions, fixed commitments, minimum recovery. Validate every plan proposal and return reasons | Code, with rules declared as data and versioned | Be bypassable by conversation |
| 6 | **Scheduler & check-in trigger** | Decide when a brief, debrief or weekly review is due, detect new activities and missing data | Code | Use a model to decide timing |
| 7 | **Coaching knowledge base** | Sourced coaching knowledge: principles, physiology, disciplines, injury prevention, race preparation | Curated documents in the repository (`knowledge/`), reviewed by a human | Contain unsourced or unreviewed claims |
| 8 | **Understanding & extraction** *(model)* | Turn free text or voice into structured data: RPE, pain, availability, announced group rides, preferences | Small model, with an output schema enforced by code | Change the plan or give advice |
| 9 | **Coaching reasoning** *(model)* | From metrics, the athlete's state and retrieved knowledge, decide **what** to train and **why**: weekly intent, session choices, adaptations | Most capable model available. Output is a structured proposal | Compute numbers, skip validation, or rely on knowledge outside the knowledge base for safety matters |
| 10 | **Explanation & dialogue** *(model)* | Talk to the athlete: briefs, debriefs, answers, rationale, follow-up questions | A model whose tone and conciseness are guided by a style guide | Invent facts or figures not provided by tools |
| 11 | **Memory management** | Propose memory updates from conversations. The athlete can view and edit them | Model proposes, code stores with provenance | Store anything silently |
| 12 | **Evaluation harness** | Replay journey scenarios against the system and score outputs, also used to compare models | Code + scenario files; a model may act as a secondary judge, never the only one | Ship without scenarios passing |

## Model usage policy

| Purpose | Needed capability | Candidate size | Frequency |
| --- | --- | --- | --- |
| Extraction (8) | Reliable structured output | Small | Every message |
| Coaching reasoning (9) | Multi-step reasoning, knowledge grounding | Best available | Weekly plan + adaptations (a few per week) |
| Dialogue (10) | Fluent, concise writing | Small to medium | Every message |
| Knowledge authoring (offline) | Research, synthesis, citing sources | Best available, human-reviewed | When building the knowledge base, never at runtime |

This split is also what keeps the running cost under 10 €/month (NFR-C1): expensive reasoning happens rarely, and everything frequent is cheap or deterministic.

## Typical flow: "Group ride tomorrow, it'll be hard" (J-10)

1. **Extraction** -> `{type: announced_session, sport: mtb, date: D+1, expected_intensity: high, social: true}`
2. **Store** saves it. **Metrics** projects the load for the next days.
3. **Coaching reasoning** retrieves the knowledge cards on *intensity distribution*,
   *cross-training transfer* and *recovery between hard sessions*. It then proposes:
   count the ride as the weekly intensity session and turn Sunday's tempo run into an easy run.
4. **Rules** validate: no load-increase limit is breached, the long run is kept, no fixed commitment is touched.
5. **Dialogue** replies in two lines, with the rationale.
