/**
 * The athlete's words for values several screens name: intensities and yes or no
 * answers, in each language.
 */
import type { components } from "./api/schema";
import { catalogue } from "./i18n/catalogue";

type Intensity = components["schemas"]["Intensity"];

/** The name of each intensity, in each language. */
export const INTENSITY_NAMES = catalogue<Readonly<Record<Intensity, string>>>(
  { easy: "easy", moderate: "moderate", high: "high", maximal: "maximal" },
  { easy: "facile", moderate: "modérée", high: "élevée", maximal: "maximale" },
);

/** A yes or no answer, in lower case, in each language. */
export const ANSWER_NAMES = catalogue({ yes: "yes", no: "no" }, { yes: "oui", no: "non" });

/** A yes or no answer, in one language. */
export type AnswerNames = (typeof ANSWER_NAMES)["en"];

/**
 * Write a yes or no answer.
 *
 * @param answer - The answer.
 * @param names - The words of an answer, in the language of the app.
 * @returns Yes or no, in words.
 */
export function answerOf(answer: boolean, names: AnswerNames): string {
  return answer ? names.yes : names.no;
}
