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

### Recorded examples, not written ones
**Condensed:** Test data from external sources (activity-source responses, FIT/GPX files) is captured from real calls, then anonymised. It is never invented by hand and never contains personal data.

Anonymisation removes or shifts GPS traces, dates, device identifiers and account data. A capture-and-scrub script is the only way data enters the test fixtures.

### No live external calls in the test suite
**Condensed:** The test suite never calls the live activity platform or a paid model. It uses recorded examples and a local or stub model adapter for deterministic scenarios.

### Model evaluation harness
**Condensed:** `@evaluated` scenarios run in a separate evaluation harness that scores outputs against explicit criteria. It is run on prompt, knowledge or model changes and is used to compare models.

Results are kept (scores, model, date) so a regression or an improvement is visible.
