# 0002: Data storage location

- **Status:** Accepted for the MVP by ADR 0030 (2026-12-19)
- **Date:** 2026-11-20, accepted for the MVP 2026-12-19
- **Related needs:** N-06, N-08, N-14, N-15, NFR-P1-P4, NFR-C1
- **Related:** [ADR 0030](0030-mvp-hosting-on-the-home-nas.md) (hosting the MVP on the home NAS, which accepts this record)

## Context

The athlete wants to know where MyCoach's data should live. Candidates already available at no extra cost: a **home NAS**, a **personal cloud account**, and the **watch platform** itself. The budget is < 10 €/month, the data is personal health data, and the repository will become public.

Not all data is the same. The question must be answered **per data category**:

| Category | Examples | Sensitivity | Who produces it |
| --- | --- | --- | --- |
| **A. Raw activity and health data** | Activities, HR, pace, elevation, sleep | High | Watch platform (already stored there) |
| **B. Coaching state** | Athlete profile, health notes, plan versions, adaptations, memory, check-ins | High | MyCoach |
| **C. Conversations** | Chat history, voice transcripts | High | Athlete + MyCoach |
| **D. Coaching knowledge** | Methodology, rules, safety policies | Low | Author (versioned in the repo) |
| **E. Secrets** | Credentials, tokens | Critical | Configuration |

## Options considered

### 1. Watch platform as storage
- Pros: already the source of truth for category A; it is also the delivery target for structured workouts (N-15).
- Cons: it cannot hold categories B and C, access conditions for third-party apps must be checked, and it is a single-vendor dependency (NFR-A1).
- **Verdict:** source for category A only, never the coach's own store.

### 2. Home NAS
- Pros: already owned (0 €), data stays at home, strong privacy, natural place for backups.
- Cons: modest hardware (an entry-level two-bay model) that is fine for storage but limited for heavy compute. Reaching it from a phone or a cloud service means exposing it to the internet, a security concern. Availability depends on home power and connectivity. Disk mirroring is not a backup.
- **Verdict:** a strong candidate as **primary store for B and C**, provided remote access is solved safely.

### 3. Personal cloud account
- Pros: free, always reachable, reliable, accessible from phone and any service.
- Cons: health data sits with a third party, with API quotas and some lock-in. Without encryption, privacy is weaker.
- **Verdict:** good as an **off-site encrypted backup**, or as primary store if the NAS is too hard to reach.

### 4. Hybrid (the direction taken)
- Category A: read from the watch platform. A local copy may be kept for history and portability.
- Categories B and C: stored in **open formats** behind a storage boundary, so the location can change without touching the rest (NFR-A1). Primary location is the NAS or the cloud, depending on option 5.
- Category D: in the repository.
- Category E: never in the repository, kept in a secret store wherever the coach runs.
- Backup: encrypted copy to a second location (NAS <-> cloud).

### 5. Dependency: where does the coach run?
Storage cannot be decided alone. Proactive messages (N-09) require something running 24/7 that receives watch data, triggers briefs and debriefs, and serves the app:
- **If the coach runs at home** (on the NAS or another home machine), the NAS is the natural store. The phone app then needs secure remote access to home.
- **If the coach runs on a free/low-cost cloud tier**, the store must be reachable from there. Cloud storage is simpler, and the NAS becomes a backup.

## Decision

Taken for the MVP on 2026-12-19 by [ADR 0030](0030-mvp-hosting-on-the-home-nas.md), which answers option 5: the coach runs on the home NAS, which holds categories B and C, with an encrypted copy off the NAS. Category A stays read from the watch platform, category E lives beside the app on the NAS in a `.env` file readable by its owner only, the MVP's secret store, category D in the repository. What is left to check on the NAS is listed there.

Next steps, as first written, and where they stand:
1. Decide where the coach runs (home vs cloud), within the < 10 €/month budget. Done: at home, on the NAS (ADR 0030).
2. Check the watch platform's access conditions for reading activities and pushing workouts. Reading done (ADR 0003, D-2); pushing workouts open (N-15).
3. Confirm the NAS capabilities (container support, available RAM) and the acceptable remote-access approach. Remote access decided (ADR 0009, through ADR 0030); container support and memory checked during the setup (ADR 0030).

## Consequences

- A storage boundary and open formats are required whatever the choice.
- The privacy posture must be documented once the location is chosen (NFR-P2): chosen for the MVP, to document in issue #205.
