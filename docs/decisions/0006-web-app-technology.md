# 0006: Web app technology

- **Status:** Accepted
- **Date:** 2026-11-25, accepted 2026-11-26
- **Related needs:** N-07, N-08, N-09, N-20
- **Related:** ADR 0007 (the API it calls), ADR 0003 (D-5), ADR 0004, ADR 0002, Q-09, H-5, [POC definition](../poc/poc-definition.md), [Front end](../architecture/frontend.md), NFR-U1, NFR-U2, NFR-E2, NFR-P1, NFR-P5, NFR-C1, NFR-A1

> **TL;DR**
> - Decided: a single-page app in TypeScript, installable on the phone as a web app, calling the JSON API of [ADR 0007](0007-back-end-api.md) (1.1), written with React (2.1).
> - Chosen because the athlete expects a phone app if the POC succeeds: the web app is the first client of the API it will use.
> - The price, accepted: a second language, a second toolchain and about 2 to 3 more days of build than server-rendered pages, taken from a POC timebox where most behaviours are still to build.
> - Left open, and blocking the first use from the phone: access on the home network (authentication, HTTPS). The Node toolchain is decided in ADR 0004 (2026-11-26); the final data location is open.

## Context

The POC promises a web app used from the athlete's phone browser ([POC definition](../poc/poc-definition.md)), served from the athlete's own computer over the home network ([ADR 0003](0003-poc-technical-choices.md), D-5). The athlete expects a phone app if the POC succeeds. [ADR 0007](0007-back-end-api.md) decides a versioned JSON API for every client; [Front end](../architecture/frontend.md) lists the screens and the operations they need.

The forces:
- **A timeboxed, throw-away-friendly POC:** 2 to 3 weeks of build from 2026-11-20, a native app out of scope ([POC definition](../poc/poc-definition.md)), and choices that do not bind the final product (ADR 0003). Work done for the phone app is lost if the POC stops.
- **Most of the POC behaviour is still to build:** on 2026-11-26, 23 of the 63 `@poc @deterministic` scenarios run as functional tests, and the evaluation harness for the 7 `@poc @evaluated` ones does not exist yet. Onboarding, replanning (from a message and during the week), the brief, the weekly review and part of the safety rules are not built, and they carry hypotheses H-1 to H-3, which decide go or stop. The web app carries H-5 (daily use under a minute).
- **A phone app is expected if the POC succeeds:** what is built for the web should carry over to it, or at least its API client and its screens' logic.
- **The core is Python** and stays the only place where coaching logic lives: the app formats, it never computes.
- **Phone first:** a chat, a "today" screen, a week view, the memory to inspect and edit (NFR-E2); daily use under a minute (NFR-U1).
- **Slow operations:** proposing a week calls the reasoning model and may take minutes; it is a job and the app shows progress by polling it (ADR 0007).
- **One user, one maintainer working with AI agents:** the less code and tooling to keep up, the better; well-known tools help the agents and the reviews.
- **Privacy and cost:** nothing loads from or goes to a third party (NFR-P1, NFR-P5); no hosting cost beyond the cap (NFR-C1).

Two sub-decisions are independent and are decided separately: how screens are rendered (1), and, for a single-page app, which framework (2). The API itself is [ADR 0007](0007-back-end-api.md).

## Options considered

### 1. Rendering

1. **A single-page app in TypeScript over the JSON API**, built to static files served by the back end, installable on the phone through a web app manifest.
   - Pros: the same API as a future phone app, used by a real screen from day one; a typed API client generated from the OpenAPI document; the installed web app may be enough as a phone app; wrapping it in a native shell is possible later.
   - Cons: a second language, a Node toolchain, a second lockfile, a build, lint, type check and tests to keep up and to add to the git hook and CI; client state to test; a router and a data-fetching library still to choose; about 2 to 3 more days of build than 1.2 (rough estimate, to check against the first screen). Installation on Android needs HTTPS (see below), so its main advantage waits for the access decision.
2. **Server-rendered HTML with htmx**, pages produced by the back end from the application layer of ADR 0007 (3.3).
   - Pros: one language; no Node toolchain, no second lockfile, no generated client, no client state; the least code for the web app alone. The application layer keeps one place per operation, so a JSON API for a later phone app costs only its own entry point.
   - Cons: a phone app would rebuild every screen. If the JSON API is built now beside the pages, two outputs, HTML and JSON, must be kept in step and the JSON one has no screen using it; if it waits for a second client, the acceptance scenarios behind a screen assert on HTML pages or on the application layer, and that entry point must be decided.
3. **A cross-platform app framework from the start (for example Flutter, or React Native with its web target)**, one codebase for the web and the phone.
   - Pros: the phone app comes with the web app.
   - Cons: a third way of building screens to learn for a POC that needs only the web; Flutter's web output draws on a canvas and behaves less like a normal page (text selection, accessibility, browser features), React Native's web target renders to the DOM but limits the web libraries usable; native toolchains come with the phone build, out of the POC.
