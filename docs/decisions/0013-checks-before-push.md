# 0013: Checking everything before a push, CI reduced to a gate on pull requests

- **Status:** Accepted
- **Date:** 2026-11-28
- **Related needs:** N-13
- **Related:** ADR 0004 (tooling), ADR 0008 (the lock tests on each system)

> **TL;DR**
> - Before every push, a git hook runs everything CI runs on a clean copy of the pushed commit: hooks on the whole tree, unit, functional and web tests, the image. Under two minutes on the computer.
> - CI keeps one Linux job, on pull requests only. The lock tests on macOS and Windows run only when a pull request touches the lock, or by hand.
> - Why: the account spent 90 % of its 2,000 included Actions minutes by 28 November, mostly on macOS and Windows runners billed 10 and 2 times their length.

## Context

On 28 November the account had used 1,804 of the 2,000 Actions minutes included each month. A run of the CI workflow cost about 17 billed minutes, of which the lock tests on macOS (10, for less than a minute of work) and on Windows (about 4). Each pull request ran the workflow on every push to its branch, then once more on `main` after the squash merge. The checks themselves all run on the athlete's Linux computer, except the lock tests on macOS and Windows.

A check run in the working tree is not a check of the commit: it sees changes not committed, files not tracked, the `private/` and `data/` folders and settings in the environment. CI avoids that by starting from a clean checkout.

## Options considered

1. **Checks before push on a clean copy, CI on pull requests, Linux only.** Pros: about 80 % fewer minutes; the commit is checked as CI would before it leaves the computer; CI still checks every pull request from outside. Cons: a push waits for the checks; the lock is checked on macOS and Windows only when it changes.
2. **Checks before push, no CI.** Pros: no minutes at all. Cons: nothing outside the computer checks a pull request, and a push with `--no-verify` goes through silently.
3. **Keep CI as it was, fewer pushes.** Cons: the macOS job alone costs more than all the others; the budget runs out again.
4. **Make the repository public, where Actions minutes are free.** Cons: the whole history must be audited for personal data first. Tracked as an issue, for later.

## Decision

Option 1, chosen by the athlete on 2026-11-28, with the lock tests on macOS and Windows run when a pull request changes the lock, its tests or the lockfile, and by hand otherwise.

- `mise run ci` runs everything CI runs: `mise run check` (hooks on the whole tree, unit and functional tests, web app checks), then `mise run image:check` (the image builds, the Compose file is valid, the server's command starts, the web app and the knowledge are found inside the image).
- The pre-push hook runs `scripts/check_pushed.py`: it checks the pushed commit out in a worktree outside the repository (`~/.cache/mycoach/pushed-check`), held by one push at a time and kept between pushes so its dependencies are reused, removes every file git does not track but the installed dependencies, installs from the lockfiles and runs `mise run ci`, with an environment holding only what the tools need, set to the runners' time zone (UTC), locale (`C.UTF-8`) and `CI=true`. It stops on Windows, where it cannot lock its worktree, and says to push from WSL. Its git commands drop the variables git hands its hooks, so they never act on the athlete's working tree. `mise run check:pushed` runs it by hand.
- The CI workflow runs on pull requests and by hand, in one Linux job running `mise run ci`. It no longer runs on `main`. A pull request is merged only when its branch is up to date with `main` and green on that state, so what lands on `main` was checked. That is a rule the agent follows: no branch protection enforces it on GitHub.
- The lock tests on macOS and Windows have their own workflow, filtered on the lock, its errors, its tests, the lockfile and the pinned tools.

## Consequences

- A push takes a few minutes more; a failing check stops it, as CI would have, before any minute is spent.
- A push with `--no-verify` skips the hook; the pull request's CI still checks the commit.
- A change that reaches `main` without a pull request is not checked by CI: every change goes through one, merged only when up to date with `main`.
- ADR 0008's consequence that CI runs the lock tests on each system now holds for every change to the lock, not for every pull request.
- If the minutes run short again, making the repository public is the next step.
