# Working method

> **TL;DR**
> - Separate independent decisions and record significant ones.
> - Delegate to sub-agents only large, independent work, and pass them the rules explicitly.

### Surface orthogonal decisions
**Condensed:** Split independent sub-decisions (for example data shape vs transport, storage format vs location), and never let sample code pick an unexamined default.

Significant decisions go to `docs/decisions/` with the alternatives considered.

### Delegating to agents
**Condensed:** Delegate only large, independent, parallelisable work. A sub-agent does not inherit the repository rules or the conversation, so include `AGENTS.md` and the relevant context in its instructions.

### Agent-neutral repository
**Condensed:** Repository guidance lives in `AGENTS.md` and `docs/`, never only in a file specific to one AI tool. Tool-specific files may exist but only point to `AGENTS.md`.
