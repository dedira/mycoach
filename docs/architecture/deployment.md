# Deployment

What runs where, today and in the planned web app.

> **TL;DR**
> - Today: one Docker image, one Compose service per command, started by mise tasks on the athlete's computer. Each run reads and writes files, then stops.
> - Built: the API server runs as a long-running Compose service, `api`, reachable from this computer only (`127.0.0.1:8000`); it answers the read routes (today, load, weeks, memory, facts), the quick writes (decide a memory proposal, remove facts), and the slow operations as jobs it polls: proposing next week, fetching the activities of a window of days, the last 28 by default, sending a message.
> - Built: the image holds the built web app, and the API serves it at `http://127.0.0.1:8000/`; its screens are still to build.
> - Planned: the API serves the operations and the web app to the athlete's phone over the home network, once access is decided.
> - Where the data finally lives is still open ([ADR 0002](../decisions/0002-data-storage-location.md)).

## Today (Built)

```mermaid
flowchart TB
    subgraph host["Athlete's computer"]
        mise["mise tasks<br/>fetch, say, load, coach, plan, plan:propose, memory, facts, api"]
        subgraph compose["Docker Compose, image mycoach:poc"]
            fetch["fetch"]
            say["say"]
            load["load"]
            open["open"]
            plan["plan"]
            memory["memory"]
            facts["facts"]
            api["api, long-running<br/>127.0.0.1:8000"]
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
    api -->|"private/ writable"| privatedir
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
| `mycoach-api` | `api`, restarted by Docker, health checked | `api`, `api:stop` | none yet | Writable |

Details that matter:
- The container runs as user id 1000 (`MYCOACH_UID` and `MYCOACH_GID` override it) and uses the host's time zone through `/etc/localtime`, so "today" is the athlete's day.
- Bind mounts never create a missing folder: a missing `data/` or `private/` stops the command instead of creating it owned by root. The mise tasks create them first, as the athlete's user.
- The commands and the server may run at the same time: every write takes the lock `data/.write.lock` ([Data](data.md#concurrent-writes-built)). On Docker Desktop for macOS or Windows, where a lock between containers on a bind mount was reported not exclusive, the check before each rewrite makes a lost update unlikely and visible, not impossible.
- One server process owns the jobs of a data directory: a job it finds queued or running that none of its threads holds was left by a server that stopped. On first use, a message not yet processed is queued again, in the order it was sent; any other such job is failed, to be asked for again. Never run two servers on the same `data/`.
- Running the product natively on Windows, outside Docker, is not supported yet: the stores make a replaced file durable by opening its folder, which Windows does not allow.
- The image holds the code, the knowledge cards, the rules and the built web app (`/app/web`, built in a Node stage, no Node kept); it never holds `.env`, `data/` or `private/` (`.dockerignore`).
- `mise run ci` runs every hook and test (`mise run check`), then builds the image, checks the Compose file, starts every command with `--help`, finds the built web app and reads the planning knowledge inside the image (`mise run image:check`). The pre-push hook runs it on a clean copy of the pushed commit, and CI on each pull request (ADR 0013). The lock tests run natively on macOS and Windows when a pull request changes the lock.

## Planned: the web app

```mermaid
flowchart LR
    subgraph phoneside["Phone"]
        web["Web app, React, in the browser<br/>ADR 0006"]
    end
    subgraph host["Athlete's computer, home network"]
        api["Back end, FastAPI<br/>JSON API and the web app's static files<br/>ADR 0007"]
        files[("private/ and data/")]
    end
    garmin["Garmin"]
    mistral["Mistral, EU"]

    web -- "HTTP on the home network, after the access decision" --> api
    api --> files
    api --> garmin
    api --> mistral
```

- **Runtime:** the athlete's own computer, reached from the phone over the home network ([ADR 0003](../decisions/0003-poc-technical-choices.md), D-5). Remote access is out of the POC.
- **Core reuse:** the back end will call the application layer the commands already call (Built), over the same domain modules, as decided in [ADR 0007](../decisions/0007-back-end-api.md) (see [Back-end modules](backend-modules.md)); the back end serves the built web app (Built).
- **Open:**
  - access on the home network: authentication and HTTPS, which block the first use from the phone and the installation on Android; deferred until after the POC ([ADR 0009](../decisions/0009-phone-access.md)), the app being used on the computer meanwhile;
  - the final data location (ADR 0002);
  - scheduled fetches, today run by hand.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
