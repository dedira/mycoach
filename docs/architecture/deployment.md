# Deployment

What runs where, today and in the planned web app.

> **TL;DR**
> - Today: one Docker image and one long-running Compose service, `app`: the API, which also serves the built web app, reachable from this computer only (`http://127.0.0.1:8000`). `mise run start` builds the image and starts it, `mise run stop` stops it ([ADR 0014](../decisions/0014-api-only-entry-point.md)).
> - The API answers the read routes (today, load, weeks, memory, facts), the quick writes (decide a memory proposal, remove facts), and the slow operations as jobs it polls: proposing next week, fetching the activities of a window of days, the last 28 by default, sending a message. The daily view calls them.
> - Planned: the API serves the operations and the web app to the athlete's phone once access is decided: over the home network in the POC's plan, at home and away in the MVP's plan below.
> - Decided for the MVP, not built: the same image runs on the home NAS, which keeps the data, reached from the phone at home and away through a private overlay network ([ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md), [ADR 0002](../decisions/0002-data-storage-location.md)).

## Today (Built)

```mermaid
flowchart TB
    subgraph host["Athlete's computer"]
        mise["mise tasks<br/>start, stop"]
        browser["Browser<br/>the daily view"]
        subgraph compose["Docker Compose, image mycoach:poc"]
            app["app, long-running<br/>API and web app, 127.0.0.1:8000"]
        end
        env[".env<br/>API keys"]
        privatedir[("private/")]
        datadir[("data/")]
        rules[("knowledge/ and rules,<br/>copied into the image")]
    end
    garmin["Garmin Connect Personal API"]
    mistral["Mistral, EU"]

    mise --> compose
    browser -->|"HTTP"| app
    env -. "env_file" .-> compose
    app -->|"data/ read and write"| datadir
    app -->|"private/ writable"| privatedir
    rules --> compose
    app --> garmin
    app --> mistral
```

| Process | Compose service | mise task | Reaches | Reads `private/` |
| --- | --- | --- | --- | --- |
| `mycoach-api`, the API serving the web app | `app`, restarted by Docker, health checked | `start` (builds the image first), `stop` | Garmin, Mistral | Writable: accepting a memory change rewrites the constraints |

Details that matter:
- The container runs as user id 1000 (`MYCOACH_UID` and `MYCOACH_GID` override it) and uses the host's time zone through `/etc/localtime`, so "today" is the athlete's day.
- Bind mounts never create a missing folder: a missing `data/` or `private/` stops the server instead of creating it owned by root. `mise run start` creates them first, as the athlete's user, and removes the containers of services the Compose file no longer has.
- Every write takes the lock `data/.write.lock` ([Data](data.md#concurrent-writes-built)), between the server's threads and any other process writing the same data, such as a test or a script. On Docker Desktop for macOS or Windows, where a lock between containers on a bind mount was reported not exclusive, the check before each rewrite makes a lost update unlikely and visible, not impossible.
- One server process owns the jobs of a data directory: a job it finds queued or running that none of its threads holds was left by a server that stopped. On first use, a message not yet processed is queued again, in the order it was sent; any other such job is failed, to be asked for again. Never run two servers on the same `data/`.
- Running the product natively on Windows, outside Docker, is not supported yet: the stores make a replaced file durable by opening its folder, which Windows does not allow.
- The image holds the code, the knowledge cards, the rules and the built web app (`/app/web`, built in a Node stage, no Node kept); it never holds `.env`, `data/` or `private/` (`.dockerignore`).
- `mise run ci` runs every hook and test (`mise run check`), then builds the image, checks the Compose file, starts the server's command with `--help`, finds the built web app and reads the planning knowledge inside the image (`mise run image:check`). The pre-push hook runs it on a clean copy of the pushed commit, and CI on each pull request (ADR 0013). The lock tests run natively on macOS and Windows when a pull request changes the lock.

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
- **Core reuse:** the back end calls the application layer (Built), over the domain modules, as decided in [ADR 0007](../decisions/0007-back-end-api.md) (see [Back-end modules](backend-modules.md)); the back end serves the built web app (Built).
- **Open:**
  - access on the home network: authentication and HTTPS, which block the first use from the phone and the installation on Android; deferred for the POC ([ADR 0009](../decisions/0009-phone-access.md)), the app being used on the computer meanwhile, and decided for the MVP on the NAS below;
  - the data location: the computer for the POC, the NAS for the MVP ([ADR 0002](../decisions/0002-data-storage-location.md), [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md));
  - scheduled fetches, today run by hand.

## Planned: the MVP on the home NAS

Decided in [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md); nothing below is built yet.

```mermaid
flowchart LR
    subgraph phoneside["Phone, at home or away"]
        web["Web app in the browser,<br/>installed"]
    end
    subgraph nas["Home NAS, always on"]
        ts["Tailscale, tailscale serve<br/>HTTPS for the ts.net name"]
        subgraph cm["Container Manager, image mycoach"]
            api["API and web app<br/>loopback address only, device token"]
        end
        files[("private/ and data/<br/>shared folder")]
    end
    computer["Athlete's computer<br/>development, tests, image build,<br/>its own data"]
    offsite[("Encrypted copy<br/>off the NAS")]
    garmin["Garmin"]
    mistral["Mistral, EU"]

    web -- "overlay network" --> ts
    ts --> api
    api --> files
    files -. "encrypted backup" .-> offsite
    computer -. "built image" .-> cm
    api --> garmin
    api --> mistral
```

- **Runtime:** the same Docker image and Compose project, run by the NAS's container package; the image is built and checked on the computer, then carried to the NAS.
- **Data:** `private/` and `data/` in a shared folder of the NAS, still files; an encrypted copy goes off the NAS, the NAS being today the target of the athlete's other backups. The computer keeps its own folders for development and tests and never mounts the NAS's.
- **Access:** the recommendation of [ADR 0009](../decisions/0009-phone-access.md), with the NAS as host: nothing open on the router, a device token checked by the API.
- **The NAS's own setup** (Built, outside the repository): packages, shared folder, snapshots, overlay network, described step by step in [NAS setup](../operations/nas-setup.md). The repository's part is open for building by [ADR 0031](../decisions/0031-open-the-build-phase-for-the-mvp-hosting.md).
- **Open:** the encrypted copy off the NAS and its size (issue #206, checks 4 and 5), and the checks that need the app running on the NAS, HTTPS to the container included ([ADR 0030 checklist](../decisions/0030-mvp-hosting-on-the-home-nas.md#checklist-on-the-nas), 3 and 6 to 9); the day the NAS's operating system stops getting security fixes.

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
