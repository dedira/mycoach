# Coaching knowledge base

This is the curated knowledge the coach reasons from. It is **not** personal data: personal data never goes here. It is versioned, reviewed and sourced.

## Why

Language models carry general, unverifiable and sometimes outdated training knowledge. MyCoach grounds its coaching decisions in this explicit base instead, so that:
- every recommendation can be traced to a source;
- the knowledge can be corrected, extended and reviewed like code;
- it remains usable whatever model or framework is chosen (NFR-A2).

## Structure

```
knowledge/
├── README.md               this file
├── _template.md            template for a knowledge card
├── backlog.md              topics to write, prioritised
├── principles/             general training principles
├── physiology/             the human body: energy systems, adaptation, recovery
├── disciplines/            trail/running, cycling, swimming, water-polo, strength
├── load/                   load quantification and monitoring methods
├── injury-prevention/      risk factors, prevention routines, red flags
├── race/                   tapering, pacing, fueling, race execution
└── rules/                  hard rules derived from cards, read by the guardrails
```

## Rules for cards

1. **One card = one topic.** Small, focused, retrievable.
2. **Sourced.** Every non-trivial claim cites at least one source: peer-reviewed research, a consensus statement, or a recognised reference book. Weaker sources are labelled as such.
3. **Evidence level** is stated: `strong` (consensus / meta-analyses), `moderate` (several studies), `limited` (single studies, expert opinion), `practice` (common coaching practice without strong evidence).
4. **Actionable.** Each card ends with how the coach should use it.
5. **Safety first.** Anything about pain, injury or health includes escalation criteria. The coach never diagnoses.
6. **Reviewed.** A card produced with a model's help stays `draft` until a human has checked its sources and content.
7. **Rules extraction.** When a card implies a hard limit (e.g. a maximum load increase), the limit is written as a rule in `rules/`, which the deterministic guardrails read.
