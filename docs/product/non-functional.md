# Non-functional requirements

Expressed as qualities, independent of any technology choice.

## Safety (highest priority)
- **NFR-S1.** The coach never presents itself as a medical professional and never
  diagnoses.
- **NFR-S2.** When uncertain or when a pain or red flag is present, the coach chooses the more conservative option.
- **NFR-S3.** Safety rules (e.g. load-increase limits, pain handling) are explicit,
  documented, and cannot be overridden by conversational drift.
- **NFR-S4.** The coach does not invent data. A missing value is shown as missing.

## Explainability and control
- **NFR-E1.** Every plan or adaptation decision can be traced to its inputs and rationale.
- **NFR-E2.** The athlete can override any decision and inspect/edit the coach's memory.

## Privacy and data ownership
- **NFR-P1.** Health and training data are personal and sensitive. They are collected only when needed.
- **NFR-P2.** The location of data (local, self-hosted or cloud) is an open decision (Q-07). Whatever is chosen must be documented and reversible.
- **NFR-P3.** Full export in open, human-readable formats.
- **NFR-P4.** Secrets, credentials and personal data never live in the repository. It is private for now but intended to become public (Q-14), so the rule applies from day one.
- **NFR-P5.** Data sent to an external service is limited to what the task needs, carries no direct identifier (name, birth date, location trace), and never goes to a service that may use it for training.

## Portability / agnosticism
- **NFR-A1.** No hard dependency on a single device vendor, data platform, AI model provider, or agent framework. Each is reached through a replaceable boundary.
- **NFR-A2.** Coaching knowledge (methodology, rules, prompts or equivalent) is stored as versioned, readable artefacts in the repository, separate from any runtime.

## Cost
- **NFR-C1.** Monthly running cost stays **below 10 €/month**, including hosting, AI usage and third-party services. This is a strong design constraint (see Q-21): it favours existing hardware, free tiers where NFR-P5 allows them, and sparing AI usage, such as reserving deep reasoning for weekly planning and keeping daily messages lightweight.
- **NFR-C2.** Cost is observable, broken down by component.

## Reliability and timeliness
- **NFR-R1.** Proactive messages arrive in time to be useful: a brief before the session, a debrief within hours.
- **NFR-R2.** The coach degrades gracefully when the data source is unavailable and falls back to asking the athlete.
- **NFR-R3.** Recovery metrics are optional inputs. Every decision must remain valid without them.

## Quality of coaching
- **NFR-Q1.** Plans follow recognised endurance-training principles (progressive overload, periodisation, recovery, specificity, taper).
- **NFR-Q2.** Coaching behaviour is testable: journeys in [user-journeys.md](user-journeys.md) can be replayed as evaluation scenarios.

## Usability
- **NFR-U1.** Daily interaction takes less than one minute of the athlete's time.
- **NFR-U2.** Messages are concise. Depth is available on demand.
