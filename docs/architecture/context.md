# Context

Who and what MyCoach talks to, and what crosses each boundary. The rest of the architecture zooms into the box in the middle.

> **TL;DR**
> - One athlete, two external services: the Garmin Connect Personal API (read only) and Mistral in the EU (language tasks).
> - Everything the athlete owns stays on their computer: `private/` for what they write, `data/` for what MyCoach records.
> - Only what a task needs leaves the computer, without direct identifiers.

## Diagram

```mermaid
flowchart LR
    athlete(["Athlete<br/>browser on the computer today, phone planned"])
    subgraph computer["Athlete's computer"]
        mycoach["MyCoach<br/>Python, in Docker"]
        private[("private/<br/>constraints, races, references,<br/>heart rate, identifiers")]
        data[("data/<br/>activities, journal, plans,<br/>memory, token usage")]
    end
    garmin["Garmin Connect<br/>Personal API"]
    mistral["Mistral API<br/>EU endpoint"]

    athlete -- "the daily view in a browser, messages" --> mycoach
    mycoach -- "answers, plans, debriefs" --> athlete
    mycoach -- "reads; rewrites constraints on an accepted memory change" --> private
    mycoach -- "reads and writes" --> data
    mycoach -- "fetch activities, HTTPS, personal key" --> garmin
    mycoach -- "messages without identifiers, context for planning" --> mistral
```

## What crosses each boundary

| Boundary | Direction | What | Status |
| --- | --- | --- | --- |
| Athlete and MyCoach | Both | The daily view in a browser on the computer, served by the API; messages in the athlete's words | **Built**, see [Front end](frontend.md) |
| Athlete and MyCoach | Both | The same web app on the phone, over the home network | **Planned**, see [Front end](frontend.md) |
| MyCoach and Garmin | In | Activity payloads, read only; the key is exchanged for a 24-hour token | **Built**, `POST /fetches`; original FIT files **Planned** (AC-704) |
| MyCoach and Mistral | Out and in | Messages to extract facts from, after removing identifiers; the context of a week to plan; typed answers back | **Built**, see [Language model](language-model.md) |
| MyCoach and the files | Local | Everything else | **Built**, see [Data](data.md) |

Nothing is pushed to the watch: the Garmin Personal API is read only, so structured workouts (N-15) remain text for the POC ([ADR 0003](../decisions/0003-poc-technical-choices.md), D-2).

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
