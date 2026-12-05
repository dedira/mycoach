/**
 * The app's own texts of the chat: the coach's question, each exchange, and the facts
 * the coach recorded from a message.
 */
import type { components } from "../api/schema";
import { catalogue } from "../i18n/catalogue";

type Intensity = components["schemas"]["Intensity"];
type SessionStatus = components["schemas"]["SessionStatus"];
type SleepQuality = components["schemas"]["SleepQuality"];

/** The French word of each intensity, after "intensité". */
const FRENCH_INTENSITIES: Readonly<Record<Intensity, string>> = {
  easy: "facile",
  moderate: "modérée",
  high: "élevée",
  maximal: "maximale",
};

/** The French words of a session of each status. */
const FRENCH_SESSIONS: Readonly<Record<SessionStatus, string>> = {
  announced: "séance annoncée",
  reported: "séance réalisée",
};

/** The French words of each sleep quality. */
const FRENCH_SLEEPS: Readonly<Record<SleepQuality, string>> = {
  poor: "mauvais sommeil",
  average: "sommeil moyen",
  good: "bon sommeil",
};

/**
 * Write a yes or no answer in French.
 *
 * @param answer - The answer.
 * @returns "oui" or "non".
 */
function frenchYesNo(answer: boolean): string {
  return answer ? "oui" : "non";
}

/** What the chat says, in each language. */
export const CHAT_MESSAGES = catalogue(
  {
    coachQuestion: "Coach's question",
    forExample: "For example:",
    lastMessage: "Your last message",
    reading: "The coach is reading your message.",
    retryLater:
      "Your message is saved, but the coach could not process it now. Send it again later.",
    notUnderstood:
      "Your message is saved, but the coach could not understand it. Rephrase it and send it again.",
    notProcessed: "Your message is saved, but the coach could not process it.",
    recorded: "Recorded from your message:",
    nothingRecorded: "Nothing to record from your message.",
    proposalsFailed: "Your message is recorded, but nothing could be proposed to remember.",
    reasonUnknown: "reason unknown",
    /**
     * @param description - The change, in the coach's words.
     * @param reason - Why it was not proposed, in the coach's words.
     * @returns The line.
     */
    notProposed: (description: string, reason: string) =>
      `Not proposed for memory, ${description}: ${reason}`,
    /**
     * @param description - The change, in the coach's words.
     * @returns The line.
     */
    toRemember: (description: string) => `To remember, once you accept it: ${description}`,
  },
  {
    coachQuestion: "Question du coach",
    forExample: "Par exemple :",
    lastMessage: "Votre dernier message",
    reading: "Le coach lit votre message.",
    retryLater:
      "Votre message est enregistré, mais le coach n'a pas pu le traiter pour l'instant. Renvoyez-le plus tard.",
    notUnderstood:
      "Votre message est enregistré, mais le coach n'a pas pu le comprendre. Reformulez-le et renvoyez-le.",
    notProcessed: "Votre message est enregistré, mais le coach n'a pas pu le traiter.",
    recorded: "Enregistré à partir de votre message :",
    nothingRecorded: "Rien à enregistrer dans votre message.",
    proposalsFailed: "Votre message est enregistré, mais rien n'a pu être proposé à mémoriser.",
    reasonUnknown: "raison inconnue",
    /**
     * @param description - The change, in the coach's words.
     * @param reason - Why it was not proposed, in the coach's words.
     * @returns The line.
     */
    notProposed: (description: string, reason: string) =>
      `Non proposé pour la mémoire, ${description} : ${reason}`,
    /**
     * @param description - The change, in the coach's words.
     * @returns The line.
     */
    toRemember: (description: string) => `À mémoriser, une fois accepté : ${description}`,
  },
);

/** What the chat says, in one language. */
export type ChatMessages = (typeof CHAT_MESSAGES)["en"];

