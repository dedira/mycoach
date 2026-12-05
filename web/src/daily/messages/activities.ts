/**
 * The daily view's words for the activities table: its panel, its legend, its rows, the
 * removal of a row and the fetch of activities from the platform.
 */
import type { components } from "@/api/schema";
import { catalogue } from "@/i18n/catalogue";

type EffortSource = components["schemas"]["EffortSource"];

/** How each source of an effort is named, after "effort", in one language. */
export type EffortSourceNames = Readonly<Record<EffortSource, string>>;

/** How each source of an effort is named, after "effort", in each language. */
export const EFFORT_SOURCE_NAMES = catalogue<EffortSourceNames>(
  {
    rated: "rated by you",
    level: "told by you",
    heart_rate: "estimated from heart rate",
    power: "estimated from power",
    pace: "estimated from pace",
    unknown: "unknown",
  },
  {
    rated: "noté par vous",
    level: "indiqué par vous",
    heart_rate: "estimé d'après la fréquence cardiaque",
    power: "estimé d'après la puissance",
    pace: "estimé d'après l'allure",
    unknown: "inconnu",
  },
);

/** The texts of the activities table, in each language. */
export const ACTIVITIES_MESSAGES = catalogue(
  {
    title: "Activities",
    hint: "Tap an effort to rate or correct it.",
    /**
     * @param activity - The activity, as the table names it.
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    savedFor: (activity: string, effort: number) => `Saved for ${activity}: ${String(effort)}/10.`,
    loading: "Loading activities.",
    empty: "No activity recorded yet: fetch them from the platform.",
    table: "Activities",
    date: "Date",
    activity: "Activity",
    duration: "Duration",
    distance: "Distance",
    effort: "Effort",
    remove: "Remove",
    pages: "Pages of activities",
    /**
     * @param total - How many there are.
     * @param since - The first day, written, `null` when unknown.
     * @returns The text.
     */
    count: (total: number, since: string | null) =>
      `${String(total)} ${total === 1 ? "activity" : "activities"}${since === null ? "" : `, since ${since}`}`,
    previous: "Previous",
    next: "Next",
    /**
     * @param page - The page shown.
     * @param count - How many there are.
     * @returns The text.
     */
    page: (page: number, count: number) => `Page ${String(page)} of ${String(count)}`,
    outlined: "Outlined",
    effortThatCounts: "the effort that counts",
    source: "Source",
    heartRate: "Heart rate",
    power: "Power",
    pace: "Pace or speed",
    rated: "Rated by you",
    /**
     * @param sport - The sport, named.
     * @returns The text.
     */
    unnamed: (sport: string) => `${sport} (no name)`,
    /**
     * @param activity - The activity, as the table names it.
     * @param said - Its effort, said.
     * @param isKnown - Whether its effort is known.
     * @returns The text.
     */
    rateLabel: (activity: string, said: string, isKnown: boolean) =>
      `${activity}: ${said}. ${isKnown ? "Change it" : "Rate it"}`,
    unrateable: "Another activity of this sport that day, or a mixed sport: it cannot be rated yet",
    /**
     * @param said - Its effort, said.
     * @returns The text.
     */
    unrateableSaid: (said: string) => `${said}:`,
    /**
     * @param band - The effort band, named.
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    heartRateTitle: (band: string, effort: number) =>
      `Heart rate: ${band} ${String(effort)} of 10, does not count`,
    heartRateApart: "Heart rate, does not count:",
    /**
     * @param label - Its name and day.
     * @returns The text.
     */
    removeLabel: (label: string) => `Remove ${label}`,
    /**
     * @param label - Its name and day.
     * @param hasEfforts - Whether efforts given to it left with it.
     * @returns The text.
     */
    removed: (label: string, hasEfforts: boolean) =>
      hasEfforts ? `Removed ${label}, with the effort given to it.` : `Removed ${label}.`,
    undo: "Undo",
    fetching: "Fetching activities.",
    fetchSince: "Fetch since",
    fetchSinceHint: "Leave empty to fetch the recent weeks.",
    fetch: "Fetch activities",
    /**
     * @param count - How many there are.
     * @param from - The first day, written.
     * @param to - The last day, written.
     * @param setAside - How many were set aside.
     * @returns The text.
     */
    fetched: (count: number, from: string, to: string, setAside: number) =>
      `Fetched ${String(count)} activit${count === 1 ? "y" : "ies"} from ${from} to ${to}${
        setAside === 0 ? "" : `, ${String(setAside)} set aside for impossible measurements`
      }.`,
  },
  {
    title: "Activités",
    hint: "Touchez un effort pour le noter ou le corriger.",
    /**
     * @param activity - The activity, as the table names it.
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    savedFor: (activity: string, effort: number) =>
      `Enregistré pour ${activity} : ${String(effort)}/10.`,
    loading: "Chargement des activités.",
    empty: "Aucune activité enregistrée pour l'instant : récupérez-les depuis la plateforme.",
    table: "Activités",
    date: "Date",
    activity: "Activité",
    duration: "Durée",
    distance: "Distance",
    effort: "Effort",
    remove: "Supprimer",
    pages: "Pages des activités",
    /**
     * @param total - How many there are.
     * @param since - The first day, written, `null` when unknown.
     * @returns The text.
     */
    count: (total: number, since: string | null) =>
      `${String(total)} ${total > 1 ? "activités" : "activité"}${since === null ? "" : `, depuis le ${since}`}`,
    previous: "Précédente",
    next: "Suivante",
    /**
     * @param page - The page shown.
     * @param count - How many there are.
     * @returns The text.
     */
    page: (page: number, count: number) => `Page ${String(page)} sur ${String(count)}`,
    outlined: "Encadré",
    effortThatCounts: "l'effort retenu",
    source: "Source",
    heartRate: "Fréquence cardiaque",
    power: "Puissance",
    pace: "Allure ou vitesse",
    rated: "Noté par vous",
    /**
     * @param sport - The sport, named.
     * @returns The text.
     */
    unnamed: (sport: string) => `${sport} (sans nom)`,
    /**
     * @param activity - The activity, as the table names it.
     * @param said - Its effort, said.
     * @param isKnown - Whether its effort is known.
     * @returns The text.
     */
    rateLabel: (activity: string, said: string, isKnown: boolean) =>
      `${activity} : ${said}. ${isKnown ? "Le modifier" : "Le noter"}`,
    unrateable:
      "Une autre activité de ce sport le même jour, ou un sport mixte : elle ne peut pas encore être notée",
    /**
     * @param said - Its effort, said.
     * @returns The text.
     */
    unrateableSaid: (said: string) => `${said} :`,
    /**
     * @param band - The effort band, named.
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    heartRateTitle: (band: string, effort: number) =>
      `Fréquence cardiaque : ${band} ${String(effort)} sur 10, non retenu`,
    heartRateApart: "Fréquence cardiaque, non retenue :",
    /**
     * @param label - Its name and day.
     * @returns The text.
     */
    removeLabel: (label: string) => `Supprimer ${label}`,
    /**
     * @param label - Its name and day.
     * @param hasEfforts - Whether efforts given to it left with it.
     * @returns The text.
     */
    removed: (label: string, hasEfforts: boolean) =>
      hasEfforts
        ? `Supprimé : ${label}, avec l'effort qui lui était attribué.`
        : `Supprimé : ${label}.`,
    undo: "Annuler",
    fetching: "Récupération des activités en cours.",
    fetchSince: "Récupérer depuis le",
    fetchSinceHint: "Laissez vide pour récupérer les dernières semaines.",
    fetch: "Récupérer les activités",
    /**
     * @param count - How many there are.
     * @param from - The first day, written.
     * @param to - The last day, written.
     * @param setAside - How many were set aside.
     * @returns The text.
     */
    fetched: (count: number, from: string, to: string, setAside: number) =>
      `${String(count)} ${count > 1 ? "activités récupérées" : "activité récupérée"} du ${from} au ${to}${
        setAside === 0
          ? ""
          : `, ${String(setAside)} ${setAside > 1 ? "écartées" : "écartée"} pour des mesures impossibles`
      }.`,
  },
);
