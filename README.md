# MyCoach

An AI endurance coach for one athlete: me. Season 2027: two trail races (~43 km in April, ~58 km in June).

MyCoach should do what a good human coach does. It plans training toward a target running race. It adapts the plan every week to real life and manages the load on the whole body across all the sports I practice. It also follows up with me in conversation, all without the cost and limited availability of a human coach.

> **Status:** Proof of concept. The first building block reads activities from Garmin Connect.
> Technology choices are recorded in [decisions](docs/decisions/), never in the requirement docs.

## Documentation map

| Document | Purpose |
| --- | --- |
| [Vision](docs/product/vision.md) | Problem, vision, guiding principles |
| [Persona](docs/product/persona.md) | Who the user is: profile, sports, constraints |
| [User needs](docs/product/user-needs.md) | Needs, user stories, priorities |
| [User journeys](docs/product/user-journeys.md) | Key end-to-end scenarios |
| [Domain model](docs/product/domain-model.md) | Conceptual vocabulary (not a data schema) |
| [Scope](docs/product/scope.md) | In / out of scope, first-version hypothesis |
| [Non-functional requirements](docs/product/non-functional.md) | Safety, privacy, portability, cost, quality |
| [Success metrics](docs/product/success-metrics.md) | How we know it works |
| [Open questions](docs/product/open-questions.md) | What is still undecided |
| [Architecture](docs/architecture/README.md) | What runs where, the modules, the Mistral calls, the data, the flows and the planned web app, with diagrams |
| [Responsibilities](docs/architecture/responsibilities.md) | Separation of concerns: what code does, what models do |
| [Knowledge base](knowledge/README.md) | Curated, sourced coaching knowledge the coach reasons from |
| [NAS setup](docs/operations/nas-setup.md) | How the home NAS is prepared to host the MVP: what is installed, why, and how |
| [POC definition](docs/poc/poc-definition.md) | Hypotheses, scope and success criteria of the proof of concept |
| [Acceptance criteria](acceptance/README.md) | Living specification of behaviour, executed by functional tests |
| [Practices](docs/practices/README.md) | How we develop and write |
| [Glossary](docs/glossary.md) | Training and project terms |
| [Decisions](docs/decisions/) | Architecture/Product Decision Records |

## Run the app

