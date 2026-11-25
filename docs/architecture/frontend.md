# Front end

What the web app must offer, and what is left to decide. Nothing on this page is built.

> **TL;DR**
> - **Planned:** a web app used from the athlete's phone browser, served from the athlete's own computer over the home network.
> - Its technology is not chosen: [ADR 0006](../decisions/0006-web-app-technology.md) compares the options against the needs below and waits for a decision. The API it calls is proposed in [ADR 0007](../decisions/0007-back-end-api.md).
> - It adds no coaching logic: it calls the same back end as the commands.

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

## Contract with the back end (Planned)

The app talks to the back end through an API, proposed in [ADR 0007](../decisions/0007-back-end-api.md) as a versioned JSON API that a phone app could use too. It needs, at least, the operations the commands offer today:

| Operation | Today's command |
| --- | --- |
| Send a message, get what was recorded and proposed | `mycoach-say` |
| Get what is due today | `mycoach-open` |
| Get a week and its checks; ask for next week | `mycoach-plan show`, `mycoach-plan propose` |
| Get the memory; accept or reject a proposal | `mycoach-memory` |
| List and remove recorded facts | `mycoach-facts` |
| Get the load | `mycoach-load --json` |

The back end returns typed records, the ones the commands already build, so the app formats and never computes.

## Left to decide

- The web technology: proposed in [ADR 0006](../decisions/0006-web-app-technology.md), not decided.
- The API style, the framework, slow operations and how the back end runs: proposed in [ADR 0007](../decisions/0007-back-end-api.md), not decided.
- How fetches are scheduled.
- Access on the home network: authentication, and what happens away from home.
- The final data location ([ADR 0002](../decisions/0002-data-storage-location.md)).

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
