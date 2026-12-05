/**
 * The app's own texts of the shared components: the effort bands, and what a failure or
 * a wait says.
 */
import { catalogue } from "../i18n/catalogue";
import { useMessages } from "../i18n/LanguageProvider";
import type { Tone } from "./EffortBadge";

/** The athlete's word for each band, in one language. */
export type ToneNames = Readonly<Record<Tone, string>>;

/** The athlete's word for each band, in each language. */
export const TONE_NAMES = catalogue<ToneNames>(
  {
    rest: "Rest",
    easy: "Easy",
    moderate: "Moderate",
    high: "High",
    maximal: "Maximal",
  },
  {
    rest: "Repos",
    easy: "Facile",
    moderate: "Modéré",
    high: "Élevé",
    maximal: "Maximal",
  },
);

/**
 * Read the athlete's word for each band in the language of the app.
 *
 * @returns The word of each band.
 */
export function useToneNames(): ToneNames {
  return useMessages(TONE_NAMES);
}

/** What the shared components say, in each language. */
export const COMPONENT_MESSAGES = catalogue(
  {
    unexpected: "Something went wrong in the app. Reload the page; details are in the console.",
    stale: "Could not refresh: this may be out of date.",
    stillTrying: "The coach cannot be reached for now; still trying.",
  },
  {
    unexpected:
      "Un problème est survenu dans l'application. Rechargez la page ; les détails sont dans la console.",
    stale: "Actualisation impossible : ces informations ne sont peut-être plus à jour.",
    stillTrying: "Le coach est injoignable pour l'instant ; nouvel essai en cours.",
  },
);
