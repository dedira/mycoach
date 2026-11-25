# Deployment

What runs where, today and in the planned web app.

> **TL;DR**
> - Today: one Docker image, one Compose service per command, started by mise tasks on the athlete's computer. Each run reads and writes files, then stops.
> - Planned: a long-running back end on the same computer, serving a web app to the athlete's phone over the home network.
> - Where the data finally lives is still open ([ADR 0002](../decisions/0002-data-storage-location.md)).

## Today (Built)

```mermaid
flowchart TB
    subgraph host["Athlete's computer"]
        mise["mise tasks<br/>fetch, say, load, coach, plan, plan:propose, memory, facts"]
        subgraph compose["Docker Compose, image mycoach:poc"]
            fetch["fetch"]
            say["say"]
            load["load"]
            open["open"]
            plan["plan"]
            memory["memory"]
            facts["facts"]
        end
        env[".env<br/>API keys"]
        privatedir[("private/")]
        datadir[("data/")]
        rules[("knowledge/ and rules,<br/>copied into the image")]
    end
    garmin["Garmin Connect Personal API"]
    mistral["Mistral, EU"]

    mise --> compose
    env -. "env_file" .-> compose
    compose -->|"data/ read and write"| datadir
    say -->|"private/ read only"| privatedir
    load -->|"private/ read only"| privatedir
    open -->|"private/ read only"| privatedir
    plan -->|"private/ read only"| privatedir
    memory -->|"private/ writable"| privatedir
    rules --> compose
    fetch --> garmin
    say --> mistral
    plan --> mistral
```

| Command | Compose service | mise task | Reaches | Reads `private/` |
| --- | --- | --- | --- | --- |
| `mycoach-fetch` | `fetch` | `fetch` | Garmin | No |
| `mycoach-say` | `say` | `say` | Mistral | Read only |
| `mycoach-load` | `load` | `load` | none | Read only |
| `mycoach-open` | `open` | `coach` | none | Read only |
| `mycoach-plan` | `plan` | `plan`, `plan:propose` | Mistral for `propose` | Read only |
| `mycoach-memory` | `memory` | `memory` | none | Writable |
| `mycoach-facts` | `facts` | `facts` | none | No |

Details that matter:
- The container runs as user id 1000 (`MYCOACH_UID` and `MYCOACH_GID` override it) and uses the host's time zone through `/etc/localtime`, so "today" is the athlete's day.
- Bind mounts never create a missing folder: a missing `data/` or `private/` stops the command instead of creating it owned by root.
- The image holds the code, the knowledge cards and the rules; it never holds `.env`, `data/` or `private/` (`.dockerignore`).
- CI builds the image, checks the Compose file and starts every command with `--help`.

## Planned: the web app

```mermaid
flowchart LR
    phone["Phone browser"]
    subgraph host["Athlete's computer, home network"]
        web["Web app<br/>technology to decide"]
        api["Back end<br/>long-running, same Python core"]
        files[("private/ and data/")]
    end
    garmin["Garmin"]
    mistral["Mistral, EU"]

    phone -- "HTTP on the home network" --> web
    web --> api
    api --> files
    api --> garmin
    api --> mistral
```

- **Runtime:** the athlete's own computer, reached from the phone over the home network ([ADR 0003](../decisions/0003-poc-technical-choices.md), D-5). Remote access is out of the POC.
- **Core reuse:** the back end calls the same domain modules as the commands; only the entry point changes (see [Back-end modules](backend-modules.md)).
- **Open:**
  - the web technology, a decision record still to write;
  - the final data location (ADR 0002);
  - scheduled fetches, today run by hand;
  - authentication on the home network.
