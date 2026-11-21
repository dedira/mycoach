# Development and writing practices

How MyCoach is built and documented, by humans and AI agents alike. Each rule has a one-line **condensed form**, repeated in [AGENTS.md](../../AGENTS.md), and its reasoning lives on the group page below.

> **TL;DR**
> - Behaviour is specified as versioned acceptance criteria, and functional tests verify it.
> - Code is typed at every boundary, never invents missing data, and respects the
>   architecture contracts from [responsibilities](../architecture/responsibilities.md).
> - Small atomic commits, hooks green locally, CI identical to local, an AI review before merge.

## Groups

| Group | Page | Scope |
| --- | --- | --- |
| Product behaviour | [acceptance.md](acceptance.md) | Acceptance criteria and functional tests |
| Code | [code.md](code.md) | Design, typing, constants, errors, architecture contracts |
| Tests | [tests.md](tests.md) | Unit, functional, recorded examples, model evaluation |
| Delivery | [delivery.md](delivery.md) | Commits, hooks, CI, review, docs pass |
| Git and pull requests | [git.md](git.md) | Commits, branches, PRs on GitHub |
| Working method | [working-method.md](working-method.md) | Decisions, delegation to agents |
| Writing | [writing.md](writing.md) | Docs house style, typography, shell commands |

## No tickets, no issues

This is a personal project. Work is not tracked in an issue tracker. Traceability relies on:
- **needs** (`N-xx`), **journeys** (`J-xx`) and **acceptance criteria** (`AC-xxx`) in the repository;
- **decision records** in `docs/decisions/`;
- **commits and pull requests**, which name the acceptance criteria they implement or change.

## Changing a rule

Edit the group page and the condensed line in `AGENTS.md` in the same commit, so the two never drift apart.
