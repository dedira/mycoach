# 0004: Development tooling

- **Status:** Proposed
- **Date:** 2026-11-20
- **Related:** [practices](../practices/README.md), ADR 0003

## Context

The practices in `docs/practices/` require hooks, typing, secret detection, architecture contracts, executable acceptance criteria and identical local and CI runs. This record proposes the tools that implement them for the Python POC. Each one is a common, well-maintained open-source tool and can be replaced without changing the practices.

## Proposed choices

| Need | Tool | Alternatives considered |
| --- | --- | --- |
| Python version and task runner | **mise** (pins Python, runs named tasks: `install`, `hooks:run`, `test:unit`, `test:functional`, `check`; later `eval:run`) | Makefile + pyenv, just |
| Python version | **3.14** (accepted; >= 3.12 required by the Garmin client) | 3.13 (wider library support today) |
| Dependencies and lockfile | **PDM** (accepted; standard `pyproject.toml`, lockfile, manages environments, already familiar to the maintainer) | uv, Poetry |
| Hooks | **pre-commit** | prek, lefthook |
| Format and lint | **ruff** (pycodestyle, pyflakes, isort, bugbear, pyupgrade, pydocstyle Google, bandit rules, naming) | black + flake8 |
| Typing | **mypy** with `disallow_untyped_defs` | pyright |
| Security lint | **bandit** | ruff `S` rules only |
| Secret detection | **detect-secrets** with a baseline | gitleaks |
| Dead code | **vulture** (min confidence 80) | none |
| Commit messages | **conventional-pre-commit** | commitlint |
| Architecture contracts | **import-linter** | custom test |
| Unit tests | **pytest** + coverage | unittest |
| Acceptance criteria execution | **pytest-bdd** (accepted; Gherkin `.feature` files run by pytest) | behave |
| HTTP simulation in functional tests | **respx** (accepted; replaces an httpx service at its real address, so the product runs unchanged) | patching the adapter (tests less of the product), a local fake server (more code) |
| Clock in functional tests | **time-machine** (accepted; freezes `date.today()` and `datetime.now()` for a scenario's day, the product reads the real clock) | an injectable clock or a date option on the command line (a test seam in the product) |
| Language model in functional tests | **Replay at the HTTP transport** (accepted; `httpx2.HTTPTransport.handle_request` returns the recorded response of an identical request, so the whole product runs, gateway and SDK included) | respx (patches httpx only, not the httpx2 fork the Mistral SDK uses), a fake model adapter (skips the SDK and the request actually sent) |
| Typed models and validation | **Pydantic** | dataclasses + manual checks |
| HTTP client | **httpx** (accepted; typed, timeouts by default, built-in mock transport for tests without network, async available for the web app) | requests (no default timeout, no built-in test transport, sync only), Garmin's official client (built on requests, thin) |
| Packaging and run | **Docker** with Compose (accepted; same runtime on any machine, data kept in a mounted `data/` directory) | plain virtual environment |
| CI | GitHub Actions running the same mise tasks | none |

## Decision

Accepted on 2026-11-20: Python 3.14, PDM, Docker and httpx. Accepted on 2026-11-21: mise, pre-commit, ruff, mypy, bandit, detect-secrets, vulture, conventional-pre-commit, import-linter, pytest with coverage, and GitHub Actions. Accepted on 2026-11-23: pytest-bdd 9 (supports Python 3.14) and respx, when the first functional tests started. Versions are pinned in the configuration files, and the `pdm.lock` lockfile is committed.

## Consequences

- A dependency that does not support Python 3.14 yet is either replaced or recorded as a blocker in this record, never worked around by downgrading silently.

- One command per check, identical locally and in CI.
- `acceptance/*.feature` become executable without rewriting them.

## Front-end toolchain (accepted 2026-11-26)

- **Status:** Accepted by the athlete on 2026-11-26, as recommended below.
- **Related:** ADR 0006 (a single-page app in TypeScript with React, its toolchain decided here), ADR 0007 (its API and OpenAPI document), ADR 0009 (phone access, deferred: the app runs in the computer's browser during the POC).

> **TL;DR**
> - Seven independent sub-decisions for the web app in `web/`: the Node version (F1), the package manager (F2), the build tool (F3), lint and format (F4), type checking (F5), tests (F6), and the API client generated from the OpenAPI document (F7).
> - Decided: Node 26 LTS pinned by mise, pnpm, Vite, ESLint with typescript-eslint, the React hooks rules and the JSDoc rules, plus Prettier, `tsc` in strict mode, Vitest with React Testing Library, and openapi-typescript with openapi-fetch.
> - Why: the most used and best known tools for a React app in TypeScript, so agents and reviewers know them; pnpm for its supply-chain defaults; ESLint because it alone can enforce the repository's doc-comment and no-inline-comment rules in TypeScript.

### Context

ADR 0006 chose a single-page app in TypeScript with React, built to static files served by the API, and left its toolchain to this record: Node version, package manager and committed lockfile, build tool, lint, type check, tests, and how they join the git hook and CI. The same rules apply as for Python (AGENTS.md): pinned tools, a committed lockfile, local and CI identical, doc comments on every function and no inline comment, no em dash or arrow, never a live paid call in tests. The app is small (five screens), one maintainer works with agents, and supply-chain attacks on the npm registry are frequent, so install-time safety matters more than install speed.

### F1. Node version, pinned by mise

| Option | Pros | Cons |
| --- | --- | --- |
| **Node 26** | Active LTS since late October 2026, supported until April 2029; newest stable features | A few packages may lag on the newest major |
| Node 24 | Maintenance LTS until April 2028; the most tested | Already in maintenance: only critical fixes |

Both are installed and pinned by mise, like Python. Node 25 and later no longer bundle Corepack, so the package manager is pinned by mise too, not by Corepack.

### F2. Package manager and lockfile

| Option | Pros | Cons |
| --- | --- | --- |
| npm | Comes with Node; lockfile v3 with integrity hashes; release-age setting in npm 11 | Runs dependency install scripts unless told not to; flat `node_modules` lets code import packages it did not declare |
| **pnpm** | Strict `node_modules`: only declared dependencies can be imported; dependency install scripts off unless allowed (since pnpm 10); a minimum release age, one day by default, so a version published hours ago is not installed; fast, one store on disk; widely used | One more tool to install (by mise) |
| Yarn 4 (Berry) | Plug'n'Play by default, no `node_modules`; blocks dependency install scripts in new projects (since 4.14); zero-installs possible | Plug'n'Play breaks some tools and editors without extra setup (or falls back to `node_modules`); its future is a Rust rewrite (Yarn 6) still in release candidates, the JavaScript line moving to maintenance; less common in new projects, so less known by agents |
| Bun | The fastest installs; also a runtime and a test runner | A runtime and toolchain of its own beside Node, partly compatible; strictness and install scripts handled differently; a younger ecosystem |

### F3. Build tool

| Option | Pros | Cons |
| --- | --- | --- |
| **Vite** (8, on the Rolldown bundler) | The default for React single-page apps; fast dev server with a proxy to the API; static build; Vitest shares its configuration | Vite 8 changed the bundler in 2026, so a few plugins may lag |
| Rsbuild | Fast (Rspack, webpack-compatible) | Smaller community |
| A framework (Next.js, React Router in framework mode) | Routing and data loading included | Built around server rendering and a Node server the product does not want: the API serves static files (ADR 0007) |
| webpack | Mature | Slow, verbose configuration |

### F4. Lint and format

| Option | Pros | Cons |
| --- | --- | --- |
| **ESLint (flat config) with typescript-eslint (type-aware), the React hooks rules, the JSDoc rules, and Prettier** | The most complete rules for TypeScript and React; the only option that can require a doc comment on every function (`eslint-plugin-jsdoc`) and forbid inline comments (`no-inline-comments`), as the repository rules ask; the best known | Two tools; type-aware linting is slower (seconds for an app this size) |
| Biome 2 | One fast tool for lint and format; some type-aware rules of its own | No rule to require doc comments; fewer React rules; a subset of typescript-eslint |
| Oxlint with a formatter | The fastest; many ESLint rules ported | Type-aware rules still young; no doc-comment requirement; a formatter to pick beside it |

### F5. Type checking

| Option | Pros | Cons |
| --- | --- | --- |
| **`tsc --noEmit` in strict mode** | The reference checker; what typescript-eslint uses | Slower than the native port, irrelevant at this size |
| The native TypeScript compiler preview (`tsgo`) | Much faster | Not the stable release yet; to adopt when it is |

### F6. Tests

| Option | Pros | Cons |
| --- | --- | --- |
| **Vitest with React Testing Library (jsdom)** for components and screen logic | Shares Vite's configuration; the usual pair; fast | jsdom is not a real browser |
| Vitest Browser Mode (with Playwright as provider) | Components in a real browser; stable since Vitest 4 | Downloads browsers in CI; more setup |
| Jest | Mature | Needs its own transform setup with Vite; slower |
| Playwright end-to-end tests | The whole app in a browser | Acceptance scenarios assert behaviour on the API (ADR 0006, ADR 0007), so they add little in the POC; kept for later |

The API is simulated in component tests with Mock Service Worker, from the types generated from the OpenAPI document, so no test calls the server or a paid model.

### F7. API client from the OpenAPI document

| Option | Pros | Cons |
| --- | --- | --- |
| **openapi-typescript with openapi-fetch** | Types only, generated from `docs/api/openapi.json`; a tiny typed `fetch` wrapper; nothing hand-written | Data fetching and caching chosen separately (router and data-fetching library, ADR 0006) |
| Orval | Generates hooks for a data-fetching library | Binds the client to that library before it is chosen |
| openapi-generator | Many languages | Java tool, verbose generated code |
| Hey API (`@hey-api/openapi-ts`) | Typed SDK, plugins | Younger, changes often |

### Joining the hook and CI

- `web/` holds the app, its `package.json` and its committed lockfile; mise pins Node and the package manager, and gets tasks (`web:install`, `web:dev`, `web:check`, `web:build`, `web:api-types`).
- The git hook runs the web checks (lint, format, type check) on staged web files, through local hooks that call the package manager, like the Python ones; `mise run check` and CI run the web tests too.
- The generated API types are committed and a check fails when they are stale, like the OpenAPI document.
- The Docker image gets a build stage with Node that builds the static files; the final image keeps no Node (ADR 0007).
- AGENTS.md and `docs/practices` gain the TypeScript conventions in the same change (ADR 0006): doc comments in TSDoc, no inline comment, text from the athlete and the model shown as text, never as HTML.

### Decision

Accepted by the athlete on 2026-11-26: **F1 Node 26, F2 pnpm, F3 Vite, F4 ESLint with typescript-eslint, the React hooks rules and the JSDoc rules, plus Prettier, F5 `tsc` strict, F6 Vitest with React Testing Library and Mock Service Worker (Browser Mode and Playwright later if a screen needs them), F7 openapi-typescript with openapi-fetch.**

Yarn 4 is a sound package manager with the same safety on install scripts, but its Plug'n'Play default adds editor and tool setup, and its next major is a rewrite still in release candidates; pnpm gives the same guarantees with a plain `node_modules` and a minimum release age on top.
