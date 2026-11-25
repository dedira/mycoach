# Delivery

> **TL;DR**
> - One atomic, green commit per step.
> - Hooks pass locally before commit and on the whole tree before a pull request. CI runs the same tools at the same versions.
> - An AI review before merge, iterated until no blocker or major finding remains, and a docs pass every time.

### One atomic commit per step
**Condensed:** One atomic commit per step, each step green before the next.

### Hooks before committing
**Condensed:** The installed git hook checks staged files at commit time. Run the whole-tree hook task before calling a branch ready and again before opening a pull request.

Hooks: formatting and linting, type checking, security linting, **secret detection**, dead-code detection, commit-message convention, plus basic file hygiene (merge markers, large files, private keys, line endings).

### Official tooling, local identical to CI
**Condensed:** Pinned tool versions and a committed lockfile. Local runs and CI install the same artefacts.

### AI review before merge
**Condensed:** Non-trivial changes get an AI code review before merge. Iterate until there are zero blocker and zero major findings, ideally zero minor. Ask for every finding, then filter.

Any capable agent can review. Give it this file and `AGENTS.md` in its prompt, since reviewers do not inherit the repository rules.

### Docs pass before the pull request
**Condensed:** Before a pull request, update the affected docs, acceptance criteria and knowledge cards in business terms, or state explicitly that none is needed.

### Keep the architecture pages true
**Condensed:** Architecture pages in `docs/architecture/` change in the same pull request as the code that would contradict them; each element is marked Built or Planned.

The architecture pages are read before changing code, by people and by agents. A page that describes a module, a command or a file that no longer exists sends the next change in the wrong direction, and a planned element written as if it existed promises what is not there. Updating the page with the code keeps one source of truth; the Built and Planned marks let a reader trust what exists and see what is still a decision.

### Watch the pipeline
**Condensed:** A push is unfinished until its CI run has a verdict. Watch it, fix what it says, then report.

### Never weaken a CI gate
**Condensed:** Never disable or soften a CI check to get a merge through. Split the change or make the check legitimately pass.

### Versioning (deferred)
No releases during the POC. When releases start, versions are computed from conventional commits, never bumped by hand.
