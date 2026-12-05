/**
 * The language of the app, given to every component, and the athlete's way to change it.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { AppError } from "@/api/errors";

import type { Catalogue, Messages } from "./catalogue";
import { keepLanguage, storedLanguage, type Language } from "./language";

/** The language and how to change it. */
interface LanguageChoice {
  readonly language: Language;
  readonly choose: (language: Language) => void;
}

/** The language given to the app, missing outside the provider. */
const LanguageContext = createContext<LanguageChoice | null>(null);

/**
 * Give the language kept in the browser to the app, and keep the athlete's next choice.
 *
 * @param props - The app.
 * @param props.children - What reads the language.
 * @returns The provider.
 */
export function LanguageProvider({ children }: { readonly children: ReactNode }) {
  const [language, setLanguage] = useState(storedLanguage);
  const choose = useCallback((chosen: Language) => {
    keepLanguage(chosen);
    setLanguage(chosen);
  }, []);
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);
  const choice = useMemo(() => ({ language, choose }), [language, choose]);
  return <LanguageContext value={choice}>{children}</LanguageContext>;
}

/**
 * Read the language of the app.
 *
 * @returns The language and how to change it.
 * @throws {AppError} When used outside the provider, a fault of the app's wiring.
 */
export function useLanguage(): LanguageChoice {
  const choice = useContext(LanguageContext);
  if (choice === null) {
    throw new AppError("useLanguage is used outside LanguageProvider");
  }
  return choice;
}

/**
 * Read the messages of a catalogue in the language of the app.
 *
 * @param messages - The catalogue.
 * @returns Its record in the current language.
 */
export function useMessages<M extends Messages>(messages: Catalogue<M>): M {
  return messages[useLanguage().language];
}
