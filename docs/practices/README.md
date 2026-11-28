# Development and writing practices

How MyCoach is built and documented, by humans and AI agents alike. Each rule has a one-line **condensed form**, repeated in [AGENTS.md](../../AGENTS.md), and its reasoning lives on the group page below.

> **TL;DR**
> - Behaviour is specified as versioned acceptance criteria, and functional tests verify it.
> - Code is typed at every boundary, never invents missing data, and respects the
>   architecture contracts from [responsibilities](../architecture/responsibilities.md).
> - Small atomic commits, everything CI runs green locally before a push, CI on pull requests only, an AI review before merge.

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

## Issues for deferred work

This is a personal project: the work under way is not planned in a tracker. Work that is deferred, such as a review finding left past the third pass, a bug noticed during use or a capability planned for later, becomes a GitHub issue so it is not lost in a conversation or a private note. Each issue is opened from a template in `.github/ISSUE_TEMPLATE/`: Bug, Build, Documentation or Technical task. Their required fields ask for what a reader with no prior context needs, and the same rules as the repository apply: no personal data, needs and acceptance criteria named by their IDs. The pull request that does the work closes the issue.

Traceability still relies on:
- **needs** (`N-xx`), **journeys** (`J-xx`) and **acceptance criteria** (`AC-xxx`) in the repository;
- **decision records** in `docs/decisions/`;
- **commits and pull requests**, which name the acceptance criteria they implement or change.

## Changing a rule

Edit the group page and the condensed line in `AGENTS.md` in the same commit, so the two never drift apart.
