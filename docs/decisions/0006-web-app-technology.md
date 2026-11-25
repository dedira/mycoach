# 0006: Web app technology

- **Status:** Proposed
- **Date:** 2026-11-26
- **Related needs:** N-07, N-08, N-09, N-20; NFR-U1, NFR-U2, NFR-P1, NFR-P5, NFR-C1, NFR-A1

## Context

The POC promises a web app used from the athlete's phone browser ([POC definition](../poc/poc-definition.md)), served from the athlete's own computer over the home network ([ADR 0003](0003-poc-technical-choices.md), D-5). Today the product is a set of Python commands; [Front end](../architecture/frontend.md) lists the screens and the operations the app needs, each matching a command that exists.

The forces:
- **One user, one maintainer working with AI agents:** the less code and tooling to keep up, the better; one language helps the agents and the reviews.
- **The core is Python** and stays the only place where coaching logic lives: the app formats, it never computes.
- **Phone first:** a chat, a "today" screen, a week view, the memory; daily use under a minute (NFR-U1).
- **Slow operations:** proposing a week takes one to two minutes; the app must show progress and not time out.
- **Privacy and cost:** no third-party hosting of the data, nothing sent beyond what the back end already sends (NFR-P1, NFR-P5), no running cost (NFR-C1).
- **Testability:** acceptance scenarios must drive the app through a public entry point and assert observable outcomes, like the commands today.

Two sub-decisions are independent and are taken apart: how screens are rendered (1), and the style of the API between screens and back end (2). How the back end runs and is reached on the home network are decided elsewhere (see Consequences).

## Options considered

### 1. Rendering

1. **Server-rendered HTML from the Python back end, made interactive with htmx.** The back end returns pages and HTML fragments; htmx swaps them in; an installable web app manifest gives a phone icon.
   - Pros: one language and one codebase; no JavaScript build, no client state; templates are easy for agents to read and change; functional tests drive HTTP and assert HTML; slow operations fit polling or server-sent events.
   - Cons: rich client-side interactions (drag and drop, offline use) are awkward; HTML templates mix markup and data formatting.
2. **A single-page app in a JavaScript framework (for example React, Vue or Svelte) over a JSON API.**
   - Pros: rich and fluid interfaces; a clean JSON API reusable by other clients; large ecosystem.
   - Cons: a second language, a build chain and a dependency tree to keep up; client state to test; more code for a single user's simple screens.
3. **A Python UI framework that generates the front end (for example NiceGUI, Streamlit or Reflex).**
   - Pros: Python only; quick to start.
   - Cons: layout on a phone and fine control are limited; each framework has its own runtime model (reruns, websockets) to learn and test; one more framework that could be abandoned; acceptance tests through a browser only.
4. **A chat in an existing messaging app (a bot), no web app.**
   - Pros: nothing to build for the chat; notifications for free.
   - Cons: the data goes through a third party (NFR-P5); the week view and the memory do not fit a chat; the athlete chose a dedicated app (Q-09, resolved).

### 2. API style

1. **HTML over the wire:** endpoints return pages and fragments for the app; the same operations keep their command line entry points.
2. **A JSON API** for every operation, which the screens call; the commands could call it too.
3. **Both:** HTML endpoints for the app, plus JSON for the operations another client will need, added when one does.

## Decision

None yet: this record is proposed for the athlete's decision.

The recommendation is **1.1, server-rendered HTML with htmx, with 2.3: HTML endpoints first, JSON added only when another client needs it**. It keeps one language, no build chain and no client state for a single user's phone screens, lets the functional tests drive the app over HTTP like the commands today, and leaves a JSON API open for later without paying for it now. The typed records the commands already build become the data of the templates.

## Consequences

If the recommendation is accepted:
- A web entry point is added beside `mycoach.cli`, calling the same domain modules and stores; the import contract "Only the entry point wires the application" is extended to it.
- A Python web framework and a template engine are chosen and pinned in a follow-up change, with htmx served from the repository, not from a third-party CDN, so nothing loads from outside the home network.
- Slow operations (proposing a week) run in the background with progress shown to the athlete.
- Acceptance scenarios for screens drive HTTP and assert the HTML outcome; free text from a model is never asserted exactly.

Still to decide, each in its own record or change:
- How the back end runs on the athlete's computer (a long-running process or not) and how fetches are scheduled.
- Access on the home network: authentication, and what happens away from home.
- The final data location ([ADR 0002](0002-data-storage-location.md)).
