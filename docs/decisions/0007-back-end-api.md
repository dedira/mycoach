# 0007: Back-end API

- **Status:** Accepted; the commands as a second entry point were removed by [ADR 0014](0014-api-only-entry-point.md)
- **Date:** 2026-11-25, accepted 2026-11-26
- **Related needs:** N-06, N-07, N-08, N-09, N-20
- **Related:** ADR 0006 (its client), ADR 0003 (D-5, D-6), ADR 0004, ADR 0005, ADR 0002, [POC definition](../poc/poc-definition.md), [Back-end modules](../architecture/backend-modules.md), [Front end](../architecture/frontend.md), NFR-E1, NFR-E2, NFR-P1, NFR-P5, NFR-A1, NFR-C1

> **TL;DR**
> - Decided: a JSON API over HTTP described by OpenAPI and versioned (1.1), built with FastAPI served by Uvicorn (2.1), over an application layer shared with the commands (3.3); slow operations are jobs the client polls (4.2); one long-running server process in Docker Compose (5.1).
> - The application layer (3.3) is built first, before any endpoint: it removes the orchestration from the commands and makes any later client cheap.
> - Left open: access on the home network (authentication, HTTPS), which blocks the first use from the phone, deferred until after the POC ([ADR 0009](0009-phone-access.md)); how fetches are scheduled; the final data location.

## Context

The POC promises a web app on the athlete's phone ([POC definition](../poc/poc-definition.md)), served from the athlete's own computer ([ADR 0003](0003-poc-technical-choices.md), D-5). The athlete may want a phone app if the POC succeeds; it is out of the POC, but the back end chosen now should serve it without a rewrite.

Today the product is seven commands (`mycoach-fetch`, `mycoach-say`, `mycoach-open`, `mycoach-plan`, `mycoach-memory`, `mycoach-facts`, `mycoach-load`), each run in its own Docker Compose service. Each one wires the domain modules, the stores and the model provider itself, then prints text: the command layer holds the wiring, the orchestration of an operation (read the inputs, call the planner, store the version) and its display. The functional tests drive these commands. [Front end](../architecture/frontend.md) lists the operations a client needs.

The data lives in two places, listed file by file in [Data](../architecture/data.md): `data/` (activities, messages and recorded facts, memory proposals, decisions and changes, plans, token usage) and `private/` (identifiers, heart rate, training references, races and constraints). Accepting a memory proposal rewrites the constraints file in `private/`; removing a fact rewrites the facts file in `data/`.

The forces:
- **A timeboxed, throw-away-friendly POC:** 2 to 3 weeks of build from 2026-11-20 ([POC definition](../poc/poc-definition.md)), and choices that do not bind the final product (ADR 0003). Work done for the phone app is lost if the POC stops.
- **Several clients over time:** the web app now, maybe a phone app later, the commands, scripts. Each must get the same operations and the same typed records.
- **The core is Python** and stays the only place where coaching logic lives: a client formats, it never computes.
- **Testability:** acceptance scenarios drive the product through its public entry points and assert observable outcomes (AGENTS.md); free text from a model is never asserted exactly.
- **Slow operations:** proposing a week calls the large model with reasoning and may take minutes; fetching activities calls the activity platform. The chat calls only the small extraction model today; the conversation task, with its escalation to the reasoning model (ADR 0005, T4), is designed but not built, and will come with replanning from a message.
- **One user, one maintainer working with AI agents:** little code and tooling to keep up; well-known tools help the agents.
- **Privacy and cost:** the data stays on the athlete's computer (NFR-P1, NFR-P5); no hosting cost beyond the cap (NFR-C1); every boundary is replaceable (NFR-A1).

Five sub-decisions are independent and are decided separately: the interface style (1), the web framework (2), where the orchestration lives (3), how slow operations run (4) and how the server runs (5). Access on the home network gets its own record (see Consequences).

## Options considered

### 1. Interface style

1. **JSON over HTTP, described by an OpenAPI document and versioned in the path (`/api/v1/...`).** Endpoints follow the operations of the product (send a message, propose a week, accept a memory proposal).
   - Pros: every client can call it (browser, phone app, script); the typed records already serialize to JSON (`mycoach-load --json`); the OpenAPI document gives typed clients and a checkable contract; the version prefix lets an installed phone app keep working while the API changes.
   - Cons: the contract must be kept stable once a client depends on it.
