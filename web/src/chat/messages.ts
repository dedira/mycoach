/**
 * The app's own texts of the chat: the coach's question, each exchange, and the facts
 * the coach recorded from a message.
 */
import type { components } from "../api/schema";
import { catalogue } from "../i18n/catalogue";

type SessionStatus = components["schemas"]["SessionStatus"];
type SleepQuality = components["schemas"]["SleepQuality"];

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

/** The words of a session of each status, in each language. */
export const SESSION_STATUS_NAMES = catalogue<Readonly<Record<SessionStatus, string>>>(
  { announced: "announced session", reported: "reported session" },
  { announced: "séance annoncée", reported: "séance réalisée" },
);

/** The words of each sleep quality, in each language. */
export const SLEEP_QUALITY_NAMES = catalogue<Readonly<Record<SleepQuality, string>>>(
  { poor: "poor sleep", average: "average sleep", good: "good sleep" },
  { poor: "mauvais sommeil", average: "sommeil moyen", good: "bon sommeil" },
);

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
     * @param intensity - The intensity, in words.
     * @returns The detail.
     */
    intensity: (intensity: string) => `${intensity} intensity`,
    /**
     * @param effort - The effort, out of 10.
     * @returns The detail.
     */
    effort: (effort: number) => `${String(effort)}/10 effort`,
    /**
     * @param answer - Whether the session was in a group, in words.
     * @returns The detail.
     */
    group: (answer: string) => `group: ${answer}`,
    /**
     * @param answer - Whether the athlete's legs feel heavy, in words.
     * @returns The detail.
     */
    heavyLegs: (answer: string) => `heavy legs: ${answer}`,
    /**
     * @param session - The session, in words, by its status.
     * @param label - The athlete's name for it, `null` when none.
     * @param day - The day, written.
     * @param details - Its details, written.
     * @returns The line.
     */
    session: (session: string, label: string | null, day: string, details: string) =>
      `${session}${label === null ? "" : ` (${label})`}, ${day}: ${details}`,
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
     * @param sport - The sport of the session skipped, in words.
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
     * @param intensity - The intensity, in words.
     * @returns The detail.
     */
    intensity: (intensity: string) => `intensité ${intensity}`,
    /**
     * @param effort - The effort, out of 10.
     * @returns The detail.
     */
    effort: (effort: number) => `effort ${String(effort)}/10`,
    /**
     * @param answer - Whether the session was in a group, in words.
     * @returns The detail.
     */
    group: (answer: string) => `en groupe : ${answer}`,
    /**
     * @param answer - Whether the athlete's legs feel heavy, in words.
     * @returns The detail.
     */
    heavyLegs: (answer: string) => `jambes lourdes : ${answer}`,
    /**
     * @param session - The session, in words, by its status.
     * @param label - The athlete's name for it, `null` when none.
     * @param day - The day, written.
     * @param details - Its details, written.
     * @returns The line.
     */
    session: (session: string, label: string | null, day: string, details: string) =>
      `${session}${label === null ? "" : ` (${label})`}, ${day} : ${details}`,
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
     * @param sport - The sport of the session skipped, in words.
     * @returns The line.
     */
    skippedSession: (day: string, sport: string) => `séance sautée, ${day} : ${sport}`,
  },
);

/** How a fact recorded from a message is written, in one language. */
export type FactMessages = (typeof FACT_MESSAGES)["en"];
