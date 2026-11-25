# 0006: Web app technology

- **Status:** Proposed
- **Date:** 2026-11-25
- **Related needs:** N-07, N-08, N-09, N-20
- **Related:** ADR 0007 (the API it calls), ADR 0003 (D-5), ADR 0002, Q-09, [POC definition](../poc/poc-definition.md), [Front end](../architecture/frontend.md), NFR-U1, NFR-U2, NFR-E2, NFR-P1, NFR-P5, NFR-C1, NFR-A1

> **TL;DR**
> - Proposed, not decided: the athlete chooses.
> - Recommendation: a single-page app in TypeScript, installable on the phone as a web app, calling the JSON API of [ADR 0007](0007-back-end-api.md) (1.1), written with React (2.1).
> - A phone app, if the POC succeeds, starts from the installable web app, then wraps the same code or reuses the API client.
> - Left open: access on the home network (HTTPS, which an installed web app needs), the final data location.

## Context

The POC promises a web app used from the athlete's phone browser ([POC definition](../poc/poc-definition.md)), served from the athlete's own computer over the home network ([ADR 0003](0003-poc-technical-choices.md), D-5). The athlete may want a phone app if the POC succeeds. [ADR 0007](0007-back-end-api.md) proposes a versioned JSON API for every client; [Front end](../architecture/frontend.md) lists the screens and the operations they need.

The forces:
- **A phone app may follow:** what is built for the web should carry over to it, or at least its API client and its screens' logic.
- **The core is Python** and stays the only place where coaching logic lives: the app formats, it never computes.
- **Phone first:** a chat, a "today" screen, a week view, the memory to inspect and edit (NFR-E2); daily use under a minute (NFR-U1).
- **Slow operations:** proposing a week can take minutes; the app shows progress by polling the job of ADR 0007.
- **One user, one maintainer working with AI agents:** the less code and tooling to keep up, the better; well-known tools help the agents and the reviews.
- **Privacy and cost:** nothing loads from or goes to a third party (NFR-P1, NFR-P5); no hosting cost beyond the cap (NFR-C1).

Two sub-decisions are independent and are decided separately: how screens are rendered (1), and, for a single-page app, which framework (2). The API itself is [ADR 0007](0007-back-end-api.md).

## Options considered

### 1. Rendering

1. **A single-page app in TypeScript over the JSON API**, built to static files served by the back end, installable on the phone through a web app manifest.
   - Pros: the same API as a future phone app, so the web app proves the contract; a typed API client generated from the OpenAPI document; the installed web app may be enough as a phone app; wrapping it in a native shell is possible later.
   - Cons: a second language, a build chain and a dependency tree to keep up; client state to test.
2. **Server-rendered HTML with htmx**, pages produced by the back end from the application layer, beside the JSON API.
   - Pros: one language, no build, no client state; the least code for the web app alone.
   - Cons: the web app does not use the API a phone app would use, so that contract is untested by a real client; a phone app would rebuild every screen; two outputs, HTML and JSON, to keep in step.
3. **A cross-platform app framework from the start (for example Flutter, or React Native with its web target)**, one codebase for the web and the phone.
   - Pros: the phone app comes with the web app.
   - Cons: native toolchains and store accounts for a POC that needs neither; their web output is heavier and less like a normal web page; a phone app is out of the POC.
4. **A Python UI framework that generates the front end (for example NiceGUI, Streamlit or Reflex).**
   - Pros: Python only; quick to start; each comes with its own test harness.
   - Cons: limited phone layout and fine control; tied to its own runtime model, not to the JSON API; no path to a phone app.
5. **A chat in an existing messaging app (a bot).**
   - Pros: nothing to build for the chat; notifications for free.
   - Cons: the data goes through a third party (NFR-P5); the week view and the memory do not fit a chat; the athlete chose a dedicated app (Q-09, resolved).

An installed web app (a real install, offline use) needs HTTPS, which depends on the access decision below; without it the phone gets a home-screen shortcut.

### 2. Single-page app framework

1. **React.**
   - Pros: the largest ecosystem and the most known by agents; React Native reuses the same skills, and the API client and screen logic, for a phone app.
   - Cons: more choices to make (routing, data fetching); larger bundles than Svelte.
2. **Vue.**
   - Pros: approachable, complete official tooling (router, state).
   - Cons: smaller ecosystem than React; no native path of its own beyond wrapping the web app.
3. **Svelte.**
   - Pros: the least code and the smallest bundles; simple to read.
   - Cons: the smallest ecosystem of the three; no mainstream native path beyond wrapping the web app.

Any of them can be wrapped in a native shell (for example Capacitor) to reach the app stores with the same code.

## Decision

None yet: this record is proposed for the athlete's decision.

The recommendation is **1.1, a single-page app in TypeScript over the JSON API, installable on the phone, with 2.1, React**. Since a phone app may follow, the web app should be the first real client of the API a phone app will use: it tests the contract now, and the installed web app may already be the phone app. React adds the widest choice of paths later: the installed web app, the same code wrapped in a native shell, or React Native reusing the API client and the screens' logic. The price is a second language and a build chain, kept small below.

## Consequences

If the recommendation is accepted:
- The front end lives in its own folder of the repository, with Node pinned by mise and a committed lockfile, like the Python tools. Its lint, type check and tests join the git hook and CI.
- A build tool, a router and a data-fetching library are chosen and pinned in a follow-up change; the API client and its types are generated from the OpenAPI document of ADR 0007, never written by hand.
- The built files are served by the back end, so nothing loads from outside the home network: no third-party CDN, fonts or analytics.
- The app shows text from the athlete and the model as text, never as HTML.
- Acceptance scenarios assert behaviour on the API (ADR 0007); the app has component tests and a few browser tests for the screens' scenarios; free text from a model is never asserted exactly.
- Slow operations show progress by polling the job, and resume when the screen is reopened.

Reversal cost (NFR-A1): the app depends only on the API contract. Moving to another framework, or to server-rendered pages (1.2), replaces the front-end folder and its tests; the back end does not change.

Still to decide, each in its own record or change:
- Access on the home network and beyond: authentication, HTTPS, and what happens away from home.
- The final data location ([ADR 0002](0002-data-storage-location.md)).
