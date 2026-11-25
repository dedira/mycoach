# Domain model (conceptual)

This document gives the shared vocabulary of the problem. It is **not** a database schema or an API. It names the concepts and how they relate.

```mermaid
flowchart LR
    Athlete -->|pursues| Goal
    Athlete -->|has| Constraint
    Athlete -->|has| HealthNote[Health note]
    Goal -->|drives| Plan
    Plan -->|split into| Phase
    Phase -->|contains| Week
    Week -->|contains| PlannedSession[Planned session]
    Athlete -->|performs| Activity
    Activity -.->|matches / deviates from| PlannedSession
    Activity -->|contributes to| Load
    CheckIn[Subjective check-in] -->|informs| Readiness
    RecoveryMetric[Recovery metric] -->|informs| Readiness
    Load --> Readiness
    Readiness -->|triggers| Adaptation
    Constraint -->|triggers| Adaptation
    Adaptation -->|modifies| Week
    Conversation -->|updates| Memory
    Memory -->|context for| Adaptation
```

## Concepts

| Concept | Definition |
| --- | --- |
| **Athlete** | The user, with stable attributes: level, history, zones/thresholds, preferences |
| **Goal** | The target event: sport, distance, date, target outcome, priority |
| **Constraint** | Anything limiting training: availability windows, fixed commitments (water-polo), facilities, travel, weather |
| **Fixed commitment** | A constraint that is also an activity (water-polo practice/match). It has a known time and uncertain intensity |
| **Health note** | Injuries, recurring pains, medical limits. Long-lived and sensitive |
| **Plan** | The current strategy from today to the goal. It is versioned, because it changes |
| **Phase** | A block with a purpose (base, build, specific, taper, recovery) |
| **Week** | The tactical unit: intent, key sessions, flexible sessions |
| **Planned session** | Sport, purpose, structure, targets, priority (key / flexible / optional) |
| **Activity** | What actually happened: objective data from a device or a manual description |
| **Announced session** | A session the athlete says they will do, outside the plan: a group ride, a race, an outing with friends. Details not given stay unknown |
| **Load** | A quantified training stress, distinguishing systemic and mechanical/impact components, aggregated across sports |
| **Recovery metric** | Objective indicators (sleep, resting HR, HRV, …) when available |
| **Subjective check-in** | RPE, soreness, mood, stress, pain, given in natural language |
| **Evening out** | A late evening, with alcohol or not, announced or reported: it may lighten the next day's session. Health data, kept to what the plan needs |
| **Readiness** | The coach's assessment of today's capacity, combining load, recovery metrics and check-ins |
| **Adaptation** | A change to the plan, with a trigger, a rationale, and an author (coach or athlete override) |
| **Week version** | One version of a week's plan. A new version from the coach is a proposal the athlete accepts or declines; every version is kept |
| **Conversation** | Exchanges between athlete and coach, initiated by either side |
| **Memory** | Durable facts and preferences learned over time. It can be viewed and edited by the athlete |
| **Nudge** | A coach-initiated message: brief, debrief, review or alert |

## Key rules (business level)

1. Key sessions are protected first when a week shrinks.
2. Fixed commitments are never moved by the coach. Other sessions move around them.
3. Every activity counts toward load, whether planned or not.
4. Reported pain always tightens the plan and schedules a follow-up.
5. Every adaptation is explainable and reversible by the athlete.
