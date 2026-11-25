# 0006: Web app technology

- **Status:** Proposed
- **Date:** 2026-11-25
- **Related needs:** N-07, N-08, N-09, N-20
- **Related:** ADR 0003 (D-5), ADR 0002, Q-09, [POC definition](../poc/poc-definition.md), [Front end](../architecture/frontend.md), NFR-U1, NFR-U2, NFR-E2, NFR-P1, NFR-P5, NFR-C1, NFR-A1

> **TL;DR**
> - Proposed, not decided: the athlete chooses.
> - Recommendation: pages rendered by the Python back end, made interactive with htmx (1.2), and HTML endpoints only until a second client needs JSON (2.3).
> - Left open: how the back end runs, access on the home network, the final data location.

## Context

The POC promises a web app used from the athlete's phone browser ([POC definition](../poc/poc-definition.md)), served from the athlete's own computer over the home network ([ADR 0003](0003-poc-technical-choices.md), D-5). Today the product is a set of Python commands; [Front end](../architecture/frontend.md) lists the screens and the operations the app needs, each matching a command that exists.

The forces:
- **One user, one maintainer working with AI agents:** the less code and tooling to keep up, the better; one language helps the agents and the reviews.
- **The core is Python** and stays the only place where coaching logic lives: the app formats, it never computes.
- **Phone first:** a chat, a "today" screen, a week view, the memory to inspect and edit (NFR-E2); daily use under a minute (NFR-U1).
- **Slow operations:** proposing a week calls the large model with reasoning and can take minutes; the app must show progress and not time out.
- **Privacy and cost:** no third-party hosting of the data, nothing sent beyond what the back end already sends (NFR-P1, NFR-P5), no running cost (NFR-C1).
- **Testability:** acceptance scenarios must drive the app through a public entry point and assert observable outcomes, like the commands today.

Two sub-decisions are independent and are decided separately: how screens are rendered (1), and the style of the API between screens and back end (2). How the back end runs and is reached on the home network are decided elsewhere (see Consequences).

## Options considered

### 1. Rendering

1. **Plain server-rendered HTML: forms and full page loads, no JavaScript.**
   - Pros: the simplest possible stack; nothing on the client to test; works in any browser.
   - Cons: each message to the coach reloads the page, so the chat feels clunky; progress of a slow operation needs a page that refreshes itself.
2. **Server-rendered HTML made interactive with htmx.** The back end returns pages and HTML fragments; htmx, a small library driven by HTML attributes, swaps them in.
   - Pros: one language and one codebase; no JavaScript build, no client state; templates are easy for agents to read and change; functional tests drive HTTP and assert the HTML the server returns; a chat without reloads, and progress through polling or server-sent events.
   - Cons: rich client-side interactions (drag and drop, offline use) are awkward; HTML templates mix markup and data formatting; the swaps themselves happen in the browser, so checking them needs a browser test (kept rare by treating the server's HTML as the contract).
3. **A single-page app in a JavaScript framework (for example React, Vue or Svelte) over a JSON API.**
   - Pros: rich and fluid interfaces; a clean JSON API reusable by other clients; large ecosystem.
   - Cons: a second language, a build chain and a dependency tree to keep up; client state to test; more code for a single user's simple screens.
4. **A Python UI framework that generates the front end (for example NiceGUI, Streamlit or Reflex).**
   - Pros: Python only; quick to start; each comes with its own test harness.
   - Cons: layout on a phone and fine control are limited; each framework has its own runtime model (reruns, websockets) that the screens and their tests are coupled to; one more framework that could be abandoned.
5. **A chat in an existing messaging app (a bot), no web app.**
   - Pros: nothing to build for the chat; notifications for free.
   - Cons: the data goes through a third party (NFR-P5); the week view and the memory do not fit a chat; the athlete chose a dedicated app (Q-09, resolved).

Options 1 and 2 can add a home-screen icon through a web app manifest. A real install, and any offline use, need HTTPS, which depends on the access decision below.

### 2. API style

1. **HTML over the wire:** endpoints return pages and fragments for the app; the same operations keep their command line entry points.
2. **A JSON API** for every operation, which the screens call; the commands could call it too.
3. **HTML now, JSON on a trigger:** the same as 2.1 today, plus a rule: JSON endpoints are added for an operation when a second client (another app, a script) needs it. The typed records already serialize to JSON, as `mycoach-load --json` shows.

## Decision

None yet: this record is proposed for the athlete's decision.

The recommendation is **1.2, server-rendered HTML with htmx, with 2.3: HTML endpoints now, JSON added when a second client needs it**. Over plain pages (1.1), htmx earns its place with the chat and the progress of slow operations, for one small library and no build. It keeps one language, no build chain and no client state for a single user's phone screens, lets the functional tests drive the app over HTTP like the commands today, and leaves a JSON API open for later without paying for it now. The typed records the commands already build become the data of the templates.

## Consequences

If the recommendation is accepted:
- A web entry point is added beside `mycoach.cli`, calling the same domain modules and stores; the import contract "Only the entry point wires the application" is extended to it.
- A Python web framework and a template engine are chosen and pinned in a follow-up change.
- htmx is vendored in the repository, not loaded from a third-party CDN, so nothing loads from outside the home network. Its version is recorded beside it and it is updated like any pinned tool; its licence (BSD Zero Clause) suits a public repository.
- Athlete text and model output are rendered into HTML: the template engine escapes by default and model output is never marked safe. Endpoints that change data are protected against cross-site requests.
- Slow operations (proposing a week) run in the background with progress shown to the athlete, which needs a long-running back end, as [Deployment](../architecture/deployment.md) plans; how it runs is still to decide.
- Acceptance scenarios for screens drive HTTP and assert the HTML outcome; free text from a model is never asserted exactly.

Reversal cost (NFR-A1): the domain modules and the stores do not depend on the rendering choice, and the typed records are the boundary. Moving to a single-page app (1.3) later replaces the web entry point and the templates only; the screen acceptance tests, which assert HTML, are rewritten against the JSON API; adding JSON is a second serializer over the same records.

Still to decide, each in its own record or change:
- How the back end runs on the athlete's computer (a long-running process or not) and how fetches from the activity platform are scheduled.
- Access on the home network: authentication, HTTPS, and what happens away from home.
- The final data location ([ADR 0002](0002-data-storage-location.md)).
