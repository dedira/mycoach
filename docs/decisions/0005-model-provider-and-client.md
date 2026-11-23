# 0005: Model provider and model client for the POC

- **Status:** Accepted
- **Date:** 2026-11-23
- **Related needs:** N-08, N-12, N-13, N-14
- **Related:** ADR 0003 (revises D-4), ADR 0002, Q-07, [POC definition](../poc/poc-definition.md), [responsibilities](../architecture/responsibilities.md), NFR-P1, NFR-P2, NFR-P5, NFR-A1, NFR-C1, H-1, H-3, H-6

> **TL;DR**
> - The POC uses **one provider, Mistral**, through its paid API hosted in the EU, with a small model for frequent tasks and a large model for the weekly plan.
> - Privacy is an eligibility gate, checked before any real data is sent: paid API, training off, zero retention, EU processing, minimised payloads.
> - The model client is ours (plain calls, typed outputs, read-only tools). Another provider is added only when the POC evaluation shows a measured gap.

## Context

ADR 0003 chose a **local model first** (D-4), with a comparison against a hosted model. Since then:

- The athlete wants a hosted model for the POC, paid from a personal account.
- A comparative study was run on 2026-11-23 with three research assistants (Claude, Gemini, ChatGPT), from the same brief. The brief described four model tasks:

| Task | Shape | Volume per month (estimate) |
| --- | --- | --- |
| T1 Extraction | A chat message in French becomes a structured record | ~60 calls |
| T2 Brief and debrief | Short French text from metrics computed by code | ~60 calls |
| T3 Weekly plan | Reasoning over load, availability, goals and knowledge cards, structured output | ~4 to 8 calls |
| T4 Conversation | Multi-turn, with read-only tools | ~10 turns per day |

The three studies agree on the points that matter here:

- **Cost does not decide.** Every reasonable setup costs from a few cents to about 3 USD (under 3 EUR) a month at three times the estimated volume, far below NFR-C1.
- **Only T3 needs strong reasoning.** T1, T2 and T4 are within reach of small and mid-size models, because code supplies the numbers, the schema and the safety rules.
- **Privacy separates the options**: training on inputs, retention, processing location. Free tiers and consumer chat subscriptions are excluded for health data.
- **No fine-tuning now.** Activity records are not labelled coaching examples, and the knowledge belongs in the cards, not in model weights.
- **A local model is a later experiment.** A model good enough for T3 needs a GPU or unified memory well beyond an ordinary computer, and running that load likely costs more in electricity than the whole API bill.
- **No public benchmark measures French endurance coaching.** The POC evaluation decides, not leaderboards.

The study reports are not in the repository, and they disagreed on some facts. The provider facts below are as reported by the studies on 2026-11-23, unless they cite an official page checked that day.

## Options considered

1. **Local open-weight model (ADR 0003, D-4).** Pros: data never leaves home, no provider terms. Cons: weak on T3 at consumer sizes, and a T3-capable model needs hardware the athlete's computer (D-5) may not have. Kept as a later experiment.
2. **Several providers, one per task.** Pros: the best model for each task. Cons: several accounts, contracts, retention policies and adapters for a cost difference of cents. Premature for a POC.
3. **Anthropic only.** Pros: strong reasoning and tool use. Cons: reported without first-party EU processing, frontier tiers priced well above what T1, T2 and T4 need.
4. **OpenAI only.** Pros: strong structured outputs, wide price range. Cons: reported EU processing and zero retention subject to eligibility, US provider.
5. **Google Gemini only.** Pros: low prices. Cons: free tier used to improve products, EU processing reported only through Vertex AI with extra cloud setup.
6. **Mistral only.** Pros: European provider with EU hosting by default, training opt-out and zero retention offered on pay-as-you-go, native French, small and large tiers with tool calling and structured outputs, low prices. Cons: T3 reasoning quality not yet proven against frontier models.

## Decision

**Option 6: Mistral only for the POC.** It is the one provider every study judged relevant for all four tasks, and it best satisfies the privacy gate. Its unproven point, T3 quality, is exactly what the POC measures.

### Privacy gate

A provider receives real athlete data only if every requirement below holds. Until then, the POC runs on synthetic or anonymised data. The gate applies to any provider added later.

