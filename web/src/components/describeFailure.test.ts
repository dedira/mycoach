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

  it("writes the days, figures and names a problem gives in the app's language", () => {
    const reversed = problem("invalid", "fetch_window_reversed", {
      first: "2020-03-10",
      last: "2020-03-02",
    });
    const tooLong = problem("invalid", "fetch_window_too_long", {
      first: "2019-01-01",
      last: "2020-03-02",
      count: 427,
      limit: 366,
    });
    const afterToday = problem("invalid", "fetch_after_today", {
      last: "2020-03-12",
      today: "2020-03-10",
    });
    const unreadable = problem("conflict", "profile_file_unreadable", {
      names: ["athlete.yaml"],
    });
    const spent = problem("budget_spent", "model_budget_spent", {
      count: 1200000,
      limit: 1000000,
    });
    const doneLater = problem("invalid", "future_day", { first: "2020-03-12" });

    expect(describeFailure(reversed, wordsIn("fr"))).toBe(
      "Le premier jour, mardi 10 mars 2020, vient après le dernier, lundi 2 mars 2020 : inversez-les ou changez-les.",
    );
    expect(describeFailure(tooLong, wordsIn("en"))).toBe(
      "From Tuesday, 1 January 2019 to Monday, 2 March 2020 is 427 days, more than 366: fetch it in parts.",
    );
    expect(describeFailure(tooLong, wordsIn("fr"))).toBe(
      "Du mardi 1 janvier 2019 au lundi 2 mars 2020, il y a 427 jours, plus de 366 : récupérez-les en plusieurs fois.",
    );
    expect(describeFailure(afterToday, wordsIn("en"))).toBe(
      "The last day, Thursday, 12 March 2020, is after today, Tuesday, 10 March 2020: no activity yet.",
    );
    expect(describeFailure(unreadable, wordsIn("fr"))).toBe(
      "athlete.yaml est illisible : corrigez le fichier avant d'enregistrer cette section.",
    );
    expect(describeFailure(spent, wordsIn("en"))).toBe(
      "The monthly token budget is spent: 1,200,000 of 1,000,000 tokens.",
    );
    expect(describeFailure(doneLater, wordsIn("en"))).toBe(
      "Thursday, 12 March 2020: a day cannot be after today.",
    );
    expect(
      describeFailure(problem("invalid", "past_race", { names: ["races.2.date"] }), wordsIn("fr")),
    ).toBe("races.2.date : une course ne peut pas être ajoutée ou déplacée avant aujourd'hui.");
  });

  it("says a source failed without a step when the answer names none", () => {
    const failed = problem("upstream", "source_failed", { source: "Garmin" });
    const unnamed = problem("unavailable", "source_rate_limited");

    expect(describeFailure(failed, wordsIn("en"))).toBe("Garmin failed: try again later.");
    expect(describeFailure(failed, wordsIn("fr"))).toBe(
      "Garmin a rencontré une erreur : réessayez plus tard.",
    );
    expect(describeFailure(unnamed, wordsIn("en"))).toBe(
      "The activity source is asked too often: try again later.",
    );
    expect(describeFailure(unnamed, wordsIn("fr"))).toBe(
      "La source des activités est trop sollicitée : réessayez plus tard.",
    );
  });

  it("says what an answer stored without values is about, without them", () => {
    expect(describeFailure(problem("budget_spent", "model_budget_spent"), wordsIn("en"))).toBe(
      "The monthly token budget is spent.",
    );
    expect(describeFailure(problem("invalid", "future_day"), wordsIn("fr"))).toBe(
      "Une date ne peut pas être après aujourd'hui.",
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
