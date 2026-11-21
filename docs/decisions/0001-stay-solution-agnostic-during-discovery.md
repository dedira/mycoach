# 0001: Stay solution-agnostic during discovery

- **Status:** Accepted
- **Date:** 2026-11-20
- **Related needs:** N-13, N-14

## Context

MyCoach is a personal project hosted in a public repository. The problem space (coaching needs, constraints, safety) is not fully understood yet. Choosing technologies early (device integrations, AI model provider, agent framework, hosting) would bias the requirements and create lock-in before the needs are clear.

## Options considered

1. **Pick a stack now** and design requirements around it. Faster start, but strong bias and lock-in risk.
2. **Stay agnostic** until the needs, journeys and open questions are settled. Slower start, but better-grounded choices.

## Decision

Option 2. Requirement documents describe needs, behaviours and qualities only. They
contain no vendor, framework, model or platform names. Technology choices are made later through dedicated decision records that compare alternatives against the documented needs and non-functional requirements.

Repository conventions follow the same rule: contributor guidance lives in a tool-neutral `AGENTS.md` rather than in instructions for one specific AI tool.

## Consequences

- Requirements remain valid whichever stack is chosen.
- A "build phase" decision record will be needed before any code is written.
- Coaching knowledge must be designed as readable, versioned artefacts (NFR-A2).
