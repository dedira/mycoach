# 0005: Model provider and harness for the POC

- **Status:** Accepted
- **Date:** 2026-11-23
- **Related:** ADR 0003 (revises D-4), [POC definition](../poc/poc-definition.md), [responsibilities](../architecture/responsibilities.md), NFR-P1, NFR-A1, NFR-C1, H-1, H-3, H-6

> **TL;DR**
> - The POC uses **one provider, Mistral**, through its paid API hosted in the EU, for the four model tasks.
> - Privacy is an eligibility gate, not a score: paid API only, training disabled, short retention, minimised and pseudonymised payloads.
> - Model tier per task: a small model for extraction, briefs and conversation, a large model for the weekly plan. Code decides any escalation.
> - The harness is ours: plain API calls, typed outputs, our own read-only tool loop. No provider agent framework.
> - Another provider is added only when the POC evaluation shows a measured gap.

## Context

ADR 0003 chose a **local model first** (D-4), with a comparison against a hosted model. Since then:

- The athlete wants a hosted model for the POC, paid from a **personal** account, not from an employer account.
- A comparative study was run on 2026-11-23 with three research assistants (Claude, Gemini, ChatGPT), from the same brief. The brief described four model tasks:

| Task | Shape | Volume per month (estimate) |
| --- | --- | --- |
| T1 Extraction | A chat message in French becomes a structured record | ~60 calls |
| T2 Brief and debrief | Short French text from metrics computed by code | ~60 calls |
| T3 Weekly plan | Reasoning over load, availability, goals and knowledge cards, structured output | ~4 to 8 calls |
| T4 Conversation | Multi-turn, with read-only tools | ~10 turns per day |

The three studies agree on the points that matter here:

- **Cost does not decide.** Every reasonable setup costs from a few cents to about 3 USD a month at three times the estimated volume, far below NFR-C1.
- **Only T3 needs strong reasoning.** T1, T2 and T4 are within reach of small and mid-size models, because code supplies the numbers, the schema and the safety rules.
- **Privacy separates the options**: training on inputs, retention, processing location. Free tiers and consumer chat subscriptions are excluded for health data.
- **No fine-tuning now.** Activity records are not labelled coaching examples, and the knowledge belongs in the cards, not in model weights.
- **A local model is a later experiment.** An always-on machine costs more in electricity than the whole API bill, and a phone needs a private network to reach it.
- **No public benchmark measures French endurance coaching.** The POC evaluation decides, not leaderboards.

The study reports are not in the repository. Their facts (prices, retention, regions) must be checked again on the official pages before the first paid call: the studies disagreed on some of them.

## Options considered

1. **Local open-weight model (ADR 0003, D-4).** Pros: data never leaves home, no provider terms. Cons: weak on T3 at consumer sizes, hardware and uptime to manage, a private network for the phone. Kept as a later experiment.
2. **Several providers, one per task.** Pros: the best model for each task. Cons: several accounts, contracts, retention policies and adapters for a cost difference of cents. Premature for a POC.
3. **Anthropic only.** Pros: strong reasoning and tool use. Cons: no first-party EU processing, frontier tiers priced well above what T1, T2 and T4 need.
4. **OpenAI only.** Pros: strong structured outputs, wide price range. Cons: EU processing and zero retention depend on eligibility, US provider.
5. **Google Gemini only.** Pros: low prices. Cons: free tier used to improve products, EU processing only through Vertex AI with extra cloud setup.
6. **Mistral only.** Pros: European provider with EU hosting, training opt-out and zero retention available, native French, small and large tiers with tool calling and structured outputs, low prices. Cons: T3 reasoning quality not yet proven against frontier models.

## Decision

**Option 6: Mistral only for the POC.** It is the one provider every study judged relevant for all four tasks, and it best satisfies the privacy gate. Its unproven point, T3 quality, is exactly what the POC measures.

### Privacy gate

A provider is used with real data only if all of these hold. They apply to any provider added later.

| Requirement | How it is met for Mistral |
| --- | --- |
| Paid API, never a free tier or a consumer chat app | Personal paid account with a monthly spend limit |
| No training on inputs | Training opt-out set explicitly in the admin console, whatever the default |
| Short retention | 30 days for abuse monitoring by default. Zero retention requested |
| EU processing | EU hosting, endpoint to confirm on the official documentation |
| Data minimisation | Payloads carry metrics, dates and injury labels only: no name, birth date, GPS trace or free-text medical document. Checked by a test |

### Model per task

Each task calls a **logical model name**. Configuration maps it to a pinned provider model version, so a model change is a configuration change gated by the evaluation.

| Task | Logical name | Starting model | Notes |
| --- | --- | --- | --- |
| T1 Extraction | `extraction` | Mistral Small 4 | Structured output |
| T2 Brief and debrief | `writing` | Mistral Small 4 | Mistral Large 4 if the French quality score falls short |
| T3 Weekly plan | `reasoning` | Mistral Large 4 | Structured output, validated by the guardrails |
| T4 Conversation | `conversation` | Mistral Small 4 | Escalates to `reasoning` on rules decided by code |

T4 escalation is triggered by code, never by the model: conflicting constraints, repeated validation failures, a request that changes the plan. A pain or red-flag report triggers the safety response first, not a stronger model.

List prices reported by the studies on 2026-11-23: Mistral Small 4 at 0.15 USD input and 0.60 USD output per million tokens, Mistral Large 4 at 0.70 USD and 2.10 USD. To confirm on the official pricing page.

### Harness

- **Plain API calls** through the official Mistral Python SDK, behind the model-provider boundary (NFR-A1). Its Python 3.14 support is checked when it is added (ADR 0004).
- **Every output is validated** into a typed model. One repair attempt with the validation error, then the call fails with a domain error.
- **The tool loop is ours.** Read-only tools only (read the plan, read the metrics, read a knowledge card). The model never writes: every change goes through the code core and its guardrails.
- **Conversation state stays in the application**, summarised by code beyond a few turns.
- **Tokens and cost are logged per task** (NFR-C2, H-6).
- **Rejected:** provider agent frameworks and hosted agent sessions. They move state and orchestration to the provider, which conflicts with the responsibility split and makes the provider harder to replace.
- **Skills:** none at runtime. The knowledge cards are loaded on demand through the read tool. Development skills, for example to write a knowledge card, may point to procedures in `docs/practices/`.

### When to add or switch provider

A second provider is considered only on evidence from the POC evaluation:

1. a task fails its evaluation thresholds with both Mistral tiers, or
2. the privacy gate stops being met.

Candidates are then compared on the same scenario set, blind. They are eliminated first on safety, schema, tool use and the privacy gate, then ranked on quality (40 %), reliability (25 %), privacy (20 %), latency and simplicity (10 %) and cost (5 %).

## Consequences

- ADR 0003 D-4 is revised: a hosted EU model replaces the local model first. D-5 is unchanged: the code runs on the athlete's computer.
- New requirement NFR-P5: data sent to an external service is minimised, and never sent to a service that may train on it.
- The POC evaluation needs a scenario set per task, with deterministic checks (schema, number fidelity, tool choice, no identifier in payloads) and blind human ratings of French and plan quality.
- Accepted model outputs are kept locally from the start, so a fine-tuning or local model experiment can be evaluated later.
- The athlete creates a personal Mistral account with a spend limit, training disabled and zero retention requested, before the first call with real data.
- Revisit after the POC evaluation, or if Mistral pricing, terms or model availability change.
