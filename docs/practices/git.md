# Git and pull requests

> **TL;DR**
> - The repository is on **GitHub**: use `gh` and say "pull request".
> - Conventional commits, title only. Short branches cut from an up-to-date `main`.
> - Pull requests are user oriented and name the acceptance criteria they touch.
> - Deferred work is an issue from a template.

### GitHub
**Condensed:** This repository is hosted on GitHub. Use `gh`, and "pull request", not "merge request". Any global instruction about another forge does not apply here.

### Conventional commits
**Condensed:** Conventional commits, single-line title, no body. Trailers are fine.

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci`, `perf`. Example: `feat: replan the week from an availability message`.

### Agent co-authorship
**Condensed:** A commit created by an AI agent carries a `Co-Authored-By:` trailer identifying the agent. A commit made by the human author does not.

### Branches
**Condensed:** Branches are named `type/short-description`, 40 characters at most, cut from an up-to-date `main`.

Example: `feat/replan-from-message`.

### Rebasing a long branch
**Condensed:** Before rebasing a long branch, back it up. Resolve conflicts by intent, then diff the rebased tree against the backup before pushing.

### Pull requests
**Condensed:** One pull request per coherent change, from the repository template, in English. The body says what the athlete gains, which `AC-xxx` are added, changed or verified, and how to check it. It closes the issues it resolves with `Closes #n`.

### Issues
**Condensed:** Deferred work is a GitHub issue opened from a template of `.github/ISSUE_TEMPLATE/`: Bug, Build, Documentation or Technical task. Blank issues are disabled. An issue holds no personal data, since the repository will become public.

### Review comments
**Condensed:** Every review point is verified in the real code, short and concrete, with a suggested fix when one fits.
