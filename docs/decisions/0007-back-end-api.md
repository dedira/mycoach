# 0007: Back-end API

- **Status:** Proposed
- **Date:** 2026-11-25
- **Related needs:** N-07, N-08, N-09, N-20
- **Related:** ADR 0006 (its client), ADR 0003 (D-5), ADR 0004, ADR 0002, [POC definition](../poc/poc-definition.md), [Back-end modules](../architecture/backend-modules.md), [Front end](../architecture/frontend.md), NFR-E1, NFR-E2, NFR-P1, NFR-P5, NFR-A1, NFR-C1, NFR-Q2

> **TL;DR**
> - Proposed, not decided: the athlete chooses.
> - Recommendation: a JSON API over HTTP described by OpenAPI and versioned (1.1), built with FastAPI (2.1), over an application layer shared with the commands (3.3); slow operations are jobs the client polls (4.2); one long-running server process in Docker Compose (5.1).
> - Left open: access on the home network (authentication, HTTPS), how fetches are scheduled, the final data location.

## Context

The POC promises a web app on the athlete's phone ([POC definition](../poc/poc-definition.md)), served from the athlete's own computer ([ADR 0003](0003-poc-technical-choices.md), D-5). The athlete may want a phone app if the POC succeeds; it is out of the POC, but the back end chosen now should serve it without a rewrite.

Today the product is a set of commands. Each one wires the domain modules and the stores itself, then prints text: the command layer holds both the orchestration of an operation (read the inputs, call the planner, store the version) and its display. [Front end](../architecture/frontend.md) lists the operations a client needs, each matching a command.

The forces:
- **Several clients over time:** the web app now, maybe a phone app later, the commands, scripts. Each must get the same operations and the same typed records.
- **The core is Python** and stays the only place where coaching logic lives: a client formats, it never computes.
- **Testability:** acceptance scenarios drive the product through a public entry point and assert observable outcomes (NFR-Q2); free text from a model is never asserted exactly.
- **Slow operations:** proposing a week calls the large model with reasoning and can take minutes.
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
4. **HTML over the wire only**, as first proposed in [ADR 0006](0006-web-app-technology.md).
   - Pros: the least code for a web app alone.
   - Cons: a phone app cannot use it; acceptance tests assert HTML instead of data; a JSON API would be added later anyway.

### 2. Web framework

1. **FastAPI.** Built on Starlette and Pydantic; derives validation and the OpenAPI document from the type hints; a test client over HTTPX.
   - Pros: uses the Pydantic records the code already has; one of the most used Python API frameworks, so widely known by agents and reviewers; MIT licence.
   - Cons: a fast-moving project led by one maintainer; dependency injection and async to use with care.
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
3. **An application layer: one function per operation (for example "propose next week", "accept a memory proposal"), taking typed inputs and returning typed records.** The commands and the API both call it and only parse input and format output.
   - Pros: one place per operation; the commands keep working; a third client costs only its own entry point.
   - Cons: a refactoring of the command layer before the API, with its own tests.

### 4. Slow operations

1. **A long synchronous request** that answers when the week is proposed.
   - Pros: simplest.
   - Cons: a phone that locks or a proxy timeout loses the answer; nothing to show meanwhile.
2. **A job resource:** the request starts the operation and answers at once with a job; the client polls the job until it is done and then reads the result. Job state is stored under `data/`.
   - Pros: works the same for a browser and a phone app; survives a closed screen; testable as plain requests.
   - Cons: a job record and a status endpoint to build.
3. **A push channel (server-sent events or websockets)** with progress events.
   - Pros: live progress.
   - Cons: a connection to keep open, awkward on a phone app in the background; more to test. Can be added on top of 4.2 later.

### 5. How the server runs

1. **One long-running server process in its own Docker Compose service**, started by a mise task and restarted by Docker; jobs run in a worker inside the same process.
   - Pros: same image and tooling as today ([ADR 0004](0004-development-tooling.md)); no broker; one process writes the files.
   - Cons: a job in progress is lost if the process stops; it is marked failed at start and can be run again.
2. **The same, plus a separate worker and a task queue** (with a broker such as Redis).
   - Pros: jobs survive a restart; scales.
   - Cons: two more services for one user and a handful of jobs a week.

## Decision

None yet: this record is proposed for the athlete's decision.

The recommendation is **1.1, a versioned JSON API over HTTP with an OpenAPI document; 2.1, FastAPI; 3.3, an application layer shared by the commands and the API; 4.2, jobs the client polls for slow operations; 5.1, one long-running server process in Docker Compose**. A JSON API serves the web app now and a phone app later with the same contract; FastAPI turns the Pydantic records the code already has into that contract with the least new code; the application layer keeps one place per operation; polling a job is the simplest pattern that works on a phone; one process is enough for one athlete.

## Consequences

If the recommendation is accepted:
- The orchestration moves from `mycoach.cli` into an application layer, in its own change before any endpoint, with an import contract: the commands and the API may import it, the domain may not.
- An API entry point is added beside `mycoach.cli`; the contract "Only the entry point wires the application" is extended to it. FastAPI and an ASGI server are pinned with the lockfile.
- Every response and request body is a typed record, validated at the boundary; errors map from the domain exceptions to HTTP statuses in one place.
- The OpenAPI document is committed and checked in CI, so a change to the contract shows in review; a breaking change needs a new version prefix.
- Acceptance scenarios that a client drives run against the API over HTTP; the commands stay covered by their own functional tests.
- Proposing a week becomes a job; only one runs at a time, which also bounds model spending.
- Commands and the server may run at the same time: the stores take a file lock on write.
- The server listens on `localhost` only until the access record is decided.

Reversal cost (NFR-A1): the domain modules and the stores do not depend on the framework, and the application layer is plain Python. Changing the framework replaces the API entry point and its tests; dropping the API leaves the commands working.

Still to decide, each in its own record or change:
- Access on the home network and beyond: authentication of the web app and of a phone app, HTTPS, what happens away from home.
- How fetches from the activity platform are scheduled.
- The final data location ([ADR 0002](0002-data-storage-location.md)).
