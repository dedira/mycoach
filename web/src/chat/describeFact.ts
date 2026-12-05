/**
 * How the chat shows a fact the coach recorded from a message, one line each, every
 * unknown detail named rather than left out.
 */
import { UnreadableRecord } from "../api/errors";
import type { components } from "../api/schema";
import type { Formats } from "../format";
import { useMessages } from "../i18n/LanguageProvider";
import { ANSWER_NAMES, answerOf, type AnswerNames, INTENSITY_NAMES } from "../names";
import { type SportNames, useSportNames } from "../sports";
import {
  FACT_MESSAGES,
  type FactMessages,
  SESSION_STATUS_NAMES,
  SLEEP_QUALITY_NAMES,
} from "./messages";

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

/** Everything a fact is written with, in one language. */
export interface FactWords {
  /** The sentences of a fact. */
  readonly messages: FactMessages;
  /** The name of each sport. */
  readonly sports: SportNames;
  /** The name of each intensity. */
  readonly intensities: (typeof INTENSITY_NAMES)["en"];
  /** The words of a yes or no answer. */
  readonly answers: AnswerNames;
  /** The words of a session of each status. */
  readonly sessions: (typeof SESSION_STATUS_NAMES)["en"];
  /** The words of each sleep quality. */
  readonly sleeps: (typeof SLEEP_QUALITY_NAMES)["en"];
}

/**
 * Read everything a fact is written with, in the language of the app.
 *
 * @returns The words.
 */
export function useFactWords(): FactWords {
  return {
    messages: useMessages(FACT_MESSAGES),
    sports: useSportNames(),
    intensities: useMessages(INTENSITY_NAMES),
    answers: useMessages(ANSWER_NAMES),
    sessions: useMessages(SESSION_STATUS_NAMES),
    sleeps: useMessages(SLEEP_QUALITY_NAMES),
  };
}

/** Separates the details of a fact, in every language. */
const DETAIL_SEPARATOR = ", ";

/**
 * Describe one fact on a line.
 *
 * @param fact - The fact.
 * @param formats - The formats of the app's language.
 * @param words - How a fact is written in the app's language.
 * @returns The description, such as "reported session, Thursday 26 November: cycling, 45 min".
 * The details that follow are named the same way.
 */
export function describeFact(fact: Fact, formats: Formats, words: FactWords): string {
  switch (fact.kind) {
    case SESSION_FACT:
      return describeSession(fact, formats, words);
    case CHECK_IN_FACT:
      return describeCheckIn(fact, formats, words);
    case UNAVAILABILITY_FACT:
      return words.messages.unavailable(dayText(fact.day, formats, words.messages));
    case SKIPPED_SESSION_FACT:
      return words.messages.skippedSession(
        dayText(fact.day, formats, words.messages),
        words.sports[fact.sport],
      );
    default:
      throw new UnreadableRecord("fact", JSON.stringify(fact));
  }
}

/**
 * Describe a session the athlete announced or reported.
 *
 * @param fact - The session.
 * @param formats - The formats of the app's language.
 * @param words - How a fact is written in the app's language.
 * @returns The description.
 */
function describeSession(fact: SessionFact, formats: Formats, words: FactWords): string {
  const { messages } = words;
  const details = [
    fact.sport === null ? messages.sportUnknown : words.sports[fact.sport],
    fact.duration_minutes === null
      ? messages.durationUnknown
      : formats.formatMinutes(fact.duration_minutes),
    fact.intensity === null
      ? messages.intensityUnknown
      : messages.intensity(words.intensities[fact.intensity]),
    fact.effort === null ? messages.effortUnknown : messages.effort(fact.effort),
    fact.in_group === null
      ? messages.groupUnknown
      : messages.group(answerOf(fact.in_group, words.answers)),
  ];
  return messages.session(
    words.sessions[fact.status],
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
 * @param words - How a fact is written in the app's language.
 * @returns The description.
 */
function describeCheckIn(fact: CheckInFact, formats: Formats, words: FactWords): string {
  const { messages } = words;
  const details = [
    fact.sleep_quality === null ? messages.sleepUnknown : words.sleeps[fact.sleep_quality],
    fact.heavy_legs === null
      ? messages.heavyLegsUnknown
      : messages.heavyLegs(answerOf(fact.heavy_legs, words.answers)),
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
