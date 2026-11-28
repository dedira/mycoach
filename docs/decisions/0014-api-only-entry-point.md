# 0014: The API, serving the web app, is the only entry point

- **Status:** Accepted
- **Date:** 2026-11-28
- **Related needs:** N-06, N-07, N-08, N-20
- **Related:** ADR 0007 (the API and the commands over one application layer), ADR 0006 (the web app), ADR 0012 (web scenarios in a browser), ADR 0013 (checks before push)

> **TL;DR**
> - The seven commands (`mycoach-fetch`, `-say`, `-open`, `-plan`, `-memory`, `-facts`, `-load`) are removed. The product is one server, the API, which also serves the web app, in one Compose service started by `mise run start` and stopped by `mise run stop`.
> - Every acceptance scenario drives the product through the API, in the test's process; a scenario about what the athlete sees runs in a browser on top of it.
> - Kept by moving it to the API: a fetch of any window of days (`since`, `until`) and the count of missing measurements. Lost until it is built again: downloading the original FIT files (AC-704, draft).

## Context

ADR 0007 put an application layer under two entry points: the commands, run with mise in a terminal, and the API the web app calls. Since then the daily view covers the daily use on the computer (fetch, chat, debrief, week, memory, recorded facts), and the athlete uses it rather than the commands. Keeping both costs twice: every operation is wired and tested twice, the Compose file holds eight services, the functional tests drive the commands while the athlete uses the API, and two entry points need contracts to stay apart.

## Options considered

1. **Remove the commands; the API, serving the web app, is the only entry point.** Pros: one way in, one set of scenarios on the path the athlete uses, one Compose service, less code. Cons: what only a command did must move to the API or be lost; a terminal user goes through `curl` or the docs page.
2. **Keep the commands next to the API.** Cons: the double cost above, for a single user who no longer runs them.
3. **Keep a few commands, such as the fetch of a long window.** Cons: the same double wiring for those, and two entry points still to keep apart, for operations the API can take.

On how to serve the app: one service where the API serves the built app (the state since ADR 0007), or a static web server in a second service in front of the API. One service needs no proxy and no cross-origin setup; a second one gains nothing for one user on one computer.

## Decision

Option 1 and one service, chosen by the athlete on 2026-11-28.

- `src/mycoach/cli/` and its console scripts are removed; `mycoach-api` stays, and is the image's entry point.
- `compose.yaml` holds one service, `app`. `mise run start` builds the image (the API and the web app, in a Node stage) and starts it in the background, removing the containers of the former services; `mise run stop` stops it.
- `POST /fetches` takes an optional `since` and `until`, so a whole season can be fetched; its answer counts the activities that came without each measurement (`missing`), as the fetch command printed them.
- A key refused by the activity source is an `upstream` problem whose detail names the source and the failed step, so the daily view says it (AC-703, AC-708).
- The functional tests drive the API through `tests/functional/product.py`. The import contracts keep one entry point: nothing imports `mycoach.api`, and only it reaches the application layer.

## Consequences

- One path to test and to document; the README describes the daily view and the API routes.
- Downloading the original FIT files (AC-704, draft) has no entry point: the adapter and the store keep the code and its tests, for when the fallback path is built.
- The athlete's routine changes: `mise run start` instead of the former tasks; `mise run fetch -- --since ...` becomes a `curl` to `POST /fetches`, one line in the README.
- A script that needs an operation the daily view does not offer, such as the load, calls the API while the server runs.
