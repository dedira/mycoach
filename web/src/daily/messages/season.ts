/**
 * The daily view's words for where today sits in the season: the next A race and the
 * phase of the season.
 */
import type { components } from "@/api/schema";
import { catalogue } from "@/i18n/catalogue";

type PhaseKind = components["schemas"]["PhaseKind"];

/** How each phase of the season is written, in one language. */
export type PhaseNames = Readonly<Record<PhaseKind, string>>;

/** How each phase of the season is written, in each language. */
export const PHASE_NAMES = catalogue<PhaseNames>(
  {
    base: "Base",
    build: "Specific build",
    taper: "Taper",
    recovery: "Recovery",
    transition: "Transition",
  },
  {
    base: "Foncier",
    build: "Préparation spécifique",
    taper: "Affûtage",
    recovery: "Récupération",
    transition: "Transition",
  },
);

/** The texts of the season's line, in each language. */
export const SEASON_MESSAGES = catalogue(
  {
    noRace: "No A race ahead",
    /**
     * @param race - The race, named.
     * @returns The text.
     */
    raceDay: (race: string) => `Race day: ${race}`,
    /**
     * @param days - How many days.
     * @param race - The race, named.
     * @returns The text.
     */
    daysBefore: (days: number, race: string) =>
      `${days === 1 ? "1 day" : `${String(days)} days`} before ${race}`,
    /**
     * @param weeks - How many weeks.
     * @param race - The race, named.
     * @returns The text.
     */
    weeksBefore: (weeks: number, race: string) =>
      `${weeks === 1 ? "1 week" : `${String(weeks)} weeks`} before ${race}`,
    /**
     * @param phase - The phase, named.
     * @param day - The day, written.
     * @returns The text.
     */
    phaseUntil: (phase: string, day: string) => `${phase} until ${day}`,
  },
  {
    noRace: "Aucune course A à venir",
    /**
     * @param race - The race, named.
     * @returns The text.
     */
    raceDay: (race: string) => `Jour de course : ${race}`,
    /**
     * @param days - How many days.
     * @param race - The race, named.
     * @returns The text.
     */
    daysBefore: (days: number, race: string) =>
      `${String(days)} ${days > 1 ? "jours" : "jour"} avant ${race}`,
    /**
     * @param weeks - How many weeks.
     * @param race - The race, named.
     * @returns The text.
     */
    weeksBefore: (weeks: number, race: string) =>
      `${String(weeks)} ${weeks > 1 ? "semaines" : "semaine"} avant ${race}`,
    /**
     * @param phase - The phase, named.
     * @param day - The day, written.
     * @returns The text.
     */
    phaseUntil: (phase: string, day: string) => `${phase} jusqu'au ${day}`,
  },
);
