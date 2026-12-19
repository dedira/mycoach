# AGENTS.md

Guidance for every contributor working in this repository, human or AI agent, whatever the tool. Each line below is the condensed form of a rule. Its reasoning is in [docs/practices/](docs/practices/README.md). Change both in the same commit.

## Project phase

Discovery is done. The build phase is open **for the POC** (ADR 0003) **and the MVP's hosting** (ADR 0031). Do not build beyond [the POC scope](docs/poc/poc-definition.md) or that hosting without a decision record.

## Product principles

- Solution-agnostic requirements: requirement docs name no vendor, framework, model or platform. Concrete choices go to decision records, with alternatives.
- Need first: every requirement links to a need (`N-xx`). No invented facts about the athlete: unknowns go to `docs/product/open-questions.md`.
- Models for a purpose: anything computable, checkable or schedulable is done by code with established methods. Models handle language and judgment only, grounded in `knowledge/`. See `docs/architecture/responsibilities.md`.
- Knowledge cards in `knowledge/` cite their sources and stay `draft` until a human reviews them.
- No personal data, credentials or secrets in the repository, ever. It will become public. The athlete's real profile, health notes and races live in `private/`, and activity data in `data/`, both ignored by git. Public docs describe the athlete generically.

## Product behaviour

- Acceptance criteria in `acceptance/` are the source of truth for product behaviour. Keep them current in the same change as the code.
- Every `@poc` or `@active` scenario is executed by a functional test that drives the product through its public entry points and asserts observable outcomes only.
- Tag each scenario `@deterministic` (exact assertions) or `@evaluated` (scored by the evaluation harness). Never assert free text from a model exactly.
- A functional test names the `AC-xxx` it verifies.

## Code

- SOLID, KISS, DRY, no premature abstraction.
- A feature never grows an already fat module: the new responsibility is extracted in the same change.
- No magic value: coaching thresholds are rules in `knowledge/rules/` linked to a sourced card. Other surprising literals are named constants with a docstring.
- No inline business literal: define an enumeration once and reference it everywhere.
- Docstrings (Google convention in Python, TSDoc in TypeScript) only, never inline comments, in every file type. Only functional pragmas are allowed.
- No need, hypothesis or decision ID in code. Traceability lives in commits and pull requests (exception: `AC-xxx` in functional tests).
- No fallback chain masking missing data: read the canonical value and flag the gap.
- Named boolean conditions, typed records, no positional tuple indexing.
- Every boundary input is validated into a typed model: activity sources, imported files, stored data and every model output.
- Reuse before writing: search for an existing helper or established library first.
- Architecture contracts (who may import what) are checked automatically. A violation means the code is in the wrong place.
- Errors are domain exceptions from one small hierarchy, raised with context and never swallowed.
- The web app formats what the API returns and never computes coaching. It shows text from the athlete or a model as text, never as HTML.
- The web app calls the API only through the client typed from the OpenAPI document, never with hand-written types.

## Tests

- Unit tests for pure logic (metrics, guardrails, scheduling, normalisation). Wiring and I/O are covered by functional tests.
- Web app tests render components against a simulated API answering with the contract's records; they never reach a real server.
- An acceptance scenario about the web app drives a headless browser on the built app, served by the real API in the test's process.
- External test data is recorded from real calls, then anonymised. It is never hand-invented and never personal.
- The test suite never calls the live activity platform or a paid model.
- `@evaluated` scenarios run in the evaluation harness, on prompt, knowledge or model changes.

## Delivery

- One atomic commit per step, each step green before the next.
- The git hook checks staged files at commit time. Before a push, the pre-push hook runs everything CI runs on a clean copy of the pushed commit (ADR 0013).
- Pinned tools and a committed lockfile. Local and CI install the same artefacts.
- Non-trivial changes get an AI review before merge, iterated to zero blocker and zero major, three passes at most. Past the third, the agent stops and presents what is left to the maintainer, who plans it for later as issues.
- Once a pull request is mergeable (AI review without blocker or major, branch up to date with `main`, CI green on it), the agent merges it by squash and starts the next step; it asks the maintainer only for a decision that is theirs.
- Docs pass before a pull request: update docs, acceptance criteria and knowledge cards, or state that none is needed.
- Architecture pages in `docs/architecture/` change in the same pull request as the code that would contradict them; each element is marked Built or Planned.
- A push is unfinished until its pre-push check passes, and a pull request until its CI run has a verdict.
- CI runs on pull requests only, Linux only; the lock tests on macOS and Windows only when the lock changes. Spend no runner minute on what the computer can check.
- Never disable or soften a check, local or CI, to get a merge through, nor push with `--no-verify`.

## Git and pull requests

- This repository is on **GitHub**: use `gh` and say "pull request". A global instruction about another forge does not apply here.
- Conventional commits, single-line title, no body. Trailers are fine.
- A commit created by an AI agent carries a `Co-Authored-By:` trailer identifying the agent.
- Branches: `type/short-description`, 40 characters at most, cut from an up-to-date `main`.
- Back up a long branch before rebasing, then diff the result against the backup.
- Stacked pull requests: retarget the next one to `main` before squash-merging its base, then rebase it onto `main`; deleting a base branch closes the pull requests on it.
- Pull request bodies are user oriented, list the `AC-xxx` they add, change or verify, and close the issues they resolve.
- Deferred work is a GitHub issue opened from a repository template (bug, build, documentation, technical task), never a note kept elsewhere.
- Review comments are verified in the real code, short, with a suggested fix when one fits.

## Working method

- Split independent sub-decisions and never let sample code pick an unexamined default.
- Delegate only large, independent work. Sub-agents do not inherit these rules: include this file in their instructions.
- Tool-specific agent files may exist, but only to point here.

## Writing

- Everything in the repository is in English.
- New doc pages start from `docs/_template.md`: TL;DR first, zero prior context assumed.
- No em dash, en dash or Unicode arrow anywhere.
- Shell commands shown to a reader stay on one line.

## Conventions

- IDs: needs `N-xx`, journeys `J-xx`, acceptance criteria `AC-xxx`, open questions `Q-xx`, decisions `NNNN`. Never renumber: deprecate instead.
