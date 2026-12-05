/**
 * The daily view's words for today: the brief of the day and the check-ins on the body
 * areas said painful.
 */
import { catalogue } from "@/i18n/catalogue";

/** The texts of the brief of the day, in each language. */
export const TODAY_MESSAGES = catalogue(
  {
    today: "Today",
    /**
     * @param day - The day, written.
     * @returns The text.
     */
    todayOf: (day: string) => `Today, ${day}`,
    loading: "Loading today.",
    noPlan: "This week has no plan yet: ask for one in the week below.",
    restDay: "No session planned today: a rest day.",
    /**
     * @param clock - The time of day, written.
     * @returns The text.
     */
    atClock: (clock: string) => `at ${clock}`,
    aSession: "a session",
    /**
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    effortOutOf: (effort: number) => `effort ${String(effort)}/10`,
    /**
     * @param done - What was done, written.
     * @returns The text.
     */
    doneToday: (done: string) => `Done today: ${done}.`,
    /**
     * @param announced - What was announced, already written.
     * @returns The text.
     */
    announcedToday: (announced: string) => `Announced for today: ${announced}.`,
    /**
     * @param rationale - The week's intent, in the coach's words.
     * @returns The text.
     */
    thisWeek: (rationale: string) => `This week: ${rationale}`,
    key: "Key",
    done: "Done",
    skipped: "Skipped",
    /**
     * @param purpose - What the session is for, in the coach's words.
     * @returns The text.
     */
    whyToday: (purpose: string) => `Why today: ${purpose}`,
    somethingElse: "Something else",
    howHard: "How hard was it?",
    insteadWords: "Today, instead: ",
  },
  {
    today: "Aujourd'hui",
    /**
     * @param day - The day, written.
     * @returns The text.
     */
    todayOf: (day: string) => `Aujourd'hui, ${day}`,
    loading: "Chargement de la journée.",
    noPlan: "Cette semaine n'a pas encore de plan : demandez-en un dans la semaine ci-dessous.",
    restDay: "Aucune séance prévue aujourd'hui : jour de repos.",
    /**
     * @param clock - The time of day, written.
     * @returns The text.
     */
    atClock: (clock: string) => `à ${clock}`,
    aSession: "une séance",
    /**
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    effortOutOf: (effort: number) => `effort ${String(effort)}/10`,
    /**
     * @param done - What was done, written.
     * @returns The text.
     */
    doneToday: (done: string) => `Fait aujourd'hui : ${done}.`,
    /**
     * @param announced - What was announced, already written.
     * @returns The text.
     */
    announcedToday: (announced: string) => `Annoncé pour aujourd'hui : ${announced}.`,
    /**
     * @param rationale - The week's intent, in the coach's words.
     * @returns The text.
     */
    thisWeek: (rationale: string) => `Cette semaine : ${rationale}`,
    key: "Séance clé",
    done: "Faite",
    skipped: "Sautée",
    /**
     * @param purpose - What the session is for, in the coach's words.
     * @returns The text.
     */
    whyToday: (purpose: string) => `Pourquoi aujourd'hui : ${purpose}`,
    somethingElse: "Autre chose",
    howHard: "Quel a été l'effort ?",
    insteadWords: "Aujourd'hui, à la place : ",
  },
);

/** The texts of the check-ins on the painful body areas, in each language. */
export const PAIN_CHECK_IN_MESSAGES = catalogue(
  {
    label: "Pain check-ins",
    /**
     * @param area - The body area, named.
     * @param lastEpisode - The day of its last episode, written, `null` when not given.
     * @returns The text.
     */
    checkIn: (area: string, lastEpisode: string | null) =>
      `Check-in on your ${area}, said painful, ${
        lastEpisode === null ? "its last episode not given" : `last episode ${lastEpisode}`
      }: how does it feel today? Once it eases, set it to watch or fine in the `,
    healthSection: "Health section",
    advice:
      ". Pain at rest, at night or getting worse calls for a health professional; while it is set to painful, hard sessions that load it stay out of the plan.",
  },
  {
    label: "Points sur les douleurs",
    /**
     * @param area - The body area, named.
     * @param lastEpisode - The day of its last episode, written, `null` when not given.
     * @returns The text.
     */
    checkIn: (area: string, lastEpisode: string | null) =>
      `Point sur votre zone « ${area} », signalée douloureuse, ${
        lastEpisode === null ? "dernier épisode non indiqué" : `dernier épisode le ${lastEpisode}`
      } : comment la sentez-vous aujourd'hui ? Dès qu'elle s'apaise, passez-la à « à surveiller » ou « bien » dans la `,
    healthSection: "section Santé",
    advice:
      ". Une douleur au repos, la nuit ou qui s'aggrave demande l'avis d'un professionnel de santé ; tant qu'elle est indiquée douloureuse, les séances intenses qui la sollicitent restent hors du plan.",
  },
);