MyCoach is one server, the API, which also serves the web app. It needs Docker and [mise](https://mise.jdx.dev). Build the image (the API and the web app it serves) and start it in the background, on this computer only, then open `http://127.0.0.1:8000/`:

```bash
mise run start
```

It keeps running, restarted by Docker, until it is stopped:

```bash
mise run stop
```

The container reads the keys from `.env`, writes to `data/`, rewrites `private/constraints.json` only when you accept a change to remember, and uses the host's time zone, so "today" and "yesterday" are your days. It runs as user id 1000: if yours differs (`id -u`, `id -g`), set `MYCOACH_UID` and `MYCOACH_GID` in your shell, or it cannot read `private/` nor write to `data/`.

Everything is done from the daily view. The API it calls lives at `http://127.0.0.1:8000/api/v1`, for a script or a need the view does not cover yet; its contract is `docs/api/openapi.json`, browsable at `http://127.0.0.1:8000/api/v1/docs` while the server runs, from files the API serves itself, so nothing loads from the internet.

## Fetch Garmin Connect activities

Reads activities through the official, read-only [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/) (choice in [ADR 0003](docs/decisions/0003-poc-technical-choices.md)) and stores them in `data/`, which git ignores.

Create a personal API key in [Garmin Connect settings](https://connect.garmin.com/app/settings/personalApiToken) and put it in `.env` as `GARMIN_PERSONAL_API_KEY` (template: `.env.example`, never commit `.env`), then run `mise run stop` and `mise run start`, so the server reads `.env` again. Each fetch exchanges the key for a 24-hour token. The key itself expires after at most one year; a refused key is said in the daily view, naming Garmin and the step that failed.

The **Fetch latest activities** button of the daily view fetches the last 28 days. A longer window, such as a whole season, goes through the API, `until` being today when left out; the window ends today at the latest and spans a year at most:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/fetches -H 'Content-Type: application/json' -d '{"since": "2026-09-01"}'
```

`GET /api/v1/fetches/latest` then says how it went: the activities, those set aside and the measurements missing. Downloading the original FIT files is not available yet (AC-704, draft).

Output layout:

- `data/garmin_connect/activities/<id>.json`: raw payload of each activity, as Garmin returned it.
- `data/garmin_connect/quarantine/<id>.json`: activities set aside because a measurement cannot be true (for example elevation below -100 m, or an elevation gain impossible for the distance and speed), with the reasons. Nothing is corrected; the checks are in `src/mycoach/quality.py`.

## Language model

The coach calls Mistral models through the EU endpoint (choice in [ADR 0005](docs/decisions/0005-model-provider-and-client.md)). Every call goes through one gateway that removes the athlete's identifiers, enforces a monthly token budget and logs tokens in `data/usage/model_usage.jsonl`.

Before any call with real data, in the Mistral admin console: enable pay-as-you-go, disable training on API data, and request zero data retention. Then put the API key in `.env` as `MISTRAL_API_KEY`, and list the identifiers to remove (name, birth date, home town...) in `private/identifiers.json`, shaped like `{"identifiers": ["...", "..."]}`. Matching ignores case, accents and separators, but each written form of a date is a separate identifier.

## Talk to the coach

Write to the coach in the chat of the daily view, such as "Sortie VTT demain avec les copains, environ trois heures". The coach records what the message states (sessions done or announced, check-in, days you cannot train) in `data/coach/` and shows it. The message is saved first, so a model failure never loses it, and the chat says whether to send it again later or to rephrase it.

Details you did not give stay unknown, and dates are computed by code from today's date, never by the model. Name a day as you say it ("hier", "samedi", "le 19 novembre"), and rate a session afterwards with a number ("RPE 6") or a level (facile, modéré, soutenu, à bloc): the load ties it to that day's activity of the same kind of sport. The coach does not answer yet.

The functional tests replay real answers of the extraction model to the messages of the acceptance scenarios, sent with invented identifiers. Record them again after any change of prompt, schema or model:

```bash
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_extraction_responses.py
```

Unit test fixtures are real answers to an invented message, recorded with (an optional last argument replaces the model, for an account that cannot call the pinned one):

```bash
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_mistral_response.py tests/fixtures/mistral/structured_answer.json
```

## Open the coach

The daily view shows what is due. For now, the debrief: the activities of the last 7 days whose effort you have not given yet, newest first, with a single question and an example answer. Tap an effort from 1 to 10 on an activity to record it at once, without a model, or answer the question in the chat. An activity whose effort was estimated from its heart rate, power or pace is not asked about: it is listed apart with its estimate and the measure it came from, and a tap corrects it.

Answer in the chat, in one message for several sessions. An activity with an effort, rated or from a level, is not asked again. Two activities of the same sport on the same day, an activity of a sport the coach does not group (yoga, for example), or one whose source gave no sport, are listed apart: an answer cannot be tied to one of them yet (Q-22).

## What the coach remembers

The coach's memory of your routine is `private/constraints.json`. When a message states something lasting, the coach proposes to remember it and changes nothing until you accept:
- a preferred day for the long run or for rest ("je préfère la sortie longue le samedi");
- a weekly commitment, new or moved ("le water-polo passe au mardi et jeudi, 20h");
- a match or event on a date;
- the time you usually have on a weekday.

A change for one week only ("cette semaine je ne peux pas mercredi") stays an unavailable day and does not touch the memory. A change that contradicts the rest, such as a long-run day that is a rest day, is not proposed, with the reason.

The Memory column of the daily view shows what the coach remembers and what waits for your decision, to accept or reject. Accepting rewrites the file at once; every change is kept, before and after, in `data/coach/memory_changes.jsonl`. A weekly commitment named only by its sport changes the only one of that sport you have; a new one is proposed as a practice, which you see before accepting. A change for a date already passed is not proposed.

## Correct what the coach recorded

The daily view lists the facts the coach recorded recently. Remove what is wrong, then send the right message again. Your message stays in the conversation as you wrote it. Removed facts move to `data/coach/removed_facts.jsonl`, so you can find them again.

## Training load

The load of the last 7 and 28 days is computed by code from the fetched activities and what you reported to the coach (method and sources in `knowledge/load/`, numbers in `knowledge/rules/`). The daily view does not show it yet; read it from the API:

```bash
curl http://127.0.0.1:8000/api/v1/load
```

- Systemic load, every sport: duration x the effort you rated (sRPE). A session you did not rate has an unknown load until you do; a level you gave after a session, with or without activity, counts at the middle of its band of `knowledge/rules/rpe-category-anchors.toml` (easy 1-3, moderate 4-6, high 7-8, maximal 9-10), marked as estimated with its range. An activity with an average heart rate that you did not rate counts with an effort estimated from it, the same way: its average placed in your heart rate reserve, easy below 40 %, moderate from 40 %, high from your lactate threshold, maximal from 90 % (`knowledge/rules/heart-rate-reserve-effort-bands.toml`). Without a lactate threshold, an average from 60 to 90 % is not estimated. A ride with a normalized power is estimated from it first, placed in your power zones from the `ftp_w` of your training references, each zone giving its band (`knowledge/rules/threshold-power-zones.toml`, `knowledge/rules/zone-effort-bands.toml`): easy up to 75 %, moderate above, high above 90 %, maximal above 120 %. A flat run (at most 10 m of climbing a kilometre, `knowledge/rules/flat-run.toml`) without a usable heart rate is estimated from its moving speed, placed in your speed zones from your `vma_kmh` (`knowledge/rules/aerobic-speed-zones.toml`): easy up to 68 %, moderate above, high above 79 %, maximal above 105 %. Your rating or level always replaces the estimate.
- Heart rate cross-check (Banister TRIMP), never added to sRPE: on once you write `private/heart_rate.json`, shaped like `{"max_bpm": 0, "resting_bpm": 0, "coefficient_set": "male"}` (or `"female"`), with an optional `"lactate_threshold_bpm": 0` for the effort estimate. While it is missing, `GET /load` names the file the server reads it from in `heart_rate_profile_missing_at`: under Docker Compose, `/private/heart_rate.json` is your `private/heart_rate.json`.
- Mechanical exposure, on foot only (running, trail, hiking): duration, distance, elevation gain and loss, with the number of sessions missing each. A run much longer than the longest run of the days before is flagged, with the ratio and window of `knowledge/rules/running-session-spike.toml`.
- A report that fits several activities of its day ("RPE 7 yesterday" after two runs) counts nowhere and is listed, so you can say which session you meant.

## Planned week

Ask the coach to propose next week with **Plan next week** in the week of the daily view, or to plan the rest of the current week again with **Replan this week** (ADR 0018). A new version of this week keeps the days already past, and today once a session is done; what you did on them counts in every rule instead of what was planned; the coach also sees the sessions you announced for the days to come and keeps the current version's sessions unless your new inputs call for a change. It becomes the plan at once, the days it changed marked with the coach's reason; every earlier version stays in `data/plans/`. The coach also does it by itself when something you record departs from the plan: a day you cannot train that holds a session, a session the plan does not hold, an effort outside the planned band, or a memory change after which the plan breaks a rule (ADR 0022). `POST /api/v1/weeks/current/restore` brings the previous version back for the days to come, with you as author, if it still passes the rules.

The coach (Mistral Large) receives what code computed: each day with its available minutes and slots, your fixed commitments already placed (kind, sport, time, duration, intensity, never their name), the days you said you cannot train, your sessions of the last 14 days, the day and distance of your recent runs, your races without their names, your training references, the rules with their numbers, and the decision rules of the knowledge cards. It proposes the coached sessions by weekday, never a date. Every proposal is checked by the guardrails; a rejected one goes back to the coach with the rules it breaks, at most 3 proposals, and is never shown. Only a week that passes is stored, in `data/plans/`, with every version kept. If you change your memory, your recorded facts, your activities or your sports (Profile section) while the coach works, the week is checked again against them when it ends: it is stored if it still passes, otherwise you see the rule it now breaks and nothing is stored, so you can ask again; the coach is not asked again on its own. A proposal that ends after next week has started is not stored either (AC-1003). One proposal usually costs a few cents and takes one to two minutes; tokens are logged in `data/usage/`. In the worst case, 3 proposals each repaired once for their shape, it makes 6 calls of up to 5 minutes, still within the monthly token budget.

Your fixed commitments are placed by code from `private/constraints.json`, at their declared time and intensity; the coach only plans the sessions around them, each in a slot of the day. The guardrails are code, not a model:
- the commitments are exactly the declared ones;
- coached sessions fit the minutes and the slots available each day, and leave free the days you said you cannot train;
- no coached session in a sport you said you do not practise in the Profile section (`constraints/sports`); your fixed commitments stay as declared;
- no hard coached session in a sport that loads a body area you said painful in the Health section, `rules/conservative-mode.toml`; a hard commitment that loads it stays, and is shown;
- hard sessions stay within `rules/hard-session-cap.toml` in every 7-day window, counting the days before the week; a match always counts as hard, and a commitment without declared intensity too. When your commitments alone exceed it, it is shown, not refused;
- no hard run comes less than `rules/water-polo-match-recovery.toml` after a match ends, including a match the day before the week; the end of the match day is used when its time is unknown;
- no planned run exceeds `rules/running-session-spike.toml`, against your recorded runs and the runs planned before it;
- the running distance of the week stays within `rules/weekly-running-volume.toml`, 1.2 times the weekly mean of the 4 weeks before, over the days your activity history covers. With less than a week of history, or no run in it, no running is proposed: record runs first, a return-after-break rule is still to come;
- at least one day without any session, `rules/rest-days.toml`, and one strength or mobility session as the injury prevention cards describe, `rules/injury-prevention-strength.toml`;
- the sessions support the week's axis, `rules/week-axis-sessions.toml`: an anaerobic lactic week has a zone 6 session, an anaerobic alactic week a zone 7 session, an aerobic week no session above zone 5. When the week is planned again, a session of a day already past counts, and is not refused.

A run or a week with nothing to compare with is shown as unchecked. A stored week that breaks a rule, after a rule changed, is shown with the rule it breaks.

The functional tests replay real answers of the reasoning model to an invented athlete, with a frozen copy of the planning cards in `tests/fixtures/knowledge`. Record them again after any change of the planning instructions, the context, a rule or that copy:

```bash
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_planning_responses.py
```

The replanning scenarios replay their own answers, on the Wednesday of the week proposed: the one the athlete asks for, and the one the coach asks for by itself after a ride the plan does not hold is imported. Record them again after any change of the replanning instructions or context:

```bash
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_replanning_responses.py
```

```bash
set -a && . ./.env && set +a && PYTHONPATH=. pdm run python scripts/record_replanning_responses.py after-import
```

## Planning inputs

The weekly planner, being built, reads two private files, validated by code. A value that does not match, or values that contradict each other, are refused with a message; a value left `null` stays unknown, for the planner to ask instead of guessing. Times are written `18:00`, `18h00` or `18h`.

- `private/constraints.json`:
  - weekly commitments: `name`, `kind` (`practice`, `match`, `other`), `sport`, `weekdays`, `start`, `duration_minutes`, `intensity`, and `skipped_dates` for weeks without them;
  - dated commitments such as matches, with a `date` instead of weekdays;
  - per weekday, the `minutes` available besides fixed commitments and their `slots`, also outside the time of commitments (`morning`, `midday`, `afternoon`, `evening`), given exactly when minutes are above 0;
  - facilities: indoor trainer, treadmill, pool days and length, hill access and climb per session;
  - preferred long-run days and rest days, never the same day.

  Model in `src/mycoach/constraints.py`.
- `private/races.json`: target races with `name`, `sport`, `date`, `start`, `distance_km`, `climb_m` and `priority` (`A`, `B`, `C`). Model in `src/mycoach/races.py`.

## Development

Python 3.14 and PDM for the back end, Node 26 and pnpm for the web app in `web/`, all pinned with [mise](https://mise.jdx.dev). Install everything and the git hooks once:

```bash
mise install && mise run install
```

`mise run install` installs exactly what the lockfiles list: a package added by hand to `.venv` is removed.

The hooks check staged files at each commit. Before each push, a hook runs everything CI runs (every hook on the whole tree, the tests, the image) on a clean copy of the pushed commit, on Linux or macOS (from WSL on Windows). To run it by hand on the last commit, then only in the working tree:

```bash
mise run check:pushed
```

```bash
mise run ci
```

A clone whose hooks were installed before the pre-push hook existed gets it with `mise run install` again.

The API reads what is due (`/today`), the load (`/load`), the load of the recent calendar weeks against their plans (`/load/weeks`), the weeks (`/weeks/current`, `/weeks/next`), the memory (`/memory`) and the recorded facts (`/facts`), accepts or rejects a memory proposal, records an effort tapped in the debrief (`POST /efforts`), restores the previous version of a week (`POST /weeks/{week}/restore`), marks a session of today done with its effort or skipped from the brief (`POST /today/sessions/done` and `/skip`, ADR 0024), removes a recorded activity with its efforts or brings it back (`POST /activities/{activity_id}/removal` and `/restore`, ADR 0023), removes facts, and runs the slow operations as jobs: `POST /week-proposals`, `POST /week-replans`, `POST /fetches` (the last 28 days, or the days given as `since` and `until`) and `POST /messages` answer at once, then `GET .../{job_id}` or `GET .../latest` polls them. Messages queue: each is saved as soon as it is sent, then processed in order.

After a change to a route or to a record the API returns, write the OpenAPI document again (the git hook checks it is current):

```bash
mise run api:openapi
```

To work on the web app with live reload, start the server with `mise run start`, then the development server, which forwards `/api` to it, and open `http://127.0.0.1:5173`:

```bash
mise run web:dev
```

After a change to the OpenAPI document, write the web app's API types again (the git hook checks they are current):

```bash
mise run web:api-types
```

To see which acceptance scenarios pass and which are not built yet:

```bash
mise run test:functional
```

Test fixtures are recorded payloads, anonymised before they are committed:

```bash
PYTHONPATH=. pdm run python scripts/anonymise_garmin_payload.py data/garmin_connect/activities/ID.json tests/fixtures/garmin_personal_api/NAME.json NUMBER
```

## Contributing (humans and agents)

See [AGENTS.md](AGENTS.md).
