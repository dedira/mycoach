# POC definition

- **Status:** Draft
- **Date:** 2026-11-20
- **Goal:** validate the **concept and value** of an AI coach before investing in
  integrations, proactive delivery and infrastructure.

## Why a POC now

The first race is in early April 2027, about 19 weeks away. A POC usable within **2-3 weeks** can coach the real build for it, so the athlete validates the value on real training instead of fake scenarios.

## Hypotheses to validate

| ID | Hypothesis | Validated if… | Related needs |
| --- | --- | --- | --- |
| H-1 | Given my profile, goals and history, the coach produces a season plan and weekly plans I find **credible and expert** | I would follow ≥ 80 % of the proposed key sessions without rewriting them | N-01, N-12, N-19 |
| H-2 | The coach **replans** a week coherently from a natural-language message | Journeys J-02, J-03 and J-10 pass on real situations | N-03, N-04, N-18 |
| H-3 | The coach reasons about **load across all sports**, including water-polo and group rides, and about my risk areas | Its adaptations match what I would decide myself, or better | N-02, N-11, N-21 |
| H-4 | **Memory** makes the coach feel continuous | I never have to repeat a fact I already gave | N-08 |
| H-5 | Daily interaction is **low friction** | < 1 min/day on average | N-07, NFR-U1 |
| H-6 | The **running cost** fits the budget | Measured AI cost at real usage, projected to < 10 €/month | N-13, NFR-C1 |

## POC scope

### In
- **A web app**, responsive, single user, used in the browser of the athlete's computer during the POC. Using it from the phone is out of the POC ([ADR 0009](../decisions/0009-phone-access.md), deferred on 2026-11-26), and decided for the MVP ([ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md)).
- **Chat** in text. Voice will use the phone keyboard's dictation once the app runs on the phone, so no voice feature needs building.
- **Onboarding** (J-01): athlete profile, goals, constraints and health notes, confirmed by the athlete.
- **Season outline plus the current week**, displayed in the chat and in a minimal week view.
- **Activity input:** import of recent and new activities (mechanism: see decision D-2), with manual description in natural language as a fallback (J-09). Water-polo sessions, played without a watch, are also added from a form in the activities table ([ADR 0026](../decisions/0026-water-polo-sessions-in-the-activities-table.md)).
- **Subjective check-ins** in free text.
- **Replanning** from messages, with rationale.
- **Editable memory:** the athlete can see and correct what the coach knows.
- **Profile page:** what the coach reads about the athlete, by section, on a page of its own, read-only first, each section then editable ([ADR 0027](../decisions/0027-the-athletes-profile-page.md)).
- **Pull-based check-ins:** when the app is opened, the coach shows the brief, the pending debrief or the weekly review that is due. This tests the *content* of proactive coaching without building notification delivery.
- **Safety rules** (N-11, NFR-S1-S4) written as explicit, versioned coaching guidelines.
- **Cost tracking** of AI usage.

### Out (deferred after the POC)
- Push notifications and real proactive delivery (N-09 delivery part).
- Structured workouts pushed to the watch (N-15). The POC gives workouts as text.
- Native mobile app, multi-user, sharing.
- Production hosting, remote access and final storage location, decided for the MVP in [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md).
- Race-week module (N-16) and learning reviews (N-17).

## Success criteria and timebox

- **Build:** 2-3 weeks.
- **Use:** at least 3 weeks of real training.
- **Go** to the next phase if H-1, H-2 and H-3 are validated and H-6 is not clearly broken.
- **Pivot or stop** if the plans are not trustworthy (H-1) or the replanning is incoherent (H-2).

## Evaluation

- A short **daily log** by the athlete: usefulness from 1 to 5, accepted or overridden, time spent.
- A **scenario set** derived from the user journeys, replayed on each significant change. These are coaching regression tests (NFR-Q2).

## Decisions needed before building

Status and choices are tracked in [ADR 0003](../decisions/0003-poc-technical-choices.md).

| ID | Decision | Notes |
| --- | --- | --- |
| D-1 | Open the build phase for the POC | Required by AGENTS.md (decision record) |
| D-2 | How activities get in: file export import, platform API, or manual only | Feasibility and terms to check for the API path |
| D-3 | Tech stack (language, web framework) | Developer preference and simplicity |
| D-4 | AI model provider and access mode | Behind a replaceable boundary (NFR-A1). Cost drives H-6. Decided in [ADR 0005](../decisions/0005-model-provider-and-client.md) |
| D-5 | Where the POC runs | Local machine, used from its own browser during the POC; reaching it from the phone is deferred after the POC ([ADR 0009](../decisions/0009-phone-access.md)) |
| D-6 | POC data storage | Local files or embedded database in open formats, outside the repository |
