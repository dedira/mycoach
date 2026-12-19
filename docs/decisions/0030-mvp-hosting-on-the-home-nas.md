# 0030: Hosting the MVP on the home NAS

- **Status:** Accepted
- **Date:** 2026-12-15, accepted 2026-12-19
- **Related needs:** N-08, N-09, N-13, N-14, N-20
- **Related:** ADR 0002 (data storage location), ADR 0003 (D-5, runtime; D-6, storage in files), ADR 0008 (concurrent writes), ADR 0009 (access from the phone), ADR 0014 (one entry point, the API), [Deployment](../architecture/deployment.md), NFR-P1 to NFR-P5, NFR-A1, NFR-C1

> **TL;DR**
> - The goal: keep the coach's data off a single computer, and use the app from the phone, at home and away. The athlete stays the only user.
> - Decided: the same Docker image runs on the athlete's NAS, which already runs around the clock, and keeps its data there, as files (A1, B1, D1). An encrypted copy goes off the NAS. The phone reaches it through a private overlay network with a device token, as ADR 0009 recommends, now with the NAS as host (C2). The computer keeps its own data for development and tests.
> - Ruled out: the NAS vendor's own remote access service, which does not relay third-party applications, and the NAS's login, not shown to protect one and costly to wire into the API.
> - Confirmed on the NAS: the Tailscale and backup packages are offered, and its operating system still gets security fixes. Left for the setup: Container Manager, the disk layout, the memory, and the checks that need the app running. See the [checklist](#checklist-on-the-nas).
> - The weak point: the NAS is an older model; the official maintenance of the operating system version it runs is over, and security fixes still ship with no end date announced. The date to watch is when they stop. Nothing is exposed to the internet, and leaving the NAS costs little.

## Context

During the POC, MyCoach runs in Docker on the athlete's computer, on `127.0.0.1` only (ADR 0003, D-5; ADR 0014). The data are JSON and JSON Lines files in `private/` and `data/` (D-6), and every write holds one file lock (ADR 0008). Two limits show up in daily use:
- **One computer holds everything.** The data and the app live on the computer and nowhere else; when it is off, there is no coach.
- **No phone.** The web app is used in the computer's browser; access from the phone was deferred until after the POC (ADR 0009).

The athlete wants an MVP that fixes both: the data in one central place, and the app on the phone, **at home and away**. The MVP is the POC as it stands, plus features not yet decided. Some candidates would need a host running around the clock: activities fetched on a schedule, proactive briefs and debriefs (N-09), notifications.

### The NAS

The athlete owns a two-bay Synology NAS, lightly loaded today: it mainly receives backups. The exact model is kept out of this public record. What matters here, from the vendor's data sheet:
- an x86-64 processor, the same architecture as the image built today (`amd64`);
- 2 GB of memory.

What was checked on the NAS and in the vendor's release notes:
- **Container Manager** (the vendor's Docker package, under that name from DSM 7.2) on this model. Package Center offered the older Docker package under a previous DSM version; whether it offers Container Manager, which runs Compose projects, on the current version is the first check of the setup.
- **The last version of its operating system, DSM.** The vendor's release notes for the model name DSM 7.4 as its last upgradable version, and keep the model on DSM 7.2.2 as its "most suitable version", for "optimal stability": 7.4 is not offered on the device, only as a manual download, and an upgrade cannot be undone ([DSM release notes](https://www.synology.com/en-global/releaseNote/DSM)). DSM 7.2.2 still receives security fixes: its update of November 2026 fixes the same advisories as the latest 7.4.1 update. The NAS stays on the version the vendor keeps it on, upgraded only if those fixes stop.
- The vendor's life cycle policy, updated in October 2026, gives approximate dates that "may be extended" ([policy](https://global.download.synology.com/download/Document/Software/WhitePaper/Os/DSM/All/enu/Software_Life_Cycle_Policy_enu.pdf)):

| Version | General availability | End of maintenance | End of extended life |
| --- | --- | --- | --- |
| DSM 7.4 | June 2026 | June 2028 | None |
| DSM 7.3 (long-term support) | October 2025 | October 2027 | October 2028 |
| DSM 7.2 | June 2023 | December 2025 | None |

The policy's end of maintenance for DSM 7.2 is past, yet the release notes show fixes still shipped for models kept on it: the date to watch is when those fixes stop.

### What the app needs

Measured on 2026-12-15 on the development computer: the image is 223 MB, built for `amd64`. The server, started with empty `data/` and `private/` folders and asked for its read routes and the web app, used about 71 MiB of memory, 83 MiB at its peak, with almost no processor time. Not measured: real data, and a week proposal or a message in progress. Those wait on the model provider over the network, so they should not change the order of magnitude; to measure again on the NAS with real data.

The data are small files, written by one server process. Model calls go to the provider in the EU, so the host needs outbound internet access, not computing power.

### Forces

- **Privacy** (NFR-P1, NFR-P5): health data stay at home where possible; nothing of the app is reachable from the internet without proof that the caller is the athlete.
- **Cost** (NFR-C1): under 10 € a month in total, most of it already spent on the model.
- **Little to maintain:** one maintainer with agents, a setup done once.
- **Replaceable** (NFR-A1, NFR-P2): the host, the network and the storage location can change without touching the code; the data stay in open formats (NFR-P3).
- **Development stays on the computer:** the computer keeps building and testing the app locally, with its own data.

Five sub-decisions are independent and are decided separately: where the data live (A), where the app runs (B), how the phone reaches it (C), whether a database is needed (D), and how long the NAS can last (E).

## Options considered

### A. Where the production data live

1. **On the NAS, with an encrypted copy off the NAS.** `private/` and `data/` live in a shared folder of the NAS, mounted into the container.
   - Pros: the NAS runs around the clock and is already owned (0 €); data stay at home; the NAS's two disks survive one disk failure, if the volume is mirrored (to check).
   - Cons: the NAS is today the athlete's backup target, so the coach's data have no copy anywhere else unless one is set up: two mirrored disks protect against a dead disk, not against a deletion, ransomware, theft or fire (ADR 0002). The copy needs a second place: a personal cloud account, encrypted before it leaves the NAS (Synology's Hyper Backup, offered on this NAS, backs up to cloud targets; its encryption is set up and checked during the setup), or an external disk kept elsewhere.
2. **On the computer, as today.**
   - Pros: nothing to do.
   - Cons: the very limit to fix; the phone needs the computer on.
3. **In a personal cloud account.**
   - Pros: always reachable.
   - Cons: health data at a third party; the app, wherever it runs, writes through a sync client or an API, where the file lock of ADR 0008 does not hold.

**Development and tests:** whatever the location, the computer keeps its own `data/` and `private/` for local runs and tests, and never mounts the production folders. A copy of the production data for a local check is taken on purpose, as a copy, and written back never.

### B. Where the app runs

1. **On the NAS, in Container Manager**, from the same image.
   - Pros: the NAS runs around the clock, so the app answers whenever the phone asks, and a scheduled job can run (a future feature); the data folders are local disks for the container, so the file lock behaves as on the computer; the image needs no change, the processor having the same architecture; Container Manager runs Compose projects (to check during the setup), so `compose.yaml` stays the single description.
   - Cons: the image is built on the computer and carried to the NAS (an image archive copied over the network, or a private registry); the NAS's user and group ids differ from the computer's, so `MYCOACH_UID` and `MYCOACH_GID` are set to the owner of the shared folder; the NAS's time zone must be the athlete's, since "today" is read from it.
2. **On the computer, with the data on a network share of the NAS** (SMB or NFS).
   - Pros: no software on the NAS.
   - Cons: the computer must stay on for the phone, which defeats the goal; whether the operating system's file lock of ADR 0008 is exclusive across a network share depends on the protocol, the client and the server, and is not known here (a lock was already found not exclusive on Docker Desktop bind mounts); a share that drops mid-write leaves a partial state.
3. **In a virtual machine on the NAS** (Virtual Machine Manager).
   - Pros: isolated from DSM; any Linux distribution, Docker inside.
   - Cons: a whole operating system to keep up to date; a large share of 2 GB of memory taken by the guest.
4. **On a small rented server.**
   - Pros: always on, reachable, maintained hardware.
   - Cons: a monthly cost against a tight budget (NFR-C1); health data at a hosting company; a server exposed to the internet to keep secure.

### C. How the phone reaches the app, at home and away

ADR 0009 split this into four parts: the network path, the certificate, the proof that the caller is the athlete, and where HTTPS ends. Only the host changes here.

1. **QuickConnect, the NAS vendor's remote access service.**
   - Pros: nothing to install.
   - Cons: Synology states that it supports its own packages and mobile applications, and excludes "all third-party services and applications", services that need an IP address or a domain name, and web services run by Web Station ([Synology Knowledge Center](https://kb.synology.com/en-us/DSM/tutorial/Which_services_support_QuickConnect)). A MyCoach container is a third-party application: QuickConnect cannot reach it. The NAS's login does not protect it by itself either: DSM's reverse proxy filters by address, and does not check who the caller is (see C4).
2. **The overlay network of ADR 0009 (Tailscale), installed on the NAS.** The NAS joins the athlete's private network; `tailscale serve` on the NAS gives HTTPS with a certificate for its `ts.net` name and forwards to the container, published on the NAS's loopback address only; the API checks a device token on every request.
   - Pros: everything ADR 0009 gave: nothing open on the router, the same address at home and away, a certificate every phone trusts, so the app installs on Android; free personal plan; the API protects itself whatever the network.
   - Cons: those of ADR 0009 (a third party coordinates the network and sees which devices join, never the traffic; the machine name appears in public certificate logs, so it is neutral). The NAS's Package Center offers a Tailscale package; whether `tailscale serve` works there is checked during the setup.
3. **DSM's reverse proxy with a domain name and a port open on the router.** DSM obtains a public certificate (Let's Encrypt) for a domain or a Synology DDNS name and forwards to the container; the device token protects the API.
   - Pros: no extra network product; no app on the phone besides the browser.
   - Cons: the NAS, which holds the athlete's backups, is exposed to the internet, on an operating system version whose official maintenance is over and whose security fixes may stop at any time; the health data API is protected by the token alone; the router's configuration depends on the athlete's internet box.
4. **DSM's login reused through a single sign-on server** (Synology's SSO Server package, if it fits).
   - Pros: one login, already known.
   - Cons: not checked: whether it can protect a third-party container, and how; the API would need a sign-on flow and sessions, several days of work for one user; ties the API's security to one vendor (NFR-A1); still needs one of the network paths above for access away from home.
5. **A public tunnel** (Cloudflare Tunnel, Tailscale Funnel).
   - Pros: no app on the phone.
   - Cons: as in ADR 0009, the health data API exposed to the whole internet, out of proportion for one athlete.

### D. A database or files

1. **Keep the files**, as today (D-6).
   - Pros: one server process writes, a few megabytes of data, every read is a whole file or a short log; open, readable formats (NFR-P3); a backup is a copy of two folders; nothing to migrate.
   - Cons: a query across many records means reading files; two processes writing the same files rely on the lock (ADR 0008).
2. **An embedded database (SQLite)**, in the same data folder.
   - Pros: transactions, queries, one file.
   - Cons: a migration of every store, for no need met today; not human-readable; a database file on a network share is unsafe, so it ties the app to local disks anyway.
3. **A database server on the NAS** (MariaDB, offered by DSM, or PostgreSQL in a container).
   - Pros: real concurrency, queries.
   - Cons: a second service to run, secure, back up and upgrade; memory taken on a 2 GB machine; a migration of every store; for one user, nothing it brings is needed.

The athlete's question was where the data live, not how they are stored: centralising them is answered by A, whatever the format.

### E. How long the NAS can last

- **Operating system:** the NAS stays on DSM 7.2.2, the version the vendor keeps the model on; its official maintenance ended in December 2025, and security fixes still ship with no end date announced. The date to watch is when they stop: then the NAS moves to DSM 7.4, the model's last version, maintained until about June 2028, or the app leaves the NAS.
- **Memory:** 2 GB, expandable; the app took about 83 MiB at its peak in the measurement above.
- **Leaving it:** the app is one image and two folders of files; the overlay network and the token do not depend on the host. Moving to another machine means copying the folders, starting the same Compose project and joining the new machine to the overlay network.

## Recommendation

**A1, the data on the NAS with an encrypted copy off the NAS; B1, the same image in Container Manager on the NAS; C2, the overlay network and its certificate on the NAS, with the device token of ADR 0009; D1, the files stay.**

- It meets both goals: the data are no longer on the computer only, and the phone reaches the app at home and away, with nothing open on the router.
- It costs nothing more: the NAS is owned, the overlay network's personal plan is free, and the encrypted copy is expected to fit a free cloud tier (the size of `data/`, which grows with each activity fetched, is to measure).
- It changes almost no code: the image, the Compose file and the stores stay, with an override file on the NAS; the device token, already planned by ADR 0009, is the one addition.
- It keeps the NAS off the internet, which matters for an operating system version whose security fixes may stop at any time (E).
- It keeps every way out open: the image runs on any x86-64 host with Docker, and the files move as they are.

Fallbacks, for each check of the [checklist](#checklist-on-the-nas) that fails (B2 stays rejected, since the computer would have to stay on):
- Container Manager missing or without Compose projects (1): the containers are started with the `docker` command from the same image and settings, written in a script beside the project; if no container runtime is available, B3 (a virtual machine) runs the image, at the price of more memory and an operating system to maintain, then B4.
- The image does not start from the Compose project on the NAS (6): a missing time zone file is replaced by the `TZ` variable set to the athlete's zone; a missing folder is created by its owner before the start, as `mise run start` does on the computer.
- Too little memory (2, 8): the NAS's memory is expanded, then B4.
- `tailscale serve` gives no HTTPS on the NAS (3, 9): Tailscale's certificate is served by a reverse proxy in front of the container (DSM's own, or a Caddy container), still reached through the overlay network only; C3 is the last resort, with the token and one port open on the router, a risk to weigh against the end of the NAS's security fixes.
- No encrypted copy off the NAS (4), or a copy too large for its target: the copy is encrypted before it leaves the NAS by another tool, or kept on an external disk stored elsewhere; the coach's data never live without a copy.
- A volume not mirrored (5): the copy off the NAS becomes daily, and mirroring is planned with the next disk change.
- No write access for the container (7): the shared folder gets a dedicated owner whose ids the container uses.

## Checklist on the NAS

Done before acceptance:
- The NAS runs DSM 7.2.2 (seen on 2026-12-18), the version the vendor keeps the model on, with its latest security update.
- Package Center offers a Tailscale package and Hyper Backup.

Checked during the setup; a failed check falls back as the recommendation says. Results of the NAS setup on 2026-12-19 ([NAS setup](../operations/nas-setup.md)):
1. Container Manager installs and runs Compose projects. Done: installed, with its Project view.
2. The memory installed leaves room for the app. Done: 2 GB installed, against about 83 MiB used by the app at its peak; the free memory is read again at the first start (8).
3. `tailscale serve` on the NAS gives HTTPS to a container published on the loopback address. Done for a service of the NAS: the phone, on the mobile network, opened it over HTTPS with a valid certificate; the container is checked at the first start.
4. Hyper Backup makes an encrypted copy of the shared folder to a target off the NAS. Postponed (issue #206), to be done before the data move.
5. The volume holding the shared folder is mirrored across the two disks, and the encrypted copy's size fits its target. Mirrored: done; the copy's size with 4.
6. The image built on the computer, carried to the NAS, starts from the Compose project there without a build context, with every bind mount present (the time zone file of the host included).
7. The container, run with `MYCOACH_UID` and `MYCOACH_GID`, creates, locks and rewrites files in the mounted `data/` and `private/` folders, whose access the NAS controls with its own lists.
8. The image, started on the NAS with a copy of the real data, answers its routes and proposes a week; its memory then stays well under what the NAS has free.
9. On the phone, away from home's Wi-Fi, the app opens on the `ts.net` address and Chrome offers to install it.

## Decision

Accepted by the athlete on 2026-12-19: the recommendation, A1, B1, C2 and D1. The checks left in the checklist are done during the setup. Accepting it did not open the MVP's build by itself: the build phase was then open for the POC only (ADR 0003, D-1); the NAS's own settings (packages, shared folder, Tailscale, backup) need no change to the repository, but what the setup adds to it (the device token, the Compose override file, the mise task carrying the image) is MVP build work, opened on 2026-12-19 by [ADR 0031](0031-open-the-build-phase-for-the-mvp-hosting.md).

## Consequences

- ADR 0003's D-5 (the runtime is the athlete's computer) is superseded for the MVP; the computer stays the development and test host.
- ADR 0002 gets its answer for categories B and C: the NAS, with an encrypted copy off it. Category A stays read from the watch platform; category E, the secrets in `.env`, lives on the NAS beside the Compose project, readable by its owner only, never in the image.
- ADR 0009's recommendation is kept, with the NAS in place of the computer: Tailscale and `tailscale serve` on the NAS, the device token in the API.
- The image is built on the computer, where `mise run ci` checks it, and carried to the NAS; a mise task wraps the transfer and the restart, and the docs describe the setup on the NAS once. The NAS has no source tree, so a Compose override file there starts the carried image instead of building it; `compose.yaml` itself stays as it is.
- The Compose file keeps publishing the API on the loopback address only; on the NAS, `MYCOACH_UID` and `MYCOACH_GID` name the owner of the shared folder.
- One server per data folder, as today: the computer never runs against the NAS's folders.
- To revisit: before the end of the NAS's security updates, and when a future feature needs more than the NAS gives. Activities fetched on a schedule and proactive messages (N-09) fit this host, which runs around the clock; how they are scheduled and how notifications reach the phone are decided with those features.
