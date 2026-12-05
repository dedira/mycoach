/**
 * How the chat shows a fact the coach recorded from a message, one line each, every
 * unknown detail named rather than left out.
 */
import { UnreadableRecord } from "../api/errors";
import type { components } from "../api/schema";
import type { Formats } from "../format";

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

/** Shown for a detail the athlete did not give. */
const UNKNOWN = "unknown";

/**
 * Describe one fact on a line.
 *
 * @param fact - The fact.
 * @param formats - The formats of the app's language.
 * @returns The description, such as "reported session, Thursday 26 November: cycling, 45 min".
 * The details that follow are named the same way.
 */
export function describeFact(fact: Fact, formats: Formats): string {
  switch (fact.kind) {
    case SESSION_FACT:
      return describeSession(fact, formats);
    case CHECK_IN_FACT:
      return describeCheckIn(fact, formats);
    case UNAVAILABILITY_FACT:
      return `unavailable, ${dayText(fact.day, formats)}`;
    case SKIPPED_SESSION_FACT:
      return `skipped session, ${dayText(fact.day, formats)}: ${fact.sport}`;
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
 * @returns The description.
 */
function describeSession(fact: SessionFact, formats: Formats): string {
  const details = [
    value(fact.sport, "sport"),
    fact.duration_minutes === null
      ? `duration ${UNKNOWN}`
      : formats.formatMinutes(fact.duration_minutes),
    value(fact.intensity, "intensity", " intensity"),
    value(fact.effort, "effort", "/10 effort"),
    value(fact.in_group, "group"),
  ];
  const hasLabel = fact.label !== null;
  const label = hasLabel ? ` (${fact.label ?? ""})` : "";
  return `${fact.status} session${label}, ${dayText(fact.day, formats)}: ${details.join(", ")}`;
}

/**
 * Describe how the athlete feels.
 *
 * @param fact - The check-in.
 * @param formats - The formats of the app's language.
 * @returns The description.
 */
function describeCheckIn(fact: CheckInFact, formats: Formats): string {
  const details = [
    value(fact.sleep_quality, "sleep", " sleep"),
    value(fact.heavy_legs, "heavy legs"),
  ];
  return `check-in, ${dayText(fact.day, formats)}: ${details.join(", ")}`;
}

/**
 * Show one detail, or say it is unknown.
 *
 * @param detail - The detail, `null` when unknown.
 * @param name - Its name, shown when unknown, and before a yes or no answer.
 * @param suffix - Text after a known value.
 * @returns The detail as shown.
 */
function value(detail: string | number | boolean | null, name: string, suffix = ""): string {
  if (detail === null) {
    return `${name} ${UNKNOWN}`;
  }
  if (typeof detail === "boolean") {
    return `${name}: ${detail ? "yes" : "no"}`;
  }
  return `${String(detail)}${suffix}`;
}

/**
 * Show a day, or say it is unknown.
 *
 * @param day - The day, `null` when unknown.
 * @param formats - The formats of the app's language.
 * @returns The day as shown.
 */
function dayText(day: string | null, formats: Formats): string {
  return day === null ? `day ${UNKNOWN}` : formats.formatDay(day);
}
