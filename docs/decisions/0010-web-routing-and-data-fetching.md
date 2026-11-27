# 0010: Web app routing and data fetching

- **Status:** Accepted
- **Date:** 2026-11-27, accepted 2026-11-27
- **Related needs:** N-07, N-08, N-09, N-20
- **Related:** ADR 0006 (web app, which leaves these two choices to a follow-up), ADR 0004 (front-end toolchain, F7: openapi-fetch), ADR 0007 (the API and its jobs), [Front end](../architecture/frontend.md), NFR-U1, NFR-A1

> **TL;DR**
> - Two independent choices before the first screen: how the app moves between its five screens (R), and how screens read the API, poll its jobs and send writes (D).
> - Decided: R2, React Router in declarative mode, and D2, TanStack Query bound to the typed client by openapi-react-query.
> - Why: the best known pair for a React app, so agents and reviewers know it; job polling, retries and "resume when the screen is reopened" come from TanStack Query instead of hand-written hooks; the typed client of ADR 0004 is kept, nothing is generated.

## Context

The web app has five screens: Today, Chat, Week, Memory and Recorded facts ([Front end](../architecture/frontend.md)). Each reads the API, and three of them run slow operations as jobs: proposing next week, fetching activities and sending a message. The app polls a job until it succeeds or fails, and finds it again with `.../latest` when the screen is reopened (ADR 0007). Writes are safe to send twice, and an error comes as a `Problem` with a `kind` the app acts on.

The forces:
- **Daily use under a minute (NFR-U1):** opening the app shows what is due at once; going back to a screen should not wait for data already read.
- **Jobs:** polling at an interval, stopping when the job ends, and resuming after a reload, on three screens.
- **Phone later (ADR 0006, ADR 0009):** a screen's address should survive a reload and the browser's back button, and the non-UI logic should carry over to a phone app.
- **The typed client is decided:** openapi-fetch over the types generated from the OpenAPI document (ADR 0004, F7). Whatever is chosen here must keep calls typed by the contract.
- **One maintainer with agents, a timeboxed POC:** few dependencies, well-known tools, little code to keep up.

The API serves the app's entry page for every screen path outside `/api` (Built), so any client-side router works on a reload.

## Options considered

### R. Moving between screens

| Option | Pros | Cons |
| --- | --- | --- |
| R1. No router: the root component switches screens from its own state | No dependency | No address per screen: a reload returns to Today, the back button leaves the app; deep links (a week, a memory proposal) impossible; rewritten as soon as a second level appears |
| **R2. React Router, declarative mode** (`BrowserRouter`, `Routes`) | The most used React router, the best known by agents; nested routes and links; its data and framework modes are not needed and stay unused; React Native has its own navigation, but the screens' paths and logic carry over | Its data loaders overlap with D if used: they stay unused; route parameters typed by hand (a few) |
| R3. TanStack Router | Fully typed routes and search parameters; built to pair with TanStack Query | Less known than R2; heavier setup (route tree, optional code generation by a Vite plugin) for five screens |
| R4. wouter | Tiny (a few kB), hooks API close to React Router | Smaller community; fewer features if the app grows |

### D. Reading the API, polling jobs, sending writes

| Option | Pros | Cons |
| --- | --- | --- |
| D1. Hand-written hooks over openapi-fetch (`useEffect`, `useState`) | No dependency | Loading, error, cancellation, retry, polling, cache between screens and refresh after a write written and tested by hand, on every screen; the usual source of race conditions in React |
| **D2. TanStack Query, bound to openapi-fetch by openapi-react-query** | The most used data-fetching library for React; polling with `refetchInterval` that stops when a job ends; a cache so a screen opened again shows its data at once and refreshes it; writes (`useMutation`) that refresh the reads they affect; retries and focus refresh configurable; openapi-react-query (same authors as openapi-fetch) gives `useQuery` and `useMutation` typed by the contract, nothing generated; the same library exists for React Native | Two dependencies; its options (stale time, retries) need sensible defaults, set once |
| D3. SWR | Small; polling with `refreshInterval`; cache | No typed binding to openapi-fetch (wrappers by hand); writes and refreshing after them less complete than D2 |
| D4. React Router data loaders (with R2 in data mode) | One library for both choices | Loaders run on navigation, not on an interval: job polling still needs D1 or D2; ties fetching to the router |

## Decision

Accepted by the athlete on 2026-11-27, as recommended: **R2, React Router in declarative mode, and D2, TanStack Query with openapi-react-query.**

R2 gives each screen an address that survives a reload and the back button, with the router agents know best; its data mode is left unused so that fetching stays in one place. D2 covers what three screens need for jobs (polling that stops, resuming after a reload) and what every screen needs for daily use (data shown at once when a screen is reopened, refreshed after a write), without hand-written state; openapi-react-query keeps every call typed by the contract of ADR 0007, through the client already chosen in ADR 0004.

R3 is the alternative if typed routes matter more than familiarity; D1 if no dependency is wanted, at the cost of writing and testing that state on every screen.

## Consequences

- Dependencies added with the first screen: `react-router`, `@tanstack/react-query`, `openapi-react-query`, pinned and installed from the lockfile like the others.
- One query client for the app, with its defaults (stale time, retries, no retry on a `Problem` the athlete must act on) set in one module and tested.
- Each job screen polls its job until it succeeds or fails, and reads `.../latest` when it opens, so a reload resumes it.
- Component tests render a screen inside the router and the query client, against the simulated API (Mock Service Worker).
- [Front end](../architecture/frontend.md) drops this item from "Left to decide" and lists the screens' paths as they are built.

Reversal cost (NFR-A1): the router touches the root component and the links; the data library touches every screen's reads and writes, but not the typed client or the API. Changing either replaces front-end code only.
