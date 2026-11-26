# Flows

The main uses of MyCoach, end to end, as they run today with the commands. Each step runs in the application layer (`mycoach.application`), which the commands call today and the API will call too ([ADR 0007](../decisions/0007-back-end-api.md)); each flow keeps its shape in the web app.

> **TL;DR**
> - Fetch activities, talk to the coach, open the coach for the debrief, check the load.
> - Correct what the coach recorded, and accept or reject what it proposes to remember.
> - Ask for next week's plan, checked by the guardrails, then show it.

## Talk to the coach and rate a session (Built)

```mermaid
sequenceDiagram
    actor Athlete
    participant Open as mycoach-open
    participant Say as mycoach-say
    participant Load as mycoach-load
    participant Model as Mistral Small
    participant Files as data/

    Athlete->>Open: mise run coach
    Open->>Files: activities and facts
    Open-->>Athlete: activities of the last 7 days without effort, one question, an example answer
    Athlete->>Say: "RPE 5 pour le vélo d'hier"
    Say->>Files: save the message first
    Say->>Model: extraction, through the gateway
    Model-->>Say: typed facts
    Say->>Files: facts and outcome
    Say-->>Athlete: what was recorded
    Athlete->>Load: mise run load
    Load->>Files: activities and facts, matched by day and sport family
    Load-->>Athlete: load of 7 and 28 days, spikes, gaps
```

A message is saved before the model is called, so a failure never loses it; the athlete is told to send it again later or to rephrase.

## Correct a recorded fact (Built)

`mise run facts -- list` shows every fact under its message with a reference; `mise run facts -- remove REF` moves it to `removed_facts.jsonl`, all or none, and the athlete sends the right message again.

## Remember a change of routine (Built)

```mermaid
sequenceDiagram
    actor Athlete
    participant Say as mycoach-say
    participant Memory as mycoach-memory
    participant Model as Mistral Small
    participant Domain as memory
    participant Files as private/ and data/

    Athlete->>Say: "Le water-polo passe au mardi et jeudi"
    Say->>Model: extraction, through the gateway
    Model-->>Say: memory changes
    Say->>Domain: apply the change to a copy of the constraints
    Domain-->>Say: valid, or the contradiction
    Say->>Files: proposal, constraints untouched
    Say-->>Athlete: what would be remembered, with a reference
    Athlete->>Memory: mise run memory -- accept REF
    Memory->>Domain: apply to the current constraints again
    Memory->>Files: rewrite constraints, log before and after, record the decision
    Memory-->>Athlete: remembered
```

A change for one week only stays an unavailable day; it never touches the memory.

## Plan next week (Built)

```mermaid
flowchart LR
    ask["mise run plan:propose<br/>-- --week next"] --> inputs["Inputs by code:<br/>constraints, races, references,<br/>load, history, unavailable days,<br/>rules, knowledge"]
    inputs --> model["Mistral Large<br/>proposes sessions"]
    model --> guard{"Guardrails"}
    guard -- "violations, at most 3 proposals" --> model
    guard -- "passes" --> again{"Inputs changed<br/>meanwhile?"}
    again -- "no" --> store[("data/plans/")]
    again -- "yes: check again<br/>against them" --> recheck{"Guardrails"}
    recheck -- "passes" --> store
    recheck -- "breaks a rule" --> stale["Rule and changed inputs shown,<br/>nothing stored, ask again"]
    store --> show["mise run plan<br/>-- --week next"]
    guard -- "never passes" --> refuse["Rules broken shown,<br/>nothing stored"]
```

The model works for minutes on the inputs read when it starts. When it ends, the memory, the recorded facts and the activities are read again under the write lock: if the athlete changed one meanwhile, the week is checked again against them and stored only if it still passes, and the athlete is told which inputs changed; the model is not asked again (AC-1001, AC-1002). Races, training references and the heart rate profile are not compared: no guardrail reads them. A proposal that ends after the week it proposes has started is not stored (AC-1003).

The guardrails are listed in the README section "Planned week" with their rule files; `mycoach-plan show` checks the stored week again against today's data.

## Planned

- **Brief of the day** (AC-300), shown when the coach is opened on a training day.
- **Weekly review** on Sunday evening (AC-600).
- **Replanning from a message** (AC-100 to AC-104), and during the week (AC-111, AC-112, AC-115 to AC-118). A new version of a week that already has a plan is a proposal the athlete accepts or declines (AC-113, AC-114), except safety reductions.
- **Evenings out** (AC-105 to AC-110, AC-119, AC-120): recorded as facts, they may lighten the day after.
- **Answers written by the coach**, beyond recording facts.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
