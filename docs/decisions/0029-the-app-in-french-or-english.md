# 0029: The app's own texts in French or English, French by default, from typed catalogues

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related needs:** N-20, NFR-U1
- **Related:** AC-1200, AC-1201; issue #128; ADR 0009 (the app on the computer), ADR 0027 (the coach's language)

> **TL;DR**
> - The app shows its own texts, dates and numbers in French or English, French by default. A switch in the header changes it, and the browser keeps the choice.
> - Each feature of the web app holds one typed catalogue per language. A key missing in one language fails the type check.
> - The API no longer writes sentences for the app: it gives typed codes with the values the athlete needs, and the app words them in each language. The coach's words, written by the model, stay in French.

## Context

The web app's texts are written in English, and its dates use a fixed English locale. The athlete reads French. Three kinds of text reach the screen:
- the app's own texts: titles, labels, buttons, empty and error states, tooltips and the tables for screen readers;
- sentences the API writes in English, such as why a week breaks a rule, an error, or what a missing value is used for;
- the coach's words, written by the model in French: titles, descriptions and rationale.

The POC scope does not cover this, so it needs this record (issue #128).

## Options considered

The athlete chose on 2026-12-05:

1. **The coach's words.** Only the app's own texts follow the language (chosen). The other option was to add the language to every model request. That changes every request, so every recording is made again, and an English replay is tested only if recorded too. The coach keeps writing in French; following the app's language becomes an issue of its own.
2. **The API's sentences.** The API gives typed codes with their figures, and the app words them (chosen). This is a refactor of the contract, step by step: the daily view and the chat first, then the rest. The other options:
   - the API reads the language from each request and translates, which needs catalogues in two places;
   - the API sentences stay English for now, which leaves the screen in two languages.
3. **Where the choice is kept.** In the browser's local storage (chosen): no API change, and the app runs on one computer (ADR 0009). The other option was a third field of the Interaction preferences, kept with the profile, which is only needed if the coach's words follow the language.
4. **How translations are held.** Typed catalogues, with no library (chosen). The other options:
   - react-i18next: JSON catalogues, a runtime lookup, and missing keys caught only with extra typing;
   - Lingui or FormatJS: extraction, ICU messages and a compile step, which is more tooling than about fifty components need.

## Decision

- **Languages.** French (`fr`, dates and numbers `fr-FR`) and English (`en`, `en-GB`). French is the default when the browser holds no choice, or holds one the app does not know. The page's `lang` attribute follows the language.
- **The switch.** A choice in the header, Français or English. It is kept in the browser's local storage and read when the app opens.
- **Catalogues.** Each feature folder of `web/src` holds a catalogue with an `en` and an `fr` record of the same keys, typed so that the French record must have every key of the English one, each of a compatible type. A message is either a text or a function of typed values, for figures and plurals. Components read their catalogue through a hook that gives the record of the current language.
- **Dates and numbers.** Formatted with `Intl` in the locale of the language, through a hook. Nothing in the app keeps a fixed locale.
- **API sentences.** Each one becomes a typed code in the contract, worded by the app in both languages. The daily view and the chat come first. What is left gets its own issue, and keeps its English sentence until then.
  - An error answers its `code` with only the values useful to the athlete: the activity source and the step it failed at, the days, the names concerned, a count and its limit. Its English `detail` is still sent, for the developer and the log; the app shows it only for a request the server cannot read, where it names the field.
  - A version of the week refused at restore is worded by each rule it breaks, with the session and the day concerned, without the figures (decided by the athlete on 2026-12-05).
- **Tests.**
  - The web tests and the browser scenarios run in English, set before the app opens, so that they assert behaviour and not language.
  - The scenarios of this record open the app with no choice, to check the default.
  - The type check is the main test of the catalogues: the French record must have every key of the English one, each of a compatible type, and an extra key written in the literal is refused. It does not catch a function that takes fewer values than the English one, so a unit test covers each message with values.

## Consequences

- Every literal of `web/src` moves into a catalogue: a large change, made in several pull requests. Until they all land, some screens mix both languages.
- The API contract changes wherever it carried a sentence. The app then words every finding and error itself.
- The coach's words stay French whatever the language. An English athlete reads French titles and rationale until the coach follows the language.
