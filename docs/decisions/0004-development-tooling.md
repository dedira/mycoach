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
