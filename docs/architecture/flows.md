# Flows

The main uses of MyCoach, end to end, as they run today from the daily view. The view calls the API, and each step runs in the application layer (`mycoach.application`) the API calls ([ADR 0007](../decisions/0007-back-end-api.md), [ADR 0014](../decisions/0014-api-only-entry-point.md)).

> **TL;DR**
> - Fetch activities, talk to the coach, read the debrief, check the load.
> - Correct what the coach recorded, and accept or reject what it proposes to remember.
> - Ask for next week's plan, or for the rest of this week again, checked by the guardrails, then read it.

## Talk to the coach and rate a session (Built)

```mermaid
sequenceDiagram
    actor Athlete
    participant View as Daily view
    participant API as API
    participant Model as Mistral Small
    participant Files as data/

    Athlete->>View: open it
    View->>API: GET /today
    API->>Files: activities and facts
    API-->>View: activities of the last 7 days without effort, one question, an example answer
    Athlete->>View: "RPE 5 pour le vélo d'hier", in the chat
    View->>API: POST /messages, then poll its job
    API->>Files: save the message first
    API->>Model: extraction, through the gateway
    Model-->>API: typed facts
    API->>Files: facts and outcome
    API-->>View: what was recorded
    View->>API: GET /today and GET /load again
    API->>Files: activities and facts, matched by day and sport family
    API-->>View: nothing left to debrief; load of 7 and 28 days, spikes, gaps
```

A message is saved before the model is called, so a failure never loses it; the athlete is told to send it again later or to rephrase.

## Correct a recorded fact (Built)

The daily view lists the recent facts (`GET /facts`); removing one (`POST /facts/removals`, the facts sent back as listed) moves it to `removed_facts.jsonl`, all or none, and the athlete sends the right message again.

## Remember a change of routine (Built)

```mermaid
sequenceDiagram
    actor Athlete
    participant API as API, from the daily view
    participant Model as Mistral Small
    participant Domain as memory
    participant Files as private/ and data/

    Athlete->>API: "Le water-polo passe au mardi et jeudi", POST /messages
    API->>Model: extraction, through the gateway
    Model-->>API: memory changes
    API->>Domain: apply the change to a copy of the constraints
    Domain-->>API: valid, or the contradiction
    API->>Files: proposal, constraints untouched
    API-->>Athlete: what would be remembered, waiting in the Memory column
    Athlete->>API: Accept, POST /memory/proposals/{proposal_id}/accept
    API->>Domain: apply to the current constraints again
    API->>Files: rewrite constraints, log before and after, record the decision
    API-->>Athlete: remembered
```

A change for one week only stays an unavailable day; it never touches the memory.

## Plan next week (Built)

```mermaid
flowchart LR
    ask["Plan next week<br/>POST /week-proposals"] --> inputs["Inputs by code:<br/>constraints, races, references,<br/>load, history, unavailable days,<br/>rules, knowledge"]
    inputs --> model["Mistral Large<br/>proposes sessions"]
    model --> guard{"Guardrails"}
    guard -- "violations, at most 3 proposals" --> model
    guard -- "passes" --> again{"Inputs changed<br/>meanwhile?"}
    again -- "no" --> store[("data/plans/")]
    again -- "yes: check again<br/>against them" --> recheck{"Guardrails"}
    recheck -- "passes" --> store
    recheck -- "breaks a rule" --> stale["Rule and changed inputs shown,<br/>nothing stored, ask again"]
    store --> show["The week of the daily view<br/>GET /weeks/next"]
    guard -- "never passes" --> refuse["Rules broken shown,<br/>nothing stored"]
```

The model works for minutes on the inputs read when it starts. When it ends, the memory, the recorded facts, the activities and the sports are read again under the write lock: if the athlete changed one meanwhile, the week is checked again against them and stored only if it still passes, and the athlete is told which inputs changed; the model is not asked again (AC-1001, AC-1002). Races, training references and the heart rate profile are not compared: no guardrail reads them. A proposal that ends after the week it proposes has started is not stored (AC-1003).

The guardrails are listed in the README section "Planned week" with their rule files; reading a week (`GET /weeks/{week}`) checks the stored week again against today's data.

## Replan this week (Built)

```mermaid
flowchart LR
    ask["Replan this week<br/>POST /week-replans"] --> first["First day to plan:<br/>today, or tomorrow once<br/>a session is done today"]
    first --> inputs["Inputs as for a week, plus<br/>what was done before that day,<br/>sessions announced after it,<br/>current version's sessions"]
    inputs --> model["Mistral Large<br/>proposes the days to come"]
    model --> guard{"Guardrails on the days to come,<br/>counting what was done"}
    guard -- "violations or a session<br/>on a past day" --> model
    guard -- "passes" --> again{"Inputs changed<br/>meanwhile?"}
    again --> store[("data/plans/:<br/>new version, coach as author,<br/>days past kept")]
    store --> show["Week read again,<br/>days changed and reason shown"]
```

The new version is the plan at once (ADR 0018); the same check again of inputs changed meanwhile applies as for next week. If the first day to plan moved meanwhile, nothing is stored and the athlete asks again; on a Sunday already trained, nothing is left to plan.

## Replan by itself, and restore (Built)

```mermaid
flowchart LR
    change["A message processed, a fetch,<br/>an effort tapped, a memory change"] --> before["Deviations of the week<br/>before and after it"]
    before -- "a new one, or a coach's<br/>version stored in between" --> queue["Replanning queued after<br/>the one running, or joined"]
    before -- "none new" --> done["Nothing asked"]
    save["A profile section the plan<br/>is built from, saved"] -- "the week has a plan<br/>and a day left" --> queue
    queue --> replan["Replan this week,<br/>as above"]
    restore["POST /weeks/{week}/restore"] --> check{"Previous version for the<br/>days to come, guardrails"}
    check -- "passes" --> stored[("New version,<br/>athlete as author")]
    check -- "breaks a rule" --> refused["Refused, with the reasons"]
```

