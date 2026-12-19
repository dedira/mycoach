# Architecture

How MyCoach is built: what runs today, what is planned, who calls whom, where the data lives, and what is left to a language model. For contributors and agents who need the whole picture before changing code.

> **TL;DR**
> - Today MyCoach is one Python server, the API, which also serves the web app, run in Docker on the athlete's own computer ([ADR 0014](../decisions/0014-api-only-entry-point.md)). It reads Garmin, keeps everything in files, and calls Mistral in the EU for language tasks only.
> - Code computes, checks and schedules; models extract facts from messages and propose training weeks, and every proposal is checked by code before anyone sees it.
> - The web app is a React single-page app over a FastAPI JSON API; its daily view on the computer is built, the phone screens are planned ([ADR 0006](../decisions/0006-web-app-technology.md), [ADR 0007](../decisions/0007-back-end-api.md)).

## Status of what is described

Every element is marked with its status, so nothing planned reads as existing.

| Mark | Meaning |
| --- | --- |
| **Built** | On `main`, with the module, command or file named |
| **Planned** | Not built; the page names the decision or open question that governs it |

## Pages

Read them in this order; each answers one question.

| Page | Question it answers |
| --- | --- |
| [Context](context.md) | Who and what does MyCoach talk to? |
| [Deployment](deployment.md) | What runs where, today and tomorrow? |
| [Back-end modules](backend-modules.md) | How is the Python code split, and what may import what? |
| [Language model](language-model.md) | How does MyCoach call Mistral, safely and within budget? |
| [Data](data.md) | Which files hold what, and what is private? |
| [Flows](flows.md) | What happens, end to end, in the main uses? |
| [Front end](frontend.md) | What will the web app need, and what is left to decide? |
| [Responsibilities](responsibilities.md) | Which component does what, by code or by model? The logical, technology-free view: it also names components not built yet |

## Where the decisions are

The pages describe the result; the reasons and alternatives live in the decision records: [ADR 0002](../decisions/0002-data-storage-location.md) (storage location, the computer for the POC, accepted for the MVP by ADR 0030), [ADR 0003](../decisions/0003-poc-technical-choices.md) (POC choices), [ADR 0004](../decisions/0004-development-tooling.md) (tooling and Docker), [ADR 0005](../decisions/0005-model-provider-and-client.md) (model provider and gateway), [ADR 0006](../decisions/0006-web-app-technology.md) (web app technology, accepted), [ADR 0007](../decisions/0007-back-end-api.md) (back-end API, accepted), [ADR 0008](../decisions/0008-concurrent-writes.md) (concurrent writes, accepted), [ADR 0009](../decisions/0009-phone-access.md) (access from the phone, deferred for the POC, accepted for the MVP by ADR 0030), [ADR 0010](../decisions/0010-web-routing-and-data-fetching.md) (web app routing and data fetching, accepted), [ADR 0011](../decisions/0011-web-ui-components.md) (web app components and styling, accepted), [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md) (hosting the MVP on the home NAS, accepted), [ADR 0031](../decisions/0031-open-the-build-phase-for-the-mvp-hosting.md) (the build phase opened for the MVP's hosting, accepted); the front-end toolchain is decided in ADR 0004 (accepted).

These pages change in the same pull request as the code that would contradict them.
