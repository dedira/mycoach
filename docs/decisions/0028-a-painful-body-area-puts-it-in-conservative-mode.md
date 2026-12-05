# 0028: A body area said painful puts it in conservative mode, checked by code

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related needs:** N-11
- **Related:** AC-1117, AC-1135, AC-1134 (`@evaluated`), AC-400 to AC-402 (pain told in the chat, not built); issue #187; ADR 0027 (the profile page)

> **TL;DR**
> - A body area set to painful in the Health section puts that area in conservative mode until the athlete sets it back to watch or fine.
> - In conservative mode the guardrails refuse a hard coached session in a sport that loads the area (`rules/conservative-mode`); a hard commitment that loads it stays as declared, with a notice.
> - Today asks about each painful area every other day, counted from its last episode, and says where to tell that it eased.

## Context

The Health section saves each body area at risk with a status: fine, to watch or painful (ADR 0027). The planner reads it, but only the model weighed what a painful area asks of the week. The pain card `injury-prevention/pain-red-flags` describes conservative mode: the hard sessions that load the affected area are removed, low-impact work keeps the systemic load, and a check-in is due within 48 hours, then every 48 hours. Code can check the first part, so it must (models for a purpose).

The pain rules of the chat (AC-400 to AC-402: targeted questions, red-flag triage, referral) are not built. Issue #187 asked that a painful area of the Health section trigger them.

## Options considered

The athlete chose on 2026-12-05:

1. **Scope.** The Health path first: conservative mode checked by code for an area said painful, and the check-in (chosen). The alternative was everything at once, chat detection, questions and red flags included. That is much larger, so it comes with AC-400 to AC-402.
2. **Exit.** The mode lasts while the area is said painful and ends when the athlete sets it back to watch or fine (chosen). The other option was the card's exit criteria (walking pain at most 2 out of 10, no morning pain, no worsening), which need pain check-ins recorded first.
3. **Check-in.** A line on today, every 48 hours while the area is painful, with no notification (chosen; the POC is used on the computer, ADR 0009). The other option was no check-in until the chat path.
4. **Which sessions load an area.** The coach drafts the mapping in the pain card, evidence practice, for the athlete to review (chosen). The other option was for the athlete to give it.

## Decision

- **The rule.** `knowledge/rules/conservative-mode.toml`, from the pain card, still `draft` and at evidence practice. It gives the days between two check-ins (2) and, for every body area of the Health section, the sports that load it. A rule file that leaves an area out is refused.
- **The check.**
  - While an area is painful, a coached session in a sport that loads it is refused when it is hard, from the hard session cap's band up. The check is `rules/conservative-mode`, and its reason names the session, the sport and the area.
  - An easy session in that sport passes, as does any session in a sport that spares the area. Strength sessions load no area: they carry the prevention work. A session of another sport is not mapped either, so it is not checked.
  - A hard fixed commitment that loads the area is not the coach's to move. It stays, with a notice of the same check.
  - The guardrails read the health file with the other inputs of the week, so a save of it while a version is asked for is a changed input.
- **The check-in.**
  - Today lists each painful area due for a check-in: on the day of its last episode, then every other day. An area said painful without its last episode, or with one still to come, is asked about every day; the line says when the day is missing.
  - The line asks how the area feels and links to the Health section, where the athlete sets it back to watch or fine once it eases.
  - It recalls the card's warning signs: pain at rest, at night or getting worse calls for a health professional.
- **The planner** keeps the instruction of ADR 0027: no hard session that loads a painful area, and the load moves to sports that spare it. A proposal that breaks the check is repaired with the check's reason, as for any rule.

## Consequences

- A painful area set in the Health section now changes what a week may hold, whatever the model proposes (AC-1117). Today's check-in follows it (AC-1135).
- The mapping of sports to areas is practice, written by the coach. Until the athlete reviews the card, the rule is used but flagged as not reviewed, like every draft rule.
- Pain told in the chat still has no effect of its own: AC-400 to AC-402 stay not built, and so does the card's exit by check-in answers.
