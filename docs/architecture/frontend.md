# Front end

What the web app must offer, and what is left to decide. The web app is not built; the reads of its contract with the back end are.

> **TL;DR**
> - **Planned:** a web app served from the athlete's own computer: used in its browser during the POC, from the phone after it ([ADR 0009](../decisions/0009-phone-access.md)).
> - Its technology is decided in [ADR 0006](../decisions/0006-web-app-technology.md): a single-page app in TypeScript with React, installable on the phone. The API it calls, a versioned JSON API built with FastAPI, is decided in [ADR 0007](../decisions/0007-back-end-api.md).
> - It adds no coaching logic: it calls the API, over the same application layer as the commands.

## Needs it serves

| Need | What the app must do |
| --- | --- |
| N-08, NFR-E2 | A chat in text, voice through the phone keyboard; see and correct what the coach remembers |
| N-09 | On opening, show what is due: the brief, the pending debrief or the weekly review (pull, no notifications in the POC) |
| N-20 | A simple view of the week, sessions by day with their zone and description |
| N-07, NFR-U1 | Rate a session or report how one feels in a few seconds; daily use under a minute |
| NFR-P1, NFR-P5 | Keep data on the athlete's computer; send nothing to a third party beyond what the back end already sends |
| NFR-U2 | Short messages, depth on demand |

## Screens (Planned)

```mermaid
flowchart LR
    today["Today<br/>what is due: debrief, brief, review"]
    chat["Chat<br/>messages and answers"]
    week["Week<br/>planned sessions, checks"]
    memory["Memory<br/>what is remembered, proposals to accept"]
    facts["Recorded facts<br/>remove a mistake"]

    today --> chat
    today --> week
    chat --> memory
    chat --> facts
    week --> chat
```

Each screen maps to a command that exists today: Today to `mycoach-open`, Chat to `mycoach-say`, Week to `mycoach-plan`, Memory to `mycoach-memory`, Recorded facts to `mycoach-facts`.

## Contract with the back end (partly Built)

The app talks to the back end through the versioned JSON API of [ADR 0007](../decisions/0007-back-end-api.md), which a phone app could use too, with a client generated from its OpenAPI document. It needs, at least, the operations the commands offer today:

| Operation | Today's command |
| --- | --- |
| Send a message, get what was recorded and proposed | `mycoach-say` |
| Get what is due today | `mycoach-open` |
| Get a week and its checks; ask for next week | `mycoach-plan show`, `mycoach-plan propose` |
| Get the memory; accept or reject a proposal | `mycoach-memory` |
| List and remove recorded facts | `mycoach-facts` |
| Get the load | `mycoach-load --json` |
| Fetch new activities | `mycoach-fetch`, run by hand today |
| Accept or decline a new version of the week | none yet (AC-113, AC-114) |
| Onboarding: confirm the profile, goals and constraints | none yet (AC-001 to AC-003) |

The back end returns typed records, the ones the commands already build, so the app formats and never computes. Built so far: the reads (what is due today, the load, a week and its checks, the memory, the recorded facts), accepting or rejecting a memory proposal by its whole identifier, removing facts sent back as listed (their `index` and `fact`), and the slow operations as jobs the app polls until they succeed or fail, and finds again with `.../latest` when the screen is reopened: proposing next week, fetching the last 28 days of activities, and sending a message, which is saved at once under an identifier the app gives it and processed after the ones before it; each write is safe to send twice, as a double tap or a retry does: a decision made again the same way changes nothing, and a fact no longer where it was listed stops the removal with a conflict; an error answers with a `kind` the app can act on (`not_found`, `conflict`, `busy`, `unavailable`, `budget_spent`, `upstream`, `invalid`, `configuration`, `internal`) and a `detail` to show; every error, a request the contract refuses and a bug included, has that shape, and a configuration problem or a bug keeps its message in the server log.

## Left to decide

- The Node toolchain, in an update of [ADR 0004](../decisions/0004-development-tooling.md), before the first screen.
- The router and the data-fetching library.
- How fetches are scheduled.
- Access on the home network: authentication, HTTPS, and what happens away from home; it blocks the first use from the phone. Deferred until after the POC ([ADR 0009](../decisions/0009-phone-access.md)): during the POC the app runs in the computer's browser.
- The final data location ([ADR 0002](../decisions/0002-data-storage-location.md)).

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