/** How a fact recorded from a message is written, in each language. */
export const FACT_MESSAGES = catalogue(
  {
    dayUnknown: "day unknown",
    sportUnknown: "sport unknown",
    durationUnknown: "duration unknown",
    intensityUnknown: "intensity unknown",
    effortUnknown: "effort unknown",
    groupUnknown: "group unknown",
    sleepUnknown: "sleep unknown",
    heavyLegsUnknown: "heavy legs unknown",
    /**
     * @param intensity - The intensity.
     * @returns The detail.
     */
    intensity: (intensity: Intensity) => `${intensity} intensity`,
    /**
     * @param effort - The effort, out of 10.
     * @returns The detail.
     */
    effort: (effort: number) => `${String(effort)}/10 effort`,
    /**
     * @param inGroup - Whether the session was in a group.
     * @returns The detail.
     */
    group: (inGroup: boolean) => `group: ${inGroup ? "yes" : "no"}`,
    /**
     * @param quality - How the athlete slept.
     * @returns The detail.
     */
    sleep: (quality: SleepQuality) => `${quality} sleep`,
    /**
     * @param heavy - Whether the athlete's legs feel heavy.
     * @returns The detail.
     */
    heavyLegs: (heavy: boolean) => `heavy legs: ${heavy ? "yes" : "no"}`,
    /**
     * @param status - Whether the session is announced or reported.
     * @param label - The athlete's name for it, `null` when none.
     * @param day - The day, written.
     * @param details - Its details, written.
     * @returns The line.
     */
    session: (status: SessionStatus, label: string | null, day: string, details: string) =>
      `${status} session${label === null ? "" : ` (${label})`}, ${day}: ${details}`,
    /**
     * @param day - The day, written.
     * @param details - How the athlete feels, written.
     * @returns The line.
     */
    checkIn: (day: string, details: string) => `check-in, ${day}: ${details}`,
    /**
     * @param day - The day, written.
     * @returns The line.
     */
    unavailable: (day: string) => `unavailable, ${day}`,
    /**
     * @param day - The day, written.
     * @param sport - The sport of the session skipped.
     * @returns The line.
     */
    skippedSession: (day: string, sport: string) => `skipped session, ${day}: ${sport}`,
  },
  {
    dayUnknown: "jour inconnu",
    sportUnknown: "sport inconnu",
    durationUnknown: "durée inconnue",
    intensityUnknown: "intensité inconnue",
    effortUnknown: "effort inconnu",
    groupUnknown: "en groupe : inconnu",
    sleepUnknown: "sommeil inconnu",
    heavyLegsUnknown: "jambes lourdes : inconnu",
    /**
     * @param intensity - The intensity.
     * @returns The detail.
     */
    intensity: (intensity: Intensity) => `intensité ${FRENCH_INTENSITIES[intensity]}`,
    /**
     * @param effort - The effort, out of 10.
     * @returns The detail.
     */
    effort: (effort: number) => `effort ${String(effort)}/10`,
    /**
     * @param inGroup - Whether the session was in a group.
     * @returns The detail.
     */
    group: (inGroup: boolean) => `en groupe : ${frenchYesNo(inGroup)}`,
    /**
     * @param quality - How the athlete slept.
     * @returns The detail.
     */
    sleep: (quality: SleepQuality) => FRENCH_SLEEPS[quality],
    /**
     * @param heavy - Whether the athlete's legs feel heavy.
     * @returns The detail.
     */
    heavyLegs: (heavy: boolean) => `jambes lourdes : ${frenchYesNo(heavy)}`,
    /**
     * @param status - Whether the session is announced or reported.
     * @param label - The athlete's name for it, `null` when none.
     * @param day - The day, written.
     * @param details - Its details, written.
     * @returns The line.
     */
    session: (status: SessionStatus, label: string | null, day: string, details: string) =>
      `${FRENCH_SESSIONS[status]}${label === null ? "" : ` (${label})`}, ${day} : ${details}`,
    /**
     * @param day - The day, written.
     * @param details - How the athlete feels, written.
     * @returns The line.
     */
    checkIn: (day: string, details: string) => `ressenti, ${day} : ${details}`,
    /**
     * @param day - The day, written.
     * @returns The line.
     */
    unavailable: (day: string) => `indisponible, ${day}`,
    /**
     * @param day - The day, written.
     * @param sport - The sport of the session skipped.
     * @returns The line.
     */
    skippedSession: (day: string, sport: string) => `séance sautée, ${day} : ${sport}`,
  },
);

/** How a fact recorded from a message is written, in one language. */
export type FactMessages = (typeof FACT_MESSAGES)["en"];
