/**
 * The app's own words for the errors it raises itself, worded by their class where they
 * are shown. Each error keeps its English message for the console.
 */
import { catalogue } from "../i18n/catalogue";

import type { UnreadableKind } from "./errors";

/** What a value the app cannot read was meant to be, with its article, in each language. */
export const UNREADABLE_KIND_NAMES = catalogue<Readonly<Record<UnreadableKind, string>>>(
  { day: "a day", fact: "a fact" },
  { day: "une date", fact: "une information" },
);

/** The words of the app's own errors, in each language. */
export const ERROR_MESSAGES = catalogue(
  {
    /**
     * @param status - The HTTP status of the answer.
     * @returns Why the call failed.
     */
    serverFailed: (status: number) => `The server failed (status ${String(status)}).`,
    unreachable: "The coach cannot be reached. Is the server running?",
    /**
     * @param kind - What the value was meant to be, named with its article.
     * @param value - The value as the API sent it.
     * @returns Why the value cannot be shown.
     */
    unreadable: (kind: string, value: string) =>
      `The coach sent ${kind} the app cannot read: ${value}`,
  },
  {
    /**
     * @param status - The HTTP status of the answer.
     * @returns Why the call failed.
     */
    serverFailed: (status: number) => `Le serveur a échoué (statut ${String(status)}).`,
    unreachable: "Le coach est injoignable. Le serveur est-il démarré ?",
    /**
     * @param kind - What the value was meant to be, named with its article.
     * @param value - The value as the API sent it.
     * @returns Why the value cannot be shown.
     */
    unreadable: (kind: string, value: string) =>
      `Le coach a envoyé ${kind} que l'application ne sait pas lire : ${value}`,
  },
);

/** The words of the app's own errors, in one language. */
export type ErrorMessages = (typeof ERROR_MESSAGES)["en"];
