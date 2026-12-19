# 0003: POC technical choices

- **Status:** Proposed
- **Date:** 2026-11-20
- **Related:** [POC definition](../poc/poc-definition.md), ADR 0001, ADR 0002

## Context

ADR 0001 kept the project solution-agnostic during discovery. To validate the concept (hypotheses H-1 to H-6), a throw-away-friendly POC needs concrete choices. Every choice sits behind a replaceable boundary (NFR-A1), so it does not bind the final product.

## Decisions

| ID | Topic | Choice | Status |
| --- | --- | --- | --- |
| D-1 | Build phase | Opened **for the POC**; for the MVP's hosting, by [ADR 0031](0031-open-the-build-phase-for-the-mvp-hosting.md) | Proposed; for the MVP's hosting, accepted by ADR 0031 |
| D-3 | Language | **Python** | Accepted |
| D-4 | AI model | **Mistral API, hosted in the EU**, behind a model-provider boundary (was: local model first) | Accepted, revised 2026-11-23 by ADR 0005 |
| D-5 | Runtime | The **athlete's own computer**, reached from the phone over the home network | Accepted; for the MVP, the home NAS, by [ADR 0030](0030-mvp-hosting-on-the-home-nas.md) |
| D-2 | Activity data | **Garmin Connect Personal API** (official, read-only). Fallback: manual FIT/GPX export and import | Accepted |
| D-6 | POC storage | **JSON and JSON Lines files** under the ignored `data/` directory: raw activities, the athlete's messages and the facts recorded from them, token usage. Open, readable, no dependency (was: local files or an embedded database) | Accepted 2026-11-23 |

## D-2: Activity data options (Garmin is the hub)

| Option | How | Pros | Cons |
| --- | --- | --- | --- |
| **a. Official Garmin developer programme** | Garmin's partner APIs (health/activity data, training/workout push) | Official and stable | Access by application and approval, aimed at companies. Uncertain for a personal project |
| **b. Unofficial Python client** (`garminconnect`) | Logs in like the mobile app and reads activities, health data and workouts | Direct access to all the data, Python | Reverse-engineered and against the platform's terms. Broke in March 2026 when the login flow changed, and its auth dependency `garth` is deprecated. Needs Python ≥ 3.12. Can break again at any time |
| **c. Intermediate training platform with an open API** (e.g. intervals.icu) | It syncs with Garmin officially, and MyCoach uses its API with a personal key | Officially connected to Garmin, a simple personal key, and it **can push planned workouts to the watch** (N-15) | Adds a third-party dependency and account. Workout sync to the watch has limits (only workouts it created, about one week ahead) |
| **e. Garmin Connect Personal API** | Official read-only API for a person's own data. A personal key, created in Garmin Connect settings, is exchanged for a 24-hour bearer token | Official and allowed for personal use, no password or one-time code, published OpenAPI specification. Activities (search, detail, original FIT file) and health data (HRV, sleep, Body Battery, stress, resting HR, VO2max, HR zones). Activity payloads use the same fields as the Garmin Connect app | Read only: no workout creation, calendar or push to the watch (N-15). No Garmin readiness, training status or acute/chronic load. No push notifications. Some health ranges capped at 28 or 31 days per call. Rate limits undocumented. Key expires after at most one year. Personal use only, not for a multi-user product |
| **d. File import** | Export FIT/GPX files or the full account archive, then upload them | Zero integration risk | Manual friction |

**Decision (2026-11-20, revised the same day):** **(e)** for the POC, with **(d)** as the fallback. It replaces (b), first chosen with its risks accepted, as soon as the athlete obtained a personal key: (e) gives the same data officially and without password handling. All sources sit behind an *activity source* boundary, so (c) or (a) can be added later, for example to push workouts to the watch (N-15), without changing the rest of the system.

## D-4: AI model (revised)

First choice: a local model, compared with a hosted model on the scenario set. Revised on 2026-11-23: the POC uses the Mistral API hosted in the EU, for the reasons, privacy gate and model per task recorded in [ADR 0005](0005-model-provider-and-client.md). A local model remains a later experiment through the same boundary.

## Consequences

- The Python version, 3.14, is pinned in ADR 0004.
- Credentials (platform keys, account tokens) live outside the repository (NFR-P4).
- ADR 0002 (final storage location) stays open for the POC, whose data is local and disposable; for the MVP, it is decided by [ADR 0030](0030-mvp-hosting-on-the-home-nas.md).