4. **A Python UI framework that generates the front end (for example NiceGUI, Streamlit or Reflex).**
   - Pros: Python only; quick to start; NiceGUI and Streamlit ship their own test helpers.
   - Cons: limited phone layout and fine control; each is tied to its own runtime model (server-held state over a websocket), not to the JSON API; no path to a phone app.
5. **A chat in an existing messaging app (a bot).**
   - Pros: nothing to build for the chat; notifications for free.
   - Cons: the data goes through a third party (NFR-P5); the week view and the memory do not fit a chat; the athlete chose a dedicated app (Q-09, resolved).

Installing a web app behaves differently per platform. Chrome on Android installs a web app only from a secure origin: HTTPS, or `localhost` on the same device, which the phone is not. Safari on iOS adds a home-screen icon from any page. On both, offline use needs a service worker, which only runs from a secure origin. Both therefore depend on the access decision below.

### 2. Single-page app framework

1. **React.**
   - Pros: the largest ecosystem and the most known by agents; React Native reuses the same skills, and the API client and non-UI logic, for a phone app.
   - Cons: more choices to make (routing, data fetching); larger bundles than Preact or Svelte.
2. **Preact.**
   - Pros: the React API in a much smaller bundle.
   - Cons: some React libraries need its compatibility layer; React Native skills carry over, its code less directly.
3. **Vue.**
   - Pros: approachable, complete official tooling (router, state).
   - Cons: smaller ecosystem than React; its native paths (for example NativeScript) are community projects, far less used than React Native.
4. **Svelte.**
   - Pros: the least code and the smallest bundles; simple to read.
   - Cons: the smallest ecosystem of these; same as Vue for native paths.

Any of them can be wrapped in a native shell (for example Capacitor) to reach the app stores with the same code; a thin wrapper around a web app risks rejection by Apple's review for minimum functionality, so a store app would need native features of its own.

### Build cost against the timebox

Only the difference between 1.1 and 1.2 is estimated, about 2 to 3 days. The five screens themselves, common to both, are not estimated yet: the first screen built gives the measure. With the back end of ADR 0007, about 4.5 to 5.5 days, the web app takes a large part of what is left of the timebox, beside the scenarios still to build.

## Decision

Accepted by the athlete on 2026-11-26: **1.1, a single-page app in TypeScript over the JSON API, installable on the phone, with 2.1, React**. Since a phone app is expected if the POC succeeds, the web app should be the first real client of the API a phone app will use: a screen exercises the contract now, and the installed web app may already be the phone app. React leaves the widest choice of paths later: the installed web app, the same code wrapped in a native shell, or React Native reusing the API client and the non-UI logic.

This goes against one force of the POC, "work done for the phone app is lost if the POC stops". It is accepted because the athlete expects a phone app if the POC succeeds. Server-rendered pages (1.2) were the alternative if the timebox came first: the days they save would have gone to the scenarios that decide go or stop (H-1 to H-3), which keeps their priority over screens that do not serve them.

## Consequences

- The front end lives in its own folder of the repository. Its toolchain (Node version pinned by mise, package manager and committed lockfile, build tool, lint, type check, tests) is decided in [ADR 0004](0004-development-tooling.md) (front-end toolchain, accepted 2026-11-26), and joins the git hook and CI.
- AGENTS.md and docs/practices are updated for TypeScript in the same change, including the doc-comment convention that replaces Google docstrings there.
- A router and a data-fetching library are chosen in a follow-up change ([ADR 0010](0010-web-routing-and-data-fetching.md), accepted 2026-11-27: React Router and TanStack Query); the API client and its types are generated from the OpenAPI document of ADR 0007, never written by hand.
- The built files are served by the back end (ADR 0007), so nothing loads from outside the home network: no third-party CDN, fonts or analytics.
- The app shows text from the athlete and the model as text, never as HTML, so nothing they write can inject markup; the rule goes to docs/practices with the TypeScript conventions.
- Acceptance scenarios behind a screen assert behaviour on the API (ADR 0007); free text from a model is never asserted exactly. The test levels of the app itself (component and browser tests) are chosen with the toolchain in ADR 0004.
- Slow operations show progress by polling the job, and resume when the screen is reopened.
- The screens need operations that no command offers yet (fetching activities from the app, accepting or declining a new version of the week, onboarding); [ADR 0007](0007-back-end-api.md) and [Front end](../architecture/frontend.md) list them.

Reversal cost (NFR-A1): the app depends only on the API contract. Moving to another framework, or to server-rendered pages (1.2), replaces the front-end folder and its tests; the back end does not change.

Still to decide, each in its own record or change:
- Access on the home network and beyond: authentication, HTTPS, and what happens away from home. It blocks the first use from the phone and the installation on Android. Deferred until after the POC ([ADR 0009](0009-phone-access.md)): during the POC the app is used in the browser of the athlete's computer.
- The router and the data-fetching library: decided in [ADR 0010](0010-web-routing-and-data-fetching.md) (2026-11-27).
- The final data location ([ADR 0002](0002-data-storage-location.md)).
