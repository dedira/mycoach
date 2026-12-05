/**
 * How the chat shows a fact the coach recorded from a message, one line each, every
 * unknown detail named rather than left out.
 */
import { UnreadableRecord } from "../api/errors";
import type { components } from "../api/schema";
import type { Formats } from "../format";
import { FACT_MESSAGES, type FactMessages } from "./messages";

type Fact = components["schemas"]["MessageReply"]["facts"][number];
type SessionFact = components["schemas"]["SessionFact"];
type CheckInFact = components["schemas"]["CheckInFact"];
type UnavailabilityFact = components["schemas"]["UnavailabilityFact"];
type SkippedSessionFact = components["schemas"]["SkippedSessionFact"];

/** Kind of a session the athlete announced or reported. */
export const SESSION_FACT: SessionFact["kind"] = "session";

/** Kind of a check-in: how the athlete slept and how their legs feel. */
export const CHECK_IN_FACT: CheckInFact["kind"] = "check_in";

/** Kind of a day the athlete cannot train. */
export const UNAVAILABILITY_FACT: UnavailabilityFact["kind"] = "unavailability";

/** Kind of a planned session the athlete skipped from the brief of the day. */
export const SKIPPED_SESSION_FACT: SkippedSessionFact["kind"] = "skipped_session";

/** Separates the details of a fact, in every language. */
const DETAIL_SEPARATOR = ", ";

/**
 * Describe one fact on a line.
 *
 * @param fact - The fact.
 * @param formats - The formats of the app's language.
 * @param messages - How a fact is written in the app's language; English for a caller
 * that does not give it yet.
 * @returns The description, such as "reported session, Thursday 26 November: cycling, 45 min".
 * The details that follow are named the same way.
 */
export function describeFact(
  fact: Fact,
  formats: Formats,
  messages: FactMessages = FACT_MESSAGES.en,
): string {
  switch (fact.kind) {
    case SESSION_FACT:
      return describeSession(fact, formats, messages);
    case CHECK_IN_FACT:
      return describeCheckIn(fact, formats, messages);
    case UNAVAILABILITY_FACT:
      return messages.unavailable(dayText(fact.day, formats, messages));
    case SKIPPED_SESSION_FACT:
      return messages.skippedSession(dayText(fact.day, formats, messages), fact.sport);
    default:
      throw new UnreadableRecord(
        `The coach sent a fact the app cannot read: ${JSON.stringify(fact)}`,
      );
  }
}

/**
 * Describe a session the athlete announced or reported.
 *
 * @param fact - The session.
 * @param formats - The formats of the app's language.
 * @param messages - How a fact is written in the app's language.
 * @returns The description.
 */
function describeSession(fact: SessionFact, formats: Formats, messages: FactMessages): string {
  const details = [
    fact.sport ?? messages.sportUnknown,
    fact.duration_minutes === null
      ? messages.durationUnknown
      : formats.formatMinutes(fact.duration_minutes),
    fact.intensity === null ? messages.intensityUnknown : messages.intensity(fact.intensity),
    fact.effort === null ? messages.effortUnknown : messages.effort(fact.effort),
    fact.in_group === null ? messages.groupUnknown : messages.group(fact.in_group),
  ];
  return messages.session(
    fact.status,
    fact.label,
    dayText(fact.day, formats, messages),
    details.join(DETAIL_SEPARATOR),
  );
}

/**
 * Describe how the athlete feels.
 *
 * @param fact - The check-in.
 * @param formats - The formats of the app's language.
 * @param messages - How a fact is written in the app's language.
 * @returns The description.
 */
function describeCheckIn(fact: CheckInFact, formats: Formats, messages: FactMessages): string {
  const details = [
    fact.sleep_quality === null ? messages.sleepUnknown : messages.sleep(fact.sleep_quality),
    fact.heavy_legs === null ? messages.heavyLegsUnknown : messages.heavyLegs(fact.heavy_legs),
  ];
  return messages.checkIn(dayText(fact.day, formats, messages), details.join(DETAIL_SEPARATOR));
}

/**
 * Show a day, or say it is unknown.
 *
 * @param day - The day, `null` when unknown.
 * @param formats - The formats of the app's language.
 * @param messages - How a fact is written in the app's language.
 * @returns The day as shown.
 */
function dayText(day: string | null, formats: Formats, messages: FactMessages): string {
  return day === null ? messages.dayUnknown : formats.formatDay(day);
}
