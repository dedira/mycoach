# Scope

## In scope

- One athlete (the author).
- Goal: a 2027 season with **two equal-priority trail races** (~43 km / ~1,500 m D+ in early April 2027, ~58 km in late June 2027).
- Trail-specific preparation, including race fueling strategy.
- Strength and mobility routines for injury prevention.
- A dedicated mobile/web interface: chat as primary, plus a simple plan view.
- Structured workouts delivered to the watch.
- Load from all activities: running, cycling (indoor and outdoor), swimming, water-polo, strength/mobility.
- Conversational interaction by text and voice, initiated by the athlete or the coach.
- Automatic ingestion of objective data from the athlete's existing data hub.
- Planning, adaptation, explanation, follow-up.

## Out of scope (for now)

- Multiple users, sharing, social features, human-coach collaboration.
- Being the athlete's main training goal for triathlon or water-polo performance. These are inputs, not targets.
- Daily nutrition and diet planning. Race and long-outing fueling is in scope.
- Medical diagnosis or treatment of any kind.
- Replacing the device/watch platform's own recording and analytics.
- Commercialisation.

## First usable version (hypothesis)

The smallest thing that already beats self-coaching:

| Included | Journeys |
| --- | --- |
| Onboarding + season outline + weekly plan | J-01 |
| Replanning from a natural-language message | J-02 |
| Automatic activity ingestion + post-session debrief | J-03, J-04 |
| Pain handling in conservative mode | J-05 |
| Weekly review | J-06 |
| Overrides remembered | J-07 |
| Free group sessions absorbed | J-10 |
| Structured workouts on the watch (N-15) | J-04 |
| Strength/mobility routines (N-21) | J-01, J-04 |

Deferred: race-week module (N-16), learning reviews (N-17), advanced facility handling (N-05), plan view (N-20; the plan stays visible in the chat meanwhile).

**Timing constraint:** the first race is in early April 2027, about 19 weeks after 2026-11-20. To be useful for this season, the first version must cover the plan, the adaptation loop and injury prevention early. Race-week support (N-16) must exist before **late March 2027**.

## Explicitly undecided

Interfaces, hosting, data storage, AI models and agent architecture are **not decided**. See [open questions](open-questions.md) and [decisions](../decisions/).
