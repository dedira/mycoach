/**
 * What the athlete sees when a call to the API, or showing its answer, failed.
 */
import { useEffect } from "react";

import { isProblem, ServerFailure, Unreachable, UnreadableRecord } from "../api/errors";
import { ERROR_MESSAGES, type ErrorMessages, UNREADABLE_KIND_NAMES } from "../api/messages";
import {
  PROBLEM_MESSAGES,
  type ProblemMessages,
  REQUEST_INVALID,
  SOURCE_STEP_NAMES,
  writtenValues,
} from "../api/problems";
import { type Formats, useFormat } from "../format";
import { useMessages } from "../i18n/LanguageProvider";
import { COMPONENT_MESSAGES } from "./messages";

/** Everything a failure is said with, in the language of the app. */
export interface FailureWords {
  /** The words of the app's own errors. */
  readonly errors: ErrorMessages;
  /** What an unreadable value was meant to be. */
  readonly kindNames: (typeof UNREADABLE_KIND_NAMES)["en"];
  /** The words of each problem the API answers with. */
  readonly problems: ProblemMessages;
  /** The name of each step of a fetch. */
  readonly steps: (typeof SOURCE_STEP_NAMES)["en"];
  /** The formats of the app's language. */
  readonly formats: Formats;
}

/**
 * Read everything a failure is said with, in the language of the app.
 *
 * @returns The words.
 */
export function useFailureWords(): FailureWords {
  return {
    errors: useMessages(ERROR_MESSAGES),
    kindNames: useMessages(UNREADABLE_KIND_NAMES),
    problems: useMessages(PROBLEM_MESSAGES),
    steps: useMessages(SOURCE_STEP_NAMES),
    formats: useFormat(),
  };
}

/**
 * Show why a call failed, in the language of the app. A failure the app did not expect
 * is also written to the console, where the message sends the reader.
 *
 * @param props - The error.
 * @param props.error - What the call failed with.
 * @returns The message.
 */
export function ProblemMessage({ error }: { readonly error: unknown }) {
  const words = useFailureWords();
  const { unexpected } = useMessages(COMPONENT_MESSAGES);
  const described = describeFailure(error, words);
  const isExpected = described !== null;
  useEffect(() => {
    if (!isExpected) {
      console.error(error);
    }
  }, [error, isExpected]);
  return (
    <p role="alert" className="m-0 text-sm text-maximal-ink">
      {described ?? unexpected}
    </p>
  );
}

/**
 * Say in words what a call failed with: a problem by its code, an error of the app the
 * athlete can act on by its class, in the language of the app.
 *
 * @param error - What the call failed with.
 * @param words - Everything a failure is said with, in the language of the app.
 * @returns The words, or `null` for a failure the app did not expect.
 */
export function describeFailure(error: unknown, words: FailureWords): string | null {
  if (isProblem(error)) {
    if (error.code === REQUEST_INVALID) {
      return error.detail;
    }
    const isWorded = Object.hasOwn(words.problems, error.code);
    if (!isWorded) {
      return null;
    }
    const worded = words.problems[error.code];
    return typeof worded === "string"
      ? worded
      : worded(writtenValues(error, words.formats, words.steps));
  }
  if (error instanceof ServerFailure) {
    return words.errors.serverFailed(error.status);
  }
  if (error instanceof Unreachable) {
    return words.errors.unreachable;
  }
  if (error instanceof UnreadableRecord) {
    return words.errors.unreadable(words.kindNames[error.kind], error.value);
  }
  return null;
}
