/**
 * The daily view's words for the water-polo sessions of the activities table: the form
 * that adds one, its rows, the editor that corrects one, and the question about a long
 * duration.
 */
import type { components } from "@/api/schema";
import { catalogue } from "@/i18n/catalogue";

type WaterPoloKind = components["schemas"]["WaterPoloKind"];

/** A name for each kind of water-polo session, in one language. */
export type WaterPoloKindNames = Readonly<Record<WaterPoloKind, string>>;

/** Each kind's name, as the form offers it, in each language. */
export const WATER_POLO_KIND_NAMES = catalogue<WaterPoloKindNames>(
  { practice: "Practice", match: "Match" },
  { practice: "Entraînement", match: "Match" },
);

/** The name of a session of each kind, in each language. */
export const WATER_POLO_SESSION_NAMES = catalogue<WaterPoloKindNames>(
  { practice: "Water-polo practice", match: "Water-polo match" },
  { practice: "Entraînement de water-polo", match: "Match de water-polo" },
);

/** The texts of the water-polo sessions, in each language. */
export const WATER_POLO_MESSAGES = catalogue(
  {
    waterPolo: "Water-polo",
    add: "Add a water-polo session",
    day: "Day",
    kind: "Kind",
    /**
     * @param step - The minutes of a step.
     * @returns The text.
     */
    minus: (step: number) => `Minus ${String(step)} minutes`,
    /**
     * @param step - The minutes of a step.
     * @returns The text.
     */
    plus: (step: number) => `Plus ${String(step)} minutes`,
    duration: "Duration in minutes",
    minutes: "min",
    save: "Save",
    cancel: "Cancel",
    /**
     * @param session - The session, named.
     * @param duration - The duration, written.
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    saved: (session: string, duration: string, effort: number | null) =>
      `Saved ${session}: ${duration}, effort ${String(effort)}/10.`,
    unknownDuration: "duration unknown",
    reported: "reported",
    /**
     * @param label - Its name and day.
     * @param said - Its effort, said.
     * @returns The text.
     */
    correctLabel: (label: string, said: string) => `${label}: ${said}. Correct it`,
    /**
     * @param label - Its name and day.
     * @returns The text.
     */
    alreadyRemoved: (label: string) => `${label} was already removed.`,
    listedElsewhere: "It is listed on another page of the table.",
    /**
     * @param label - Its name and day.
     * @returns The text.
     */
    undoRemoval: (label: string) => `Undo the removal of ${label}`,
    confirmDuration: "Confirm the duration",
    /**
     * @param duration - The duration, written.
     * @returns The text.
     */
    longSession: (duration: string) =>
      `${duration} is a long water-polo session. Save it anyway, or change the duration.`,
    saveAnyway: "Save anyway",
  },
  {
    waterPolo: "Water-polo",
    add: "Ajouter une séance de water-polo",
    day: "Jour",
    kind: "Type",
    /**
     * @param step - The minutes of a step.
     * @returns The text.
     */
    minus: (step: number) => `Moins ${String(step)} minutes`,
    /**
     * @param step - The minutes of a step.
     * @returns The text.
     */
    plus: (step: number) => `Plus ${String(step)} minutes`,
    duration: "Durée en minutes",
    minutes: "min",
    save: "Enregistrer",
    cancel: "Annuler",
    /**
     * @param session - The session, named.
     * @param duration - The duration, written.
     * @param effort - The effort, from 1 to 10.
     * @returns The text.
     */
    saved: (session: string, duration: string, effort: number | null) =>
      `Enregistré : ${session}, ${duration}, effort ${String(effort)}/10.`,
    unknownDuration: "durée inconnue",
    reported: "déclarée",
    /**
     * @param label - Its name and day.
     * @param said - Its effort, said.
     * @returns The text.
     */
    correctLabel: (label: string, said: string) => `${label} : ${said}. La corriger`,
    /**
     * @param label - Its name and day.
     * @returns The text.
     */
    alreadyRemoved: (label: string) => `Déjà supprimé : ${label}.`,
    listedElsewhere: "Cette séance figure sur une autre page du tableau.",
    /**
     * @param label - Its name and day.
     * @returns The text.
     */
    undoRemoval: (label: string) => `Annuler la suppression de ${label}`,
    confirmDuration: "Confirmer la durée",
    /**
     * @param duration - The duration, written.
     * @returns The text.
     */
    longSession: (duration: string) =>
      `${duration}, c'est une longue séance de water-polo. Enregistrez-la quand même, ou modifiez la durée.`,
    saveAnyway: "Enregistrer quand même",
  },
);