The triggers are a day said unavailable that holds a session to come, a session the plan does not hold, an effort the athlete gave outside the planned band, a rule the plan breaks after a memory change, a session skipped from the brief, and a profile section the plan is built from saved (ADR 0022). A profile save skips the comparison of deviations: it asks for a replanning whenever the week has a plan and a day left, as the references the whole plan rests on changed. A change already accounted for never asks again; a rule broken again on a day counts as new only when another session or commitment breaks it. When the coach stores a version between the two reads, as a replanning running meanwhile does, the reads cannot tell what the change brought, so the replanning that follows is asked for, at the cost of a model call when the running one had already read the change. When the athlete restored one meanwhile, the restored version is read again on the inputs before the change: only a deviation the change brought to it asks for a replanning, which stores over the restore; what the restore brought alone asks for nothing. A restore sent again after its answer was lost gets the restore already made, nothing stored.

## Edit the profile (Built)

The profile page (`/profile`) shows each section read-only with an Edit button. Edit opens the section's form in place; Save sends the whole section (`PUT /profile/{section}`), which the API validates into a typed record, then writes to the section's private files under the write lock: each file is read, changed, then replaced all at once with its permissions kept; a section writing two files reads both before writing either. A refused value is answered 422 naming the field and why, and nothing is written; a file that exists but cannot be read is never rewritten (409). The answer is the profile read again, which the page shows. Cancel closes the form without a call. Saving a section that shapes the plan asks for a replanning of the rest of the week when it has a plan and a day left, a sixth trigger of ADR 0022; Morphology does not (ADR 0027, AC-1105, AC-1106, AC-1123). The Performance section writes the heart rate references with the day each was tested to `heart_rate.json`, removed when the section gives none, and the threshold power and aerobic speed with theirs to the training references, removing the copy of the heart rate and the one date of all the tests. A test day after today is refused (422) and nothing is written. When the training references cannot be written after the heart rate file, the heart rate file is put back as it was, byte for byte, and the error of the training references is answered; a failure to put it back is logged. The page reads the day of each reference from the API, which gives a threshold power or an aerobic speed without a day of its own the one date of all the tests, never when its own day cannot be read; the planner then reads the heart rate from `heart_rate.json` only, and the efforts, the load and the zones follow at once as they are computed when read (AC-1107 to AC-1109, AC-1121, AC-1127, AC-1128, AC-125). The Goals section writes every target race to `races.json`, soonest first, refusing a race added or moved to a day before today, and a race listed twice, the same name on the same day, naming its second listing; the section says whether a race is an A race, so the page says when the season has none; the weeks before the race and the season phases follow at once, and the save replans the rest of the week (AC-1110 to AC-1112, AC-1129). The Constraints and availability section rewrites `constraints.json` whole, dated commitments soonest first, validated as the planner reads it; the save replans the rest of the week, which then places the commitments where they now fall and fits each day's time (AC-1113 to AC-1115). The Profile section writes each sport with its role, and the level of a goal sport, to `sports.json`, which the planner then reads and the guardrails check: a coached session in a sport said not practised is refused (`constraints/sports`); the API refuses a goal sport without a level; the section's usual running volume is read from the recorded runs as the planner reads them; the save replans the rest of the week (AC-1103, AC-1124, AC-1130 to AC-1132); that the week follows each role is scored by the evaluation harness (AC-1133). The Health section writes each body area at risk, with its history, status and last episode, to `health.json`, refusing a last episode after today; the planner reads the areas for the week's prevention and eases the load on an area to watch or painful, scored by the evaluation harness (AC-1134), and the save replans the rest of the week (AC-1116, AC-1125). A painful area is in conservative mode until it is set back to watch or fine: the guardrails refuse a hard coached session in a sport that loads it (`rules/conservative-mode`), a hard commitment that loads it is shown as a notice, and today asks about it every other day from its last episode, every day when that day is not said or still to come (AC-1117, AC-1135, ADR 0028); pain told in the chat does not yet trigger the red flag rules (AC-400 to AC-402). The Interaction preferences section writes the answer length and the rationale mode to `interaction.json`; the save replans nothing, and the next planning or replanning request carries them, in its context and as two lines added to the end of its system message, which a request without preferences never gets (AC-1119, AC-1126; AC-1118 is scored by the evaluation harness).

## Brief of the day (Built)

The daily view opens on the brief of the day, read from `/today`: today's sessions in the latest version of the week, why each is there and how to run it, and whether it is planned, done or skipped. A session said done records a reported session of today with the effort tapped; a session skipped records a skipped session; both are recorded by code, once per tap, against the version the brief came from, and a departure from the plan makes the coach replan by itself, as above. "Something else" opens the chat with "Today, instead: " to complete (ADR 0024, AC-300, AC-315 to AC-317).

## Planned

- **Weekly review** on Sunday evening (AC-600).
- **Replanning from a message** (AC-100 to AC-104), and the scenarios of a replanning by itself not built yet (AC-111, AC-112, AC-115, AC-118). A new version becomes the plan at once and stays reversible (ADR 0018, ADR 0022).
- **Evenings out** (AC-105 to AC-110, AC-119, AC-120): recorded as facts, they may lighten the day after.
- **Answers written by the coach**, beyond recording facts.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