2. **GraphQL.**
   - Pros: a client asks for exactly the fields it needs; one endpoint.
   - Cons: a schema layer beside the typed records; caching and error handling are less standard; flexible queries bring nothing to a handful of fixed screens.
3. **gRPC.**
   - Pros: strict contracts, fast binary messages.
   - Cons: a browser needs a gRPC-Web proxy; code generation in every client; heavy for one user.
4. **HTML over the wire only, with no JSON API.**
   - Pros: the least code for a web app alone (see ADR 0006, option 1.2).
   - Cons: a phone app cannot use it; acceptance tests assert HTML instead of data; a JSON API would be added later anyway, over the application layer (3.3).

### 2. Web framework

1. **FastAPI, served by Uvicorn.** Built on Starlette and Pydantic; derives validation and the OpenAPI document from the type hints; a test client over HTTPX.
   - Pros: uses the Pydantic records the code already has; one of the most used Python API frameworks, so widely known by agents and reviewers; officially supports Python 3.14 since version 0.118.3; MIT licence (Uvicorn: BSD).
   - Cons: a fast-moving project led by its creator, with frequent releases to follow; dependency injection and async to use with care.
2. **Litestar.**
   - Pros: same strengths (typed, OpenAPI, Pydantic or msgspec); a team of maintainers.
   - Cons: smaller community and fewer examples, so less known by agents.
3. **Django with Django Ninja.**
   - Pros: a complete, long-lived framework; Ninja gives Pydantic schemas and OpenAPI.
   - Cons: built around a database, an ORM and an admin the product does not use (it stores files, ADR 0003 D-6).
4. **Flask with an extension for validation and OpenAPI.**
   - Pros: small and well known.
   - Cons: validation and OpenAPI come from extensions, not from the records; synchronous by default.

### 3. Where the orchestration lives

1. **The API calls the command functions.**
   - Pros: no move.
   - Cons: commands print text and return exit codes; the API would parse output.
2. **The API wires the domain and stores itself, beside the commands.**
   - Pros: no change to the commands.
   - Cons: every operation is written twice and drifts.
3. **An application layer: the wiring (settings, stores, model provider) and one function per operation (for example "propose next week", "accept a memory proposal"), taking typed inputs and returning typed records.** The commands and the API both call it and only parse input and format output.
   - Pros: one place per operation; the commands keep working; a third client costs only its own entry point; the command modules get thinner.
   - Cons: a refactoring of the command layer before the API, with its own tests.

### 4. Slow operations

1. **A long synchronous request** that answers when the work is done.
   - Pros: simplest.
   - Cons: a phone that locks or a proxy timeout loses the answer; nothing to show meanwhile.
2. **A job resource:** the request starts the operation and answers at once with a job; the client polls the job until it is done and then reads the result. Job state is stored under `data/`.
   - Pros: works the same for a browser and a phone app; survives a closed screen; testable as plain requests.
   - Cons: a job record and a status endpoint to build.
3. **A push channel (server-sent events or websockets)** with progress events.
   - Pros: live progress.
   - Cons: a connection to keep open, awkward on a phone app in the background; more to test. Can be added on top of 4.2 later.

### 5. How the server runs

1. **One long-running server process in its own Docker Compose service**, started by a mise task and restarted by Docker; one Uvicorn worker, and jobs run in a worker thread inside the same process.
   - Pros: same image and tooling as today ([ADR 0004](0004-development-tooling.md)); no broker.
   - Cons: a job in progress is lost if the process stops; it is marked failed at start and can be run again. The commands still run beside it in their own containers, so writes need a lock shared between processes.
2. **The same, plus a separate worker and a task queue** (with a broker such as Redis).
   - Pros: jobs survive a restart; scales.
   - Cons: two more services for one user and a handful of jobs a week.

### Build cost against the timebox

