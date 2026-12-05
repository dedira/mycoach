/**
 * The daily view's words for the coach's side: its tabs, the memory and the facts
 * recorded lately.
 */
import { catalogue } from "@/i18n/catalogue";

/** A tab of the coach's side. */
export type CoachTab = "chat" | "memory" | "recorded";

/** The name of each tab, in each language. */
export const TAB_NAMES = catalogue<Readonly<Record<CoachTab, string>>>(
  { chat: "Chat", memory: "Memory", recorded: "Recorded" },
  { chat: "Discussion", memory: "Mémoire", recorded: "Enregistré" },
);

/** The texts of the coach's side, in each language. */
export const COACH_MESSAGES = catalogue({ coach: "Coach" }, { coach: "Coach" });

/** The texts of the memory and of the facts recorded lately, in each language. */
export const MEMORY_MESSAGES = catalogue(
  {
    waiting: "Waiting for you",
    remembered: "Remembered",
    loading: "Loading the memory.",
    unavailable: "Not available: the memory could not be read.",
    nothingWaits: "Nothing waits for you.",
    rememberIt: "Remember it",
    notNow: "Not now",
    everyWeek: "Every week",
    restDays: "Rest days",
    longRuns: "Long runs",
    nothingRemembered: "Nothing remembered yet.",
    recordedLately: "Recorded lately",
    nothingRecorded: "Nothing recorded yet.",
    remove: "Remove",
    /**
     * @param fact - The fact, described.
     * @returns The text.
     */
    removeFact: (fact: string) => `Remove: ${fact}`,
  },
  {
    waiting: "En attente de votre accord",
    remembered: "Mémorisé",
    loading: "Chargement de la mémoire.",
    unavailable: "Indisponible : la mémoire n'a pas pu être lue.",
    nothingWaits: "Rien n'attend votre accord.",
    rememberIt: "Le retenir",
    notNow: "Pas maintenant",
    everyWeek: "Chaque semaine",
    restDays: "Jours de repos",
    longRuns: "Sorties longues",
    nothingRemembered: "Rien de mémorisé pour l'instant.",
    recordedLately: "Enregistré récemment",
    nothingRecorded: "Rien d'enregistré pour l'instant.",
    remove: "Supprimer",
    /**
     * @param fact - The fact, described.
     * @returns The text.
     */
    removeFact: (fact: string) => `Supprimer : ${fact}`,
  },
);
