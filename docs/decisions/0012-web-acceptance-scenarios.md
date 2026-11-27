# 0012: Running the acceptance scenarios of the web app in a browser

- **Status:** Accepted
- **Date:** 2026-11-27
- **Related needs:** N-06
- **Related:** ADR 0004 (pytest-bdd, respx, time-machine), ADR 0006 (the web app), ADR 0007 (the API that serves it)

> **TL;DR**
> - An acceptance scenario about what the athlete does in the web app runs in a real browser: pytest-playwright drives a headless Chromium on the daily view, served by the real API from the built app.
> - It stays a pytest-bdd scenario like the others, so the list of scenarios not built yet still covers it, and the services the scenario replaces at their real address (respx) are replaced for the API too, since the server runs in the test's process.
> - Cost: a Chromium download at install, its system libraries in CI, and a web build before the functional tests.

## Context

Every `@poc` scenario is executed by a functional test that drives the product through its public entry points (AGENTS.md). Until now those entry points were the commands and the API. The daily view now has its own behaviour, starting with the Fetch latest activities button: its entry point is the browser. The component tests of the web app (Vitest, ADR 0004) render it against a simulated API, so they cannot show that the app, the API and the store work together.

## Options considered

1. **Playwright through pytest (pytest-playwright).** The test starts the API in its own process, serving the built app, and a headless browser opens the daily view. Pros: the scenario stays in pytest-bdd with the others, reuses their steps and fixtures (the simulated activity source, the data directory, the frozen day), and the conftest still reports scenarios not built yet. Playwright waits for what the athlete sees, without fixed sleeps. Cons: a browser to download, and the app must be built first.
2. **The scenario at the API level.** No new tool. Cons: the button, what it says and when it can be pressed are not covered by any functional test, only by component tests against a simulated API.
3. **Vitest in browser mode.** Stays in the TypeScript toolchain. Cons: outside pytest-bdd, so the scenario list and its "not built yet" report would not see it, and the API would still be simulated.
4. **Selenium or Cypress.** Selenium needs explicit waits and a driver matching the browser; Cypress runs in Node only, outside pytest.

## Decision

Option 1, chosen by the athlete on 2026-11-27.

- `pytest-playwright` is a development dependency, pinned in `pdm.lock`. `mise run install` downloads its Chromium; CI also installs the browser's system libraries.
- `tests/functional/daily_view.py` serves the API with the built app from `web/dist` on a free local port for the length of a scenario. `mise run test:functional` builds the app first.
- The scenario's steps live with the other steps of its feature in `tests/functional/steps/`. They point every setting naming the athlete's private files at a missing file, so a scenario never reads the real ones.

## Consequences

- A scenario about the web app reads like the others and fails when the app, the API or the store disagree.
- The functional tests take a few seconds more and need the browser installed: a missing browser fails them with Playwright's own message, which names the install command.
- The browser's clock is the real one; only the server's day is frozen. A scenario that depends on the day the app shows would need the browser's clock set too.