| Requirement | Mistral, from its help centre and terms (checked 2026-11-23) |
| --- | --- |
| Paid API, never a free mode or a consumer chat app | Pay-as-you-go mode in the console, with an API key created there. Free mode may use inputs and outputs for training ([training](https://help.mistral.ai/en/articles/347617)) |
| No training on inputs | API training toggle disabled in the admin console (Privacy), separate from other products' toggles. Labs and preview models are excluded from the opt-out, so they are not used ([opt-out](https://help.mistral.ai/en/articles/455207), [terms](https://legal.mistral.ai/terms/commercial-terms-of-service) section 4.2) |
| Zero retention | Zero data retention requested and granted. It is available on pay-as-you-go for stateless endpoints such as chat completions, granted at Mistral's discretion. Without it, the API retention period is not documented, so the gate is not met ([zero retention](https://help.mistral.ai/en/articles/347612)) |
| EU processing | EU hosting by default. The US endpoint is never used. Temporary transfers to listed subprocessors remain possible ([data location](https://help.mistral.ai/en/articles/347629)) |
| Data minimisation (NFR-P5) | Context built by code carries metrics, dates and injury labels only, never a location trace or a medical document. T1 and T4 also send the athlete's own message text: before sending, code removes the identifiers known from the profile (name, birth date, home location). A test asserts that no stored identifier appears in any payload |

Copies processed by the provider are part of the data location question (NFR-P2, Q-07, ADR 0002): with zero retention, none is kept after the response.

### Model per task

Each task calls a **logical model name**. Configuration maps it to a pinned provider model version, so a model change is a configuration change gated by the evaluation.

| Task | Logical name | Starting model | Notes |
| --- | --- | --- | --- |
| T1 Extraction | `extraction` | Mistral Small 4 | Structured output |
| T2 Brief and debrief | `writing` | Mistral Small 4 | Mistral Large 4 if the French quality score falls short |
| T3 Weekly plan | `reasoning` | Mistral Large 4 | Structured output, validated by the guardrails. On 2026-11-23 the project's key did not list it, while the account was not yet on pay-as-you-go: to confirm before T3 is built |
| T4 Conversation | `conversation` | Mistral Small 4 | Escalates to `reasoning` on rules decided by code |

T4 escalation is triggered by code, never by the model: conflicting constraints, repeated validation failures, a request that changes the plan. A pain or red-flag report triggers the safety response first, not a stronger model.

Prices on the [official pricing page](https://docs.mistral.ai/inference/pricing) on 2026-11-23, per million tokens: Mistral Small 4 at 0.15 USD input and 0.60 USD output, Mistral Large 4 at 0.70 USD and 2.10 USD, cached input at a tenth of the input price.

### Model client

- **Plain API calls** to the stateless chat completions endpoint, through the official Mistral Python SDK, behind the model-provider boundary (NFR-A1). Its Python 3.14 support is checked when it is added (ADR 0004).
- **Every output is validated** into a typed model. One repair attempt with the validation error, then the call fails with a domain error.
- **The tool loop is ours.** Read-only tools only (read the plan, read the metrics, read a knowledge card). The model never writes: every change goes through the code core and its guardrails.
- **Conversation state stays in the application**, summarised by code beyond a few turns.
- **Tokens and cost are logged per task** (NFR-C2, H-6). No documented spend cap was found, so code also enforces a monthly token budget.
- **Rejected:** provider agent frameworks and hosted conversation or agent sessions. They move state and orchestration to the provider, are outside zero retention, and make the provider harder to replace.
- **Skills:** none at runtime. The knowledge cards are loaded on demand through the read tool. Development skills, for example to write a knowledge card, may point to procedures in `docs/practices/`.

### When to add or switch provider

A second provider is considered only on evidence:

1. a task fails its evaluation thresholds with both Mistral tiers, or
2. the privacy gate stops being met.

Candidates must first pass the privacy gate, then are compared blind on the same scenario set. Any candidate failing safety, schema or tool use is eliminated. The rest are ranked on quality (50 %), reliability (30 %), latency and simplicity (15 %) and cost (5 %).

## Consequences

- ADR 0003 D-4 is revised: a hosted EU model replaces the local model first. D-5 is unchanged: the code runs on the athlete's computer.
- New requirement NFR-P5: data sent to an external service is minimised, and never sent to a service that may train on it.
- The POC evaluation needs a scenario set per task, with deterministic checks (schema, number fidelity, tool choice, no identifier in payloads) and blind human ratings of French and plan quality.
- Accepted model outputs are kept locally from the start, so a fine-tuning or local model experiment can be evaluated later.
- Before the first call with real data, the athlete enables pay-as-you-go, disables API training, and obtains zero retention. Mistral's data processing addendum is read at the same time.
- Revisit after the POC evaluation, or if Mistral pricing, terms or model availability change.
