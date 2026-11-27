# Code

> **TL;DR**
> - Simple, typed, explicit code. Nothing untyped crosses a boundary, especially data
>   from external sources and output from models.
> - Missing data is flagged, never masked. Business thresholds come from sourced rules.
> - The separation of concerns is enforced by automated architecture contracts.

### SOLID, KISS, DRY
**Condensed:** SOLID, KISS, DRY, no premature abstraction.

### Extract, do not accrete
**Condensed:** A feature never grows an already fat module. The new responsibility is extracted in the same change, with no "refactor later".

### Business thresholds are sourced rules, not literals
**Condensed:** No magic value. A coaching threshold lives as a rule in `knowledge/rules/` linked to its knowledge card. Any other surprising literal becomes a named constant with a docstring.

A load-increase limit or a recovery delay is a coaching decision backed by evidence. It must be visible, sourced and adjustable without touching code.

### Named constants for business values
**Condensed:** No inline business literal (sport, zone, session priority, status). Define an enumeration once and reference it everywhere.

### Docstrings only
**Condensed:** Docstrings (Google convention in Python, TSDoc in TypeScript) only, never inline comments, in every file type including YAML, TOML and shell. Only functional pragmas are allowed.

In the web app, ESLint requires a TSDoc comment on every function, component, class and method (`eslint-plugin-jsdoc`) and refuses a comment on the same line as code (`no-inline-comments`). A module opens with a TSDoc block saying what it holds, like a Python module docstring.

### No planning references in code
**Condensed:** No need, hypothesis or decision-record ID in code or docstrings. Traceability lives in commits and pull requests. Exception: functional tests name the `AC-xxx` they verify.

### No masking fallback
**Condensed:** Never chain fallbacks that hide missing data. Read the canonical value and flag the gap explicitly.

This rule is also a product safety requirement (NFR-S4): the coach must never invent a heart rate, a pace or an injury status.

### Named booleans, typed records
**Condensed:** Named boolean conditions, typed records over primitive dicts and tuples, no positional tuple indexing.

### Nothing untyped at a boundary
**Condensed:** Every boundary input is validated into a typed model: activity source responses, imported files, stored data and **every model output**.

The unofficial Garmin client returns loosely structured data. A model can return malformed or invented fields. Both are validated against a schema before anything else touches them, and a validation failure is an explicit error.

### Reuse before writing
**Condensed:** Search for an existing helper or established library first, and name it in the pull request when you extend one.

### Architecture contracts are enforced
**Condensed:** Import rules derived from [responsibilities.md](../architecture/responsibilities.md) are checked automatically. A violation means the code is in the wrong place.

Initial contracts:
- The deterministic core (metrics, rules, scheduler, domain models) imports no activity source, no model provider and no web framework.
- Activity sources do not import each other and expose only normalised domain models.
- Model-powered capabilities never write to the store directly. They return proposals that go through the guardrails.
- Runtime code never imports test resources.

### The web app formats, the API decides
**Condensed:** The web app formats what the API returns and never computes coaching. It shows text from the athlete or a model as text, never as HTML.

Coaching logic lives once, in the Python core, so a phone app later gets the same behaviour from the same API. Text written by the athlete or by a model may contain anything: rendered as text by React, it can never become markup or script. ESLint refuses `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` and `createContextualFragment`.

### A typed client, generated
**Condensed:** The web app calls the API only through the client typed from the OpenAPI document, never with hand-written types.

`mise run web:api-types` writes `web/src/api/schema.d.ts` from `docs/api/openapi.json`, and the git hook fails when it is stale. A change to the contract then breaks the type check of every screen it affects.

### Explicit error hierarchy
**Condensed:** Errors are domain exceptions from one small hierarchy (source unavailable, validation failed, rule violated, …), raised with context and never swallowed.
