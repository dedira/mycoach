/**
 * The languages of the app's own texts, and the one the browser keeps (ADR 0029). The
 * coach's words, written by the model, are not translated.
 */

/** A language of the app. */
export type Language = "fr" | "en";

/** The language when the athlete never chose one. */
export const DEFAULT_LANGUAGE: Language = "fr";

/** The locale of the dates and numbers of each language. */
export const LOCALES: Readonly<Record<Language, string>> = { fr: "fr-FR", en: "en-GB" };

/** Every language, in the order the switch offers them, each in its own words. */
export const LANGUAGE_NAMES: Readonly<Record<Language, string>> = {
  fr: "Français",
  en: "English",
};

/** Key of the athlete's choice in the browser's local storage. */
export const LANGUAGE_STORAGE_KEY = "mycoach.language";

/**
 * Tell whether a value is a language of the app.
 *
 * @param value - The value.
 * @returns Whether it is one.
 */
export function isLanguage(value: string | null): value is Language {
  return value !== null && Object.hasOwn(LANGUAGE_NAMES, value);
}

/**
 * Read the language the athlete chose in this browser.
 *
 * @returns The language kept, or the default when none is kept or the one kept is unknown.
 */
export function storedLanguage(): Language {
  const kept = localStorage.getItem(LANGUAGE_STORAGE_KEY);
  return isLanguage(kept) ? kept : DEFAULT_LANGUAGE;
}

/**
 * Keep the athlete's choice in this browser.
 *
 * @param language - The language chosen.
 */
export function keepLanguage(language: Language): void {
  localStorage.setItem(LANGUAGE_STORAGE_KEY, language);
}
