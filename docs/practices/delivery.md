# Delivery

> **TL;DR**
> - One atomic, green commit per step.
> - Hooks pass locally before commit; before a push, everything CI runs passes on a clean copy of the pushed commit. CI runs the same tools at the same versions, on pull requests only.
> - An AI review before merge, iterated until no blocker or major finding remains, three passes at most, and a docs pass every time.
> - An agent merges its own pull request once it is mergeable, then starts the next step; it asks the athlete only for a decision.

### One atomic commit per step
**Condensed:** One atomic commit per step, each step green before the next.

### Hooks before committing
**Condensed:** The installed git hook checks staged files at commit time. Before a push, the pre-push hook runs everything CI runs on a clean copy of the pushed commit (ADR 0013).

Hooks: formatting and linting, type checking, security linting, **secret detection**, dead-code detection, commit-message convention, plus basic file hygiene (merge markers, large files, private keys, line endings).

### Official tooling, local identical to CI
**Condensed:** Pinned tool versions and a committed lockfile. Local runs and CI install the same artefacts.

### AI review before merge
**Condensed:** Non-trivial changes get an AI code review before merge. Iterate until there are zero blocker and zero major findings, ideally zero minor, three passes at most; past the third, stop and present what is left to the maintainer, who plans it as issues. Ask for every finding, then filter.

Any capable agent can review. Give it this file and `AGENTS.md` in its prompt, since reviewers do not inherit the repository rules.

At most three review passes per pull request. Each pass on a large change tends to find new edge cases, rarer each time, and the passes stop converging well before the findings run out; their cost then outweighs what they catch. After the third pass, the agent fixes nothing more on its own: it stops and presents what is left, each finding with its severity, so the maintainer decides whether to merge as is and plans the rest for later, each point as an issue.

### Merge when mergeable, then go on
**Condensed:** An agent merges its pull request once the AI review is mergeable, its branch is up to date with `main` and CI is green on it, then starts the next step. It stops and asks the maintainer only for a decision that is theirs.

The maintainer is the only user of this repository and works with agents: waiting for a human merge after a clean review adds a round trip and no check. A pull request is mergeable when the AI review has no blocker or major finding left, its branch is up to date with `main` and its CI run on that state is green; it is merged by squash. CI no longer runs on `main` (ADR 0013), so a branch behind `main` is updated first (`gh pr update-branch`), which runs CI on what the merge will produce. The agent then reports what was merged and goes on with the next step it had announced. A decision that is the maintainer's (a product behaviour, a choice between options with real trade-offs, an accepted decision record) is asked before the work that depends on it, never assumed.

### Docs pass before the pull request
**Condensed:** Before a pull request, update the affected docs, acceptance criteria and knowledge cards in business terms, or state explicitly that none is needed.

### Keep the architecture pages true
**Condensed:** Architecture pages in `docs/architecture/` change in the same pull request as the code that would contradict them; each element is marked Built or Planned.

The architecture pages are read before changing code, by people and by agents. A page that describes a module, a command or a file that no longer exists sends the next change in the wrong direction, and a planned element written as if it existed promises what is not there. Updating the page with the code keeps one source of truth; the Built and Planned marks let a reader trust what exists and see what is still a decision.

### Check before pushing, then watch the pipeline
**Condensed:** A push is unfinished until its pre-push check passes, and a pull request until its CI run has a verdict. Watch it, fix what it says, then report.

The pre-push hook (`scripts/check_pushed.py`, or `mise run check:pushed` by hand) checks the pushed commit out in a worktree outside the repository, removes every file git does not track but the installed dependencies, and runs `mise run ci` with an environment holding only what the tools need, set to the runners' time zone, locale and `CI=true`. So it fails where a clean checkout in CI would, and never reads the athlete's `private/` or `data/`.

### Spend runner minutes only where the computer cannot check
**Condensed:** CI runs on pull requests only, in one Linux job running `mise run ci`. The lock tests on macOS and Windows run only when a pull request changes the lock, its tests or the lockfile, or by hand.

The included Actions minutes ran out within a month, mostly on macOS and Windows runners billed 10 and 2 times their length (ADR 0013). Everything that runs on Linux runs on the computer before the push; CI only checks the pull request again from a clean checkout.

### Never weaken a gate
**Condensed:** Never disable or soften a check, local or CI, to get a merge through, nor push with `--no-verify`. Split the change or make the check legitimately pass.

### Versioning (deferred)
No releases during the POC. When releases start, versions are computed from conventional commits, never bumped by hand.
