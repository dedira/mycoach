# Tests

> **TL;DR**
> - Unit tests for pure logic (metrics, rules). Functional tests for behaviour, driven by the acceptance criteria.
> - External data is **recorded, not hand-written**, and anonymised before entering the repository.
> - Model quality is measured by an evaluation harness, separate from pass/fail tests.

### Unit tests for pure logic only
**Condensed:** Unit tests cover pure logic: metrics engine, guardrails, scheduling, normalisation. Wiring and I/O are covered by functional tests.

The metrics engine and the guardrails are where a bug harms the athlete silently, so they get the densest coverage, including edge cases (missing HR, zero duration, multi-sport days).

### Functional tests follow the acceptance criteria
**Condensed:** Functional tests execute the `acceptance/` scenarios through the product's public entry points. See [acceptance.md](acceptance.md).

pytest-bdd binds every scenario of `acceptance/` to a test. Only `@poc` and `@active` scenarios tagged `@deterministic` run. Step definitions live in `tests/functional/steps/`, one module per feature file (a module that would grow too fat is split by entry point, such as `activity_source_daily_view.py` for the scenarios run from the daily view), and external services are replaced at their real address by simulated endpoints that answer with recorded payloads. The language model is replayed at the HTTP transport: a recorded response is returned only for a request identical to the recorded one, so a change of prompt, schema or model fails until the answers are recorded again. A scenario with a step that has no definition yet is reported as an expected failure, "not built yet", so `mise run test:functional` always lists the behaviour still to build. Each step module declares the `AC-xxx` it fully builds in `BUILT_SCENARIOS`: a built scenario that meets a step without a definition, for instance after a wording change, fails instead. Every step module is loaded automatically by the root `conftest.py`. The product's entry point is its API: a scenario drives it through `tests/functional/product.py`, which builds the application in the test's process (so the simulated services and the frozen day apply to it), calls its routes and polls a job until it ends, as the web app does; a scenario about what the athlete sees runs in the browser on top of it.

### Web app tests against a simulated API
**Condensed:** Web app tests render components against a simulated API answering with the contract's records; they never reach a real server.

Vitest runs them with React Testing Library in jsdom. Mock Service Worker answers the requests a test declares, with records typed from the OpenAPI document, and fails on any other request. These tests check what a screen shows and sends; the acceptance scenarios about the app run in a browser, below.

### Acceptance scenarios of the web app run in a browser
**Condensed:** An acceptance scenario about what the athlete does in the web app drives a headless browser on the built app, served by the real API in the test's process.

pytest-playwright opens Chromium on the daily view that `tests/functional/daily_view.py` serves from `web/dist` on a free local port ([ADR 0012](../decisions/0012-web-acceptance-scenarios.md)). The services the scenario replaces at their real address are replaced for the API too, since it runs in the same process, and every setting naming the athlete's private files points at a missing file. Steps wait for what the view shows, never for a fixed time. `mise run test:functional` builds the app first; `mise run install` downloads the browser.

### Recorded examples, not written ones
**Condensed:** Test data from external sources (activity-source responses, FIT/GPX files) is captured from real calls, then anonymised. It is never invented by hand and never contains personal data.

Anonymisation removes or shifts GPS traces, dates, device identifiers and account data. A capture-and-scrub script is the only way data enters the test fixtures.

### No live external calls in the test suite
**Condensed:** The test suite never calls the live activity platform or a paid model. It uses recorded examples and a local or stub model adapter for deterministic scenarios.

### Model evaluation harness
**Condensed:** `@evaluated` scenarios run in a separate evaluation harness that scores outputs against explicit criteria. It is run on prompt, knowledge or model changes and is used to compare models.

Results are kept (scores, model, date) so a regression or an improvement is visible.