Rough estimates by the maintainer, with agents, to check against the first increment: the application layer (3.3) about 1 day, the jobs (4.2) about 1 day, the API endpoints over them about 1 to 2 days, the write lock, the static serving with its Docker build stage and the OpenAPI check in CI about half a day each. That is about 4.5 to 5.5 days for the back end of the web app. Options 3.2 and 4.1 and no OpenAPI check would save about 2.5 days now and cost more when a second client comes. The operations no command offers yet (see Consequences) are counted with the scenarios they serve, not here.

## Decision

Accepted by the athlete on 2026-11-26: **1.1, a versioned JSON API over HTTP with an OpenAPI document; 2.1, FastAPI served by Uvicorn; 3.3, an application layer shared by the commands and the API; 4.2, jobs the client polls for slow operations; 5.1, one long-running server process in Docker Compose**. A JSON API serves the web app now and a phone app later with the same contract; FastAPI turns the Pydantic records the code already has into that contract with the least new code; the application layer keeps one place per operation; polling a job is the simplest pattern that works on a phone; one process is enough for one athlete. The part of the cost due to these choices, about 2.5 days, is accepted against the timebox, to be checked after the first increment. The web app that calls this API is decided in [ADR 0006](0006-web-app-technology.md).

## Consequences

- The wiring and the orchestration move from `mycoach.cli` into an application layer, in its own change before any endpoint. The import contracts change in the same change:
  - the providers may be imported by the application layer only, instead of `mycoach.cli`;
  - the application layer may be imported by `mycoach.cli` and the API entry point only;
  - the API entry point is protected like `mycoach.cli`, and the two entry points never import each other;
  - the domain may not import the application layer or the API.
- FastAPI and Uvicorn are pinned with the lockfile.
- Every response and request body is a typed record, validated at the boundary; errors map from the domain exceptions to HTTP statuses in one place.
- The OpenAPI document is committed and checked in CI, so a change to the contract shows in review; a breaking change needs a new version prefix.
- The contract covers the operations of the commands and three more the screens need: fetching new activities from the app (today `mycoach-fetch`, run by hand), accepting or declining a new version of the week (AC-113, AC-114) and onboarding (AC-001 to AC-003). Each is added with the scenario it serves.
- Proposing a week and fetching activities are jobs. Sending a chat message is a job too, from the first version, so the contract does not change when its escalation to the reasoning model is built. One job of each kind runs at a time, so a chat message never waits behind a week proposal, and model spending stays bounded. A week proposal reads its inputs when it starts; what the athlete sees when the memory or the facts change before it is stored is specified by an acceptance scenario before the jobs are built. Decided by the athlete on 2026-11-26 (AC-1001, AC-1002): when the proposal ends, the code checks the week again against the inputs as they are then; it is stored if it still passes every rule, otherwise it is not, and the athlete is told which inputs changed meanwhile, with no further model call. Also decided by the athlete on 2026-11-26: a message sent while another is processed is saved at once and queued, processed in order; a fetch asked from the app reads the last 28 days, without the original files.
- Every write to `data/` and to the files of `private/` that the product rewrites takes a file lock, held across the read and the write, so a command and the server never interleave writes or lose an update. It is new work with its own tests; the mechanism is in [ADR 0008](0008-concurrent-writes.md).
- The server's container mounts `data/` and `private/` writable, like the `memory` service today.
- Each acceptance scenario has one entry point. A scenario moves from the commands to the API, through the test client in process, in the change that builds its screen; the others stay on the commands.
- The server serves the built web app of ADR 0006 as static files, with a fallback route to the app's entry page; the Docker image gets a build stage for it.
- In the container the server binds all interfaces, and Compose publishes its port on the host's `127.0.0.1` only, until the access record is decided. The phone cannot reach it before then: that record blocks the first use from the phone.

Reversal cost (NFR-A1): the domain modules and the stores do not depend on the framework, and the application layer is plain Python. Changing the framework replaces the API entry point and its tests; dropping the API leaves the commands working.

Still to decide, each in its own record or change:
- Access on the home network and beyond: authentication of the web app and of a phone app, HTTPS, what happens away from home. Needed before the first use from the phone.
- How fetches from the activity platform are scheduled, and whether the app starts one when it opens.
- The final data location ([ADR 0002](0002-data-storage-location.md)).
