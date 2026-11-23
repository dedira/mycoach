# Coaching rules

The numbers the coach's code must not invent, each traced to the knowledge card that justifies it.

> **TL;DR**
> - Hard numbers the code applies: limits, ratios, windows, scale anchors.
> - One TOML file per rule, each linked to the knowledge card that justifies it.
> - The code reads them at run time and validates them; it never hard-codes them.

Each file holds:

| Key | Meaning |
| --- | --- |
| `id` | Same as the file name, without extension |
| `card` | Id of the knowledge card the rule comes from |
| `evidence` | Evidence level of that card for this number: strong, moderate, limited or practice |
| `summary` | One sentence on what the rule does |
| other keys | The values themselves, with names that say their unit |

A rule changes only together with its card, in the same pull request. A rule whose card is still `draft` is used by the POC but flagged as not reviewed.
