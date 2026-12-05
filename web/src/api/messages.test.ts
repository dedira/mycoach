/**
 * Tests of the words of the app's own errors that take values, in each language.
 */
import { describe, expect, it } from "vitest";

import { ERROR_MESSAGES } from "./messages";

/** An error's message, kept for the console. */
const LOGGED = "The coach sent a day the app cannot read: 2026-02-30";

describe("ERROR_MESSAGES", () => {
  it("says the server failed, with its status", () => {
    expect(ERROR_MESSAGES.en.serverFailed(502)).toBe("The server failed (status 502).");
    expect(ERROR_MESSAGES.fr.serverFailed(502)).toBe("Le serveur a échoué (statut 502).");
  });

  it("says a value cannot be read", () => {
    expect(ERROR_MESSAGES.en.unreadable("day", "2026-02-30")).toBe(LOGGED);
    expect(ERROR_MESSAGES.fr.unreadable("fact", "{}")).toBe(
      "Le coach a envoyé une information que l'application ne sait pas lire : {}",
    );
  });

  it("says the app failed", () => {
    expect(ERROR_MESSAGES.en.appFault(LOGGED)).toBe(LOGGED);
    expect(ERROR_MESSAGES.fr.appFault(LOGGED)).toBe(
      "Un problème est survenu dans l'application. Rechargez la page.",
    );
  });
});
