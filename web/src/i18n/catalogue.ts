/**
 * Typed catalogues of the app's own texts, one record per language with the same keys.
 */
import type { Language } from "./language";

/** A message: a text, or a function of typed values for figures and plurals. */
type Message = string | ((...values: never[]) => string);

/** The messages of one language. */
export type Messages = Readonly<Record<string, Message>>;

/** A catalogue: the same messages in every language. */
export type Catalogue<M extends Messages> = Readonly<Record<Language, M>>;

/**
 * Build a catalogue, the French record holding every key of the English one with the
 * same signature, so a missing translation fails the type check.
 *
 * @param en - The English messages.
 * @param fr - The French messages.
 * @returns The catalogue.
 */
export function catalogue<M extends Messages>(
  en: M,
  fr: { readonly [K in keyof M]: M[K] },
): Catalogue<M> {
  return { en, fr };
}
