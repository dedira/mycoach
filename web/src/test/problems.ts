/**
 * Problems the API answers with, for the tests, and the words the app shows for them in
 * English, the language of the tests.
 */
import type { Problem } from "../api/errors";
import { UNREADABLE_KIND_NAMES, ERROR_MESSAGES } from "../api/messages";
import { PROBLEM_MESSAGES, SOURCE_STEP_NAMES } from "../api/problems";
import type { components } from "../api/schema";
import { describeFailure } from "../components/ProblemMessage";
import { formatsOf } from "../format";

type ErrorKind = components["schemas"]["ErrorKind"];
type ProblemCode = components["schemas"]["ProblemCode"];
type ErrorValues = components["schemas"]["ErrorValues"];

/**
 * Build a problem of the API contract.
 *
 * @param kind - The kind of the problem, which sets its status.
 * @param code - What went wrong.
 * @param values - What it names, none by default.
 * @param detail - The server's own sentence, shown only for a request it cannot read.
 * @returns The problem.
 */
export function problem(
  kind: ErrorKind,
  code: ProblemCode,
  values: Partial<ErrorValues> = {},
  detail = "The server's own sentence.",
): Problem {
  return { kind, code, detail, values: { names: [], ...values } };
}

/**
 * Say what the app shows for a problem, in English.
 *
 * @param answered - The problem.
 * @returns The words shown.
 */
export function wordsOf(answered: Problem): string {
  const words = describeFailure(answered, {
    errors: ERROR_MESSAGES.en,
    kindNames: UNREADABLE_KIND_NAMES.en,
    problems: PROBLEM_MESSAGES.en,
    steps: SOURCE_STEP_NAMES.en,
    formats: formatsOf("en"),
  });
  if (words === null) {
    throw new Error(`The app has no words for ${answered.code}.`);
  }
  return words;
}
