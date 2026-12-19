# 0031: Open the build phase for the MVP's hosting

- **Status:** Accepted
- **Date:** 2026-12-19
- **Related needs:** N-08, N-09, N-13, N-14, N-20, the needs of the hosting it opens (ADR 0030)
- **Related:** ADR 0001 (a build phase needs a decision record), ADR 0003 (D-1, the build phase opened for the POC only), ADR 0009 (access from the phone), ADR 0030 (hosting the MVP on the home NAS), [POC definition](../poc/poc-definition.md), [NAS setup](../operations/nas-setup.md)

> **TL;DR**
> - The build phase, open for the POC only, now also covers the MVP's hosting: what it takes to run the product on the home NAS and use it from the phone, as decided in ADR 0030.
> - That is: the device token checked by the API, the deployment to the NAS, the first start there, the move of the data, and the app installed on the phone.
> - Every other MVP feature (activities fetched on a schedule, notifications, anything not yet decided) still needs its own decision record before it is built.

## Context

ADR 0003 (D-1) opened the build phase for the POC only, and AGENTS.md forbids building beyond the POC scope without a decision record. ADR 0030 decided, on 2026-12-19, to host the MVP on the home NAS, reached from the phone at home and away. The NAS side is set up: the container package, the shared folder and its snapshots, remote access through the private overlay network, with HTTPS checked from the phone ([NAS setup](../operations/nas-setup.md)). What remains needs changes to the repository, outside the POC scope:
- the device token of ADR 0009, checked by the API on every route but health;
- a way to run the image built on the computer on the NAS, which holds no source tree;
- the move of the athlete's data from the computer to the NAS;
- the app installed on the phone.

The MVP is the POC as it stands plus features not yet decided. The POC's evaluation against its go criteria is not recorded in the repository; the hosting adds no coaching capability, so opening it does not depend on that verdict.

## Options considered

1. **Keep the build phase for the POC only.**
   - Pros: nothing changes.
   - Cons: ADR 0030 cannot be carried out; the NAS stays prepared and unused, and the phone without the app.
2. **Open the build phase for the whole MVP.**
   - Pros: no further record for each feature.
   - Cons: the MVP's features are not decided yet; opening them blindly drops the rule that keeps the scope in check.
3. **Open it for the MVP's hosting only**, each other MVP feature opened by its own record.
   - Pros: exactly what ADR 0030 needs; the scope stays explicit.
   - Cons: one more record per MVP feature.

## Decision

Option 3, decided by the athlete on 2026-12-19. The build phase is open for the POC, and for the MVP's hosting as ADR 0030 defines it:
- the device token in the API (ADR 0009, 3.2);
- the Compose override file used on the NAS and the mise task that carries the image there and restarts it;
- the first start on the NAS and `tailscale serve` in front of the app;
- the move of the data from the computer to the NAS, once the encrypted copy off the NAS exists;
- the app installed on the phone.

Acceptance scenarios for the behaviour the repository can test, such as the device token and what the web app needs to be installed, are tagged `@active`, the product's scope, and run by functional tests. The steps on the NAS (the first start, the data move, the app installed on the phone) cannot run in the test's process: they are checked by hand against ADR 0030's checklist, and their results recorded there.

## Consequences

- AGENTS.md's project phase names this record beside ADR 0003.
- ADR 0003's D-1 points here for the MVP's hosting, and ADR 0030's decision names this record as the one that opens its build.
- The build issue template offers this scope beside the POC's.
- Building any other MVP feature starts with its own decision record.
