# Product behaviour: acceptance criteria

> **TL;DR**
> - Expected product behaviour is written as **acceptance criteria** in `acceptance/`,
>   in Gherkin (`Given / When / Then`), versioned with the code.
> - **Functional tests execute these criteria** and test the behaviour of the product, not its internals.
> - A behaviour change updates its criteria in the same pull request as the code.

## Rules

### Criteria are the living specification
**Condensed:** Acceptance criteria in `acceptance/` are the source of truth for product behaviour. Keep them current in the same change as the code.

Needs (`docs/product/user-needs.md`) say *why*, journeys say *what happens end to end*, and acceptance criteria say *exactly what must be observable*. Each scenario has a stable ID (`AC-001`, …) and tags linking it to its needs and journeys. IDs are never reused: an obsolete scenario is tagged `@deprecated`, then removed once nothing references it.

### Functional tests verify behaviour through the criteria
**Condensed:** Every `@poc` or `@active` scenario is executed by a functional test that drives the product through its public entry points and asserts observable outcomes only.

Functional tests do not check private functions or the internal data layout. They check what the athlete would see or what the product would store and show: the proposed week, the message, the flagged gap, the rule that blocked a proposal.

### Deterministic vs evaluated scenarios
**Condensed:** Tag each scenario `@deterministic` (exact assertions) or `@evaluated` (scored by the model evaluation harness). Never assert free text from a model exactly.

Model output is not deterministic. Scenarios split as follows:
- **`@deterministic`:** the outcome can be asserted exactly. Examples: a validated plan keeps the key session; reported pain triggers the conservative mode; a missing value is flagged and not invented. Assertions run on structured outputs and the guardrail results.
- **`@evaluated`:** the outcome is a quality judgment (relevance, tone, clarity of the rationale). It is scored by the evaluation harness against explicit criteria, with a pass threshold.

### Traceability from tests to criteria
**Condensed:** A functional test names the `AC-xxx` it verifies. This is the one planning-style reference allowed in code, because criteria are a specification, not a plan.

With pytest-bdd, a scenario's `@AC-xxx` tag becomes the `acceptance_criterion` marker of its test, and each step module lists the IDs it fully builds in `BUILT_SCENARIOS`. A built ID that no running test carries stops the run, so a tag change cannot drop a scenario silently.

### Status lifecycle
`@draft` (written, not yet agreed), then `@poc` (in POC scope), then `@active` (product scope), then `@deprecated`.

## Writing good criteria

- One behaviour per scenario. Observable outcome in `Then`, never implementation detail.
- Use the domain vocabulary from [domain-model.md](../product/domain-model.md).
- Prefer concrete examples (dates, sports, values) over abstract wording.
- Safety behaviours (N-11) are always `@deterministic`.
