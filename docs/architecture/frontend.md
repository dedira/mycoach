# Front end

What the web app must offer, and what is left to decide. Its toolchain, its serving by the API and the daily view on the computer are built, the phone screens and onboarding are not; the contract with the back end is partly built.

> **TL;DR**
> - **Planned:** a web app served from the athlete's own computer: used in its browser during the POC, from the phone after it ([ADR 0009](../decisions/0009-phone-access.md)).
> - Its technology is decided in [ADR 0006](../decisions/0006-web-app-technology.md): a single-page app in TypeScript with React, installable on the phone; its router and data fetching in [ADR 0010](../decisions/0010-web-routing-and-data-fetching.md): React Router and TanStack Query; its components and styling in [ADR 0011](../decisions/0011-web-ui-components.md): shadcn/ui with Tailwind CSS. The API it calls, a versioned JSON API built with FastAPI, is decided in [ADR 0007](../decisions/0007-back-end-api.md).
> - It adds no coaching logic: it calls the API, the product's only entry point ([ADR 0014](../decisions/0014-api-only-entry-point.md)).
> - **Built:** the app's folder `web/` with its toolchain and typed API client, built into the image and served by the API at the root; the router, the query client, the components, and the daily view on the computer (the week with each session's brief, the activities and their efforts, fetching activities, and the coach's tabs: chat, memory, recorded facts). The phone screens and onboarding are Planned.

## Needs it serves

| Need | What the app must do |
| --- | --- |
| N-08, NFR-E2 | A chat in text, voice through the phone keyboard; see and correct what the coach remembers |
| N-09 | On opening, show what is due: the brief, the pending debrief or the weekly review (pull, no notifications in the POC) |
| N-20 | A simple view of the week, sessions by day with their zone and description |
| N-07, NFR-U1 | Rate a session or report how one feels in a few seconds; daily use under a minute |
| NFR-P1, NFR-P5 | Keep data on the athlete's computer; send nothing to a third party beyond what the back end already sends |
| NFR-U2 | Short messages, depth on demand |

## Screens (the daily view Built, the others Planned)

```mermaid
flowchart LR
    today["Today<br/>what is due: debrief, brief, review"]
    chat["Chat<br/>messages and answers"]
    week["Week<br/>planned sessions, checks"]
    memory["Memory<br/>what is remembered, proposals to accept"]
    facts["Recorded facts<br/>remove a mistake"]

    today --> chat
    today --> week
    chat --> memory
    chat --> facts
    week --> chat
```

The daily view (Built, at `/`) holds the daily use in one view on the computer, after the prototype in `docs/prototype/` (ADR 0019): the current week on top, then the activities table beside the coach's three tabs (Chat, Memory, Recorded), stacked on a narrow window. Its parts:

