/**
 * Tests of the words a failure is said with, in each language.
 */
import { describe, expect, it } from "vitest";

import { ERROR_MESSAGES, UNREADABLE_KIND_NAMES } from "../api/messages";
import { PROBLEM_MESSAGES, SOURCE_STEP_NAMES } from "../api/problems";
import { formatsOf } from "../format";
import type { Language } from "../i18n/language";
import { problem } from "../test/problems";
import { describeFailure, type FailureWords } from "./ProblemMessage";

/**
 * Gather the words of a language.
 *
 * @param language - The language.
 * @returns Its words.
 */
function wordsIn(language: Language): FailureWords {
  return {
    errors: ERROR_MESSAGES[language],
    kindNames: UNREADABLE_KIND_NAMES[language],
    problems: PROBLEM_MESSAGES[language],
    steps: SOURCE_STEP_NAMES[language],
    formats: formatsOf(language),
  };
}

/** A key refused by the activity source while searching activities. */
const REFUSED_KEY = problem("upstream", "source_key_refused", {
  source: "Garmin",
  step: "activity_search",
});

describe("describeFailure", () => {
  it("names the source and the step a fetch failed at, in each language", () => {
    expect(describeFailure(REFUSED_KEY, wordsIn("en"))).toBe(
      "Garmin refused the personal API key during the activity search: create a new key and put it in the settings.",
    );
    expect(describeFailure(REFUSED_KEY, wordsIn("fr"))).toBe(
      "Garmin a refusé la clé d'API personnelle pendant l'étape « recherche des activités » : créez une nouvelle clé et mettez-la dans les réglages.",
    );
  });

  it("writes the days and the names a problem gives in the app's language", () => {
    const reversed = problem("invalid", "fetch_window_reversed", {
      first: "2020-03-10",
      last: "2020-03-02",
    });
    const pastRaces = problem("invalid", "past_race", { names: ["Trail A", "Trail B"] });

    expect(describeFailure(reversed, wordsIn("fr"))).toBe(
      "Le premier jour, mardi 10 mars 2020, vient après le dernier, lundi 2 mars 2020 : inversez-les ou changez-les.",
    );
    expect(describeFailure(pastRaces, wordsIn("fr"))).toBe(
      "Trail A et Trail B : une course ne peut pas être ajoutée ou déplacée avant aujourd'hui.",
    );
  });

  it("shows the server's detail for a request it cannot read", () => {
    const refused = problem("invalid", "request_invalid", {}, "body.weight_kg too low");

    expect(describeFailure(refused, wordsIn("fr"))).toBe("body.weight_kg too low");
  });

  it("has no words for a code the app does not know", () => {
    const unknown = { ...REFUSED_KEY, code: "newer_code" } as unknown as typeof REFUSED_KEY;

    expect(describeFailure(unknown, wordsIn("en"))).toBeNull();
  });
});
