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
- Bind mounts never create a missing folder: a missing `data/` or `private/` stops the command instead of creating it owned by root. The mise tasks create them first, as the athlete's user.
- The image holds the code, the knowledge cards and the rules; it never holds `.env`, `data/` or `private/` (`.dockerignore`).
- CI runs every hook and test (`mise run check`), builds the image, checks the Compose file, starts every command with `--help` and reads the planning knowledge inside the image.

## Planned: the web app

```mermaid
flowchart LR
    phone["Phone browser"]
    subgraph host["Athlete's computer, home network"]
        web["Web app<br/>proposed in ADR 0006"]
        api["Back end, JSON API<br/>proposed in ADR 0007"]
        files[("private/ and data/")]
    end
    garmin["Garmin"]
    mistral["Mistral, EU"]

    phone -- "HTTP on the home network" --> web
    web -- "JSON over HTTP" --> api
    api --> files
    api --> garmin
    api --> mistral
```

- **Runtime:** the athlete's own computer, reached from the phone over the home network ([ADR 0003](../decisions/0003-poc-technical-choices.md), D-5). Remote access is out of the POC.
- **Core reuse:** the back end and the commands would call one application layer over the same domain modules, as proposed in [ADR 0007](../decisions/0007-back-end-api.md) (see [Back-end modules](backend-modules.md)); the back end would also serve the built web app.
- **Open:**
  - the web technology ([ADR 0006](../decisions/0006-web-app-technology.md)) and the back-end API and how it runs ([ADR 0007](../decisions/0007-back-end-api.md)), both proposed;
  - the final data location (ADR 0002);
  - scheduled fetches, today run by hand;
  - authentication on the home network.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