| Part | What it shows | From the API |
| --- | --- | --- |
| Weekly load | First on the daily view: for the current calendar week and the twelve before, one chart with two axes, the systemic load done on the main (left) axis and the distance on foot done on the second (right) axis, each a line of its own colour and point shape against the target of the week's latest plan, the dashed line of the same colour, broken over the weeks without plan; the current week's points hollow, said in progress; a "?" above the load of a week short of sessions of unknown effort; the values kept in a table for screen readers; no threshold drawn | Built: `/load/weeks` (AC-218, AC-319, ADR 0025), verified in a browser |
| Today | Below the weekly load, the brief of the day: today's sessions in the latest version of the week, each with its band and zone, length, why it is there and how to run it, and whether it is planned, done or skipped; today's commitments; what was done and announced today; the week's intent. A session still planned is said done with its effort in one tap, skipped, or replaced by something else, which opens the chat with "Today, instead: " to complete; a tap names the version it came from | Built: `/today` (its `brief`), `POST /today/sessions/done` and `/skip` (AC-300, AC-315 to AC-317, ADR 0024), verified in a browser |
| Week | The goal of the week (its energy system, general or for one sport, and the coach's summary; a plan made before goals existed says it has none), each day's planned sessions and fixed commitments with the effort band of their zone, the length and distance of each session, the brief of each session from today on (its description), whether the week passes every rule, Replan this week and Plan next week, each followed until its job ends; once replanned, the days changed are marked and the coach's reason is shown, a replanning the coach asked for by itself after a change included, found through the latest one read again after each change, and one already pending when the view opens followed without saying who asked for it; which version is the plan and who made it, and Restore previous version once there is an earlier one, with the rules that keep it aside when it breaks one now | Built: `/weeks/current`, `/week-replans`, `/week-replans/latest`, `/weeks/current/restore`, `/week-proposals`; the goal is written by the planner (AC-1000, ADR 0021); replanning by itself and restore (AC-122, ADR 0022) |
| Activities | Every recorded activity, newest first, 20 a page, with its date, name, duration, distance and effort badge: the band and effort the coach counts, an icon for its source (heart rate, power, pace or speed, rated by the athlete) or Unknown, the effort that counts outlined in its band colour; when power, pace or the athlete's rating counts, the effort the heart rate gives is shown beside it, in its band colour, said not to count; a legend of the bands and sources on top. Tapping the badge of an activity a rating can reach opens the ten efforts; a tap records the effort at once, without a model, replacing an earlier one; a tap whose answer may have been lost goes again under its identifier when the same effort is tapped, even after its scale was closed or the page turned, unless the activity was rated otherwise since; a trash button per row removes the activity with its efforts, "Undo" offered for ten seconds | Built: `/activities?page=`, `POST /efforts`, `POST /activities/{activity_id}/removal` and `/restore` (AC-308, AC-310, AC-312, AC-313, AC-318, ADRs 0015, 0020 and 0023); verified in a browser by AC-308, AC-312, AC-313, AC-318, AC-320 and AC-710 |
| Water-polo sessions | In the activities table: an "Add a water-polo session" button opens a form with the day (today by default, never after), practice or match, the duration (started from the latest one, moved by 5 minutes) and the ten efforts, a duration over three hours saved only once confirmed; the water-polo sessions added or told in the chat listed as rows with a "reported" badge; from each row, the duration and effort corrected, or the session removed with "Undo" for ten seconds | Built (ADR 0026, AC-324 to AC-333) |
| Chat | The first of the coach's tabs, as below, opening on the debrief question when activities wait for their effort; every tab stays mounted, so a message being written or followed is kept | Built: `/messages`, `/today`; the question verified in a browser by AC-306 and AC-307 |
| Memory | A tab named with the count of proposals waiting, or a question mark when the memory could not be read: the proposals, to accept or reject; what is remembered of the week | Built: `/memory`, `/memory/proposals/.../accept` and `/reject` |
| Recorded | A tab: the six most recent facts, each removable as listed | Built: `/facts`, `/facts/removals` |
| Header | Today's date, the weeks left before the next A race, the days left in its last week, or race day with the race's name and no phase, or that none is ahead, and the phase of the season today is in (base, specific build, taper, recovery or transition) until its last day, counted by the API around the A races with the lengths of `rules/season-phases` | Built: `/season` (AC-321 to AC-323), verified in a browser |
| Fetch activities | Above the activities table: a Fetch since date, empty for the last 28 days, and a button that fetches from the activity platform, says while it runs, then how many activities came, over which days, and how many were set aside for impossible measurements, or why it failed in the API's words; a fetch still running when the view opens is found again with `/fetches/latest` and followed, the button disabled until it ends; once it succeeds, the activities, the week and the debrief question are read again | Built: `/fetches`, `/fetches/latest`, `/fetches/{job_id}`; verified in a browser by AC-706, AC-707, AC-708 and AC-710 (a refused key is said, naming the activity source and the step) |

The weekly review of the coach joins the view when it is built. An unknown address shows a way back.

The profile page (Built, at `/profile`, reached from the Profile link of the header) shows what the coach reads about the athlete, read-only, in eight sections in this order: Profile, Morphology (weight), Performance (maximal, resting and lactate threshold heart rate, threshold power, maximal aerobic speed, date of the tests), Training zones (each zone by number and name, with its running and cycling heart rate, speed, pace and power ranges as the API computes them; a system without its references says what it needs), Goals (the target races), Constraints and availability (commitments, availability by day, facilities, preferences), Health and Interaction preferences. A value not written is said missing with what it is used for, and nothing shown in its place; a file that cannot be read is named in its section, and the others still show; Profile, Health and Interaction preferences say nothing the coach reads is recorded there yet. It reads `/profile` (AC-1100 to AC-1102, AC-1120 and AC-1122, ADR 0027), each verified in a browser; AC-1121 comes with the Performance edit. The Morphology section is edited in place: Edit opens its form, Save sends `PUT /profile/morphology` and shows the profile the API answers, a refused weight or a file the coach cannot read is said in the form, Cancel closes it without a call (AC-1105, AC-1106, AC-1123). The Performance section shows each reference with the day it was tested and the coefficient set; its form types each reference with its day, today for a reference typed new and the recorded day otherwise (none for a heart rate recorded without one), the coefficient set from a list, and a reference left empty is removed; a reference typed without its day, or heart rates without their coefficient set, cannot be saved, and a refusal is said in the form (AC-1107 to AC-1109, AC-1121). The other sections get their form with their issue.

Chat (Built, the first of the coach's tabs) opens on the coach's debrief question when recent activities wait for their effort, above the conversation rather than among its messages, since the API keeps no message of the coach to place it among (chosen when building it; the athlete may move it): the single question and an example answer, read from `/today` and read again once an effort is tapped, a fact removed, activities fetched or a message processed. It then shows the last message sent, found again with `/messages/latest`, then adds each message sent from it. A message shows at once; the screen polls its job every second until it ends, then shows the facts recorded, the changes proposed to remember (accepted in the Memory column) and those not proposed with why, or what to do when the coach could not process the message. A message that could not be sent is sent again under the same identifier while its words are the same, so it is never processed twice; other words make a new message, and so does an identifier the server already gave to another job. A job is asked about again while the server is busy, away or answers without a problem, as a restarting proxy does; it stops being asked about once the API answers a problem that will not pass by itself, such as a job it does not know. A send refused because another job holds its identifier says so, and is sent next under a new one. When no answer came to a send, the message may already be with the coach: it is remembered for the browser tab's session until a send succeeds, even after leaving the chat or reloading, its words always go back under its identifier, and other words warn that they make a new message. A finished exchange is never read again. Following a link, even to the screen shown, reads again what failed to be read. Once a message is processed, what is due today, the memory, the recorded facts and the week are read again. The API keeps no list of past messages: the chat shows only the last one before the screen opened. Decided by the athlete on 2026-11-27: enough for the POC, the history of past messages comes after it.

Each screen maps to routes of the API: the weekly load to `/load/weeks`, Today to `/today`, `/today/sessions/done` and `/today/sessions/skip`, Chat to `/messages` and, for the debrief question, `/today`, Week to `/weeks/{week}`, `/weeks/{week}/restore`, `/week-replans` and `/week-proposals`, Memory to `/memory` and its proposals, Recorded facts to `/facts`, the profile page to `/profile`.

## Toolchain and serving (Built)

The app lives in `web/`: React and TypeScript in strict mode, built by Vite, linted by ESLint with typescript-eslint, the React hooks rules and the TSDoc rules, formatted by Prettier, tested by Vitest with React Testing Library and Mock Service Worker ([ADR 0004](../decisions/0004-development-tooling.md), front-end toolchain). Node and pnpm are pinned by mise; pnpm installs from the committed lockfile, runs no dependency install script and refuses a version published less than a day ago.

| Element | Where | What it does |
| --- | --- | --- |
| API client | `web/src/api/client.ts` | A typed `fetch` client (openapi-fetch) over the types generated from `docs/api/openapi.json` into `web/src/api/schema.d.ts`; the git hook fails when they are stale |
| Development server | `mise run web:dev`, `127.0.0.1:5173` | Live reload; forwards `/api` to the API server on `127.0.0.1:8000`, so the app calls the same origin as once served. When the API is stopped, the forwarding answers an empty error, shown as a failure of the server rather than "cannot be reached" |
| Build | `mise run web:build`, `web/dist/` | Static files; the Docker image builds them in a Node stage and keeps no Node |
| Serving | `api.web`, `MYCOACH_WEB_DIR` | The API serves the built app at every path outside `/api`: a read of a path that names no file opens its entry page, checked again on each visit, except a missing file of the build, under `assets/` or at the root such as the icon, which is not found; unavailable while the app is rebuilt; a write is refused; under `/api` the API routes, redirects and refuses requests as without the app. The server does not start without a built app |
| Checks | git hook, `mise run web:check`, CI | Lint, format, type check, API types current, tests |
| Components and styling | `web/src/components/ui/`, `web/src/styles.css` | shadcn/ui components written into the repository, Tailwind CSS 4, Radix primitives, Lucide icons, the Inter font served with the app; one colour per effort band ([ADR 0011](../decisions/0011-web-ui-components.md)) |
| Routing and data | `web/src/App.tsx`, `web/src/api/queryClient.ts` | React Router picks the screen from the address; TanStack Query reads the API through hooks typed by the contract (openapi-react-query), keeps data fresh for 30 seconds, sends requests even when the device says it is offline (the server is on the same computer), and tries a failed read again, twice at most, only when the server was busy, a service was away or the server could not be reached; an error answer without a problem is said as a failure of the server, never retried at once; while a slow job is followed, or the last job is looked for, a failure that may pass (busy, a service away, no answer, an answer without a problem) is not shown and the read is asked again at the next poll, and only a problem that lasts is shown; after two such failures in a row since the last answer, the button says the coach cannot be reached for now and keeps trying; a button whose new start failed shows that failure alone, not what its previous job gave; a fetch refused because other days are being fetched follows that fetch instead, as if asked for here; a failed read is told once, by one card, even when several cards show it: why, when nothing could be read, or that what is shown may be out of date, when an earlier answer still shows; a screen that fails while shown keeps the header and says why ([ADR 0010](../decisions/0010-web-routing-and-data-fetching.md)) |

## Contract with the back end (partly Built)

The app talks to the back end through the versioned JSON API of [ADR 0007](../decisions/0007-back-end-api.md), which a phone app could use too, with a client generated from its OpenAPI document. It offers every operation of the product; the commands that offered them first were removed ([ADR 0014](../decisions/0014-api-only-entry-point.md)):

| Operation | Routes |
| --- | --- |
| Send a message, get what was recorded and proposed | `POST /messages`, then its job |
| Get what is due today | `GET /today` |
| Get a week and its checks; replan this week, or follow the replanning the coach asked for by itself; restore the previous version; ask for next week | `GET /weeks/{week}`, `POST /week-replans`, `GET /week-replans/latest`, `POST /weeks/{week}/restore`, `POST /week-proposals` |
| Get the memory; accept or reject a proposal | `GET /memory`, `POST /memory/proposals/{proposal_id}/accept` or `/reject` |
| Rate, or rate again, the effort of a recorded activity | `POST /efforts`, safe to send twice under one tap identifier; the latest effort wins (ADR 0020); from the badge of the activities table |
| Remove a recorded activity with its efforts, or undo it | `POST /activities/{activity_id}/removal`, `POST /activities/{activity_id}/restore`, each safe to send twice (ADR 0023); from the trash button of the activities table |
| List and remove recorded facts | `GET /facts`, `POST /facts/removals` |
| Get the load | `GET /load`, which names the heart rate profile file while it is missing |
| List the recorded activities | `GET /activities?page=`, newest first, 20 a page, with each effort, its source and whether a rating can reach it |
| Fetch new activities | `POST /fetches`, the last 28 days or the days given; the Fetch since date and the Fetch activities button of the daily view |
| Restore an earlier version of the week | none yet (issue #96; AC-113 and AC-114 deprecated by ADR 0018) |
| Onboarding: confirm the profile, goals and constraints | none yet (AC-001 to AC-003) |

The back end returns typed records, built by the application layer, so the app formats and never computes: what is due today carries the efforts each level covers, and a planned week the level of each zone, so the app can colour an effort or a session by its level as the coach counts it (Planned: no screen reads them yet). Built so far: the reads (what is due today, the load, a week and its checks, the memory, the recorded facts), accepting or rejecting a memory proposal by its whole identifier, removing facts sent back as listed (their `index` and `fact`), and the slow operations as jobs the app polls until they succeed or fail, and finds again with `.../latest` when the screen is reopened: proposing next week, fetching the activities of a window of days (the last 28 when none is given, up to today and a year at most; asking again for the same days while they are fetched answers that fetch, other days are refused with a conflict until it ends; `/fetches/latest` answers the last fetch whatever its days, and the view names them), and sending a message, which is saved at once under an identifier the app gives it and processed after the ones before it; each write is safe to send twice, as a double tap or a retry does: a decision made again the same way changes nothing, and a fact no longer where it was listed stops the removal with a conflict; an error answers with a `kind` the app can act on (`not_found`, `conflict`, `busy`, `unavailable`, `budget_spent`, `upstream`, `invalid`, `configuration`, `internal`) and a `detail` to show; every error, a request the contract refuses and a bug included, has that shape, and a configuration problem or a bug keeps its message in the server log.

## Left to decide

- How fetches are scheduled.
- Access on the home network: authentication, HTTPS, and what happens away from home; it blocks the first use from the phone. Deferred until after the POC ([ADR 0009](../decisions/0009-phone-access.md)): during the POC the app runs in the computer's browser.
- The final data location ([ADR 0002](../decisions/0002-data-storage-location.md)).

## See also

- [Architecture index](README.md)
- [Responsibilities](responsibilities.md)
