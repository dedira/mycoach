/**
 * What the athlete sees when a call to the API, or showing its answer, failed.
 */
import { useEffect } from "react";

import { AppError, isProblem, ServerFailure, Unreachable, UnreadableRecord } from "../api/errors";
import { ERROR_MESSAGES, type ErrorMessages } from "../api/messages";
import { useMessages } from "../i18n/LanguageProvider";
import { COMPONENT_MESSAGES } from "./messages";

/**
 * Show why a call failed: in the API's own words when it answered with a problem. A
 * failure the app did not expect is also written to the console, where the message
 * sends the reader.
 *
 * @param props - The error.
 * @param props.error - What the call failed with.
 * @returns The message.
 */
export function ProblemMessage({ error }: { readonly error: unknown }) {
  const errorMessages = useMessages(ERROR_MESSAGES);
  const { unexpected } = useMessages(COMPONENT_MESSAGES);
  const isExpected = isProblem(error) || error instanceof AppError;
  useEffect(() => {
    if (!isExpected) {
      console.error(error);
    }
  }, [error, isExpected]);
  return (
    <p role="alert" className="m-0 text-sm text-maximal-ink">
      {describeFailure(error, errorMessages) ?? unexpected}
    </p>
  );
}

/**
 * Say in words what a call failed with: a problem in the API's own words, an error of
 * the app by its class, in the language of the app.
 *
 * @param error - What the call failed with.
 * @param messages - The words of the app's own errors, in the language of the app.
 * @returns The words, or `null` for a failure the app did not expect.
 */
export function describeFailure(error: unknown, messages: ErrorMessages): string | null {
  if (isProblem(error)) {
    return error.detail;
  }
  if (error instanceof ServerFailure) {
    return messages.serverFailed(error.status);
  }
  if (error instanceof Unreachable) {
    return messages.unreachable;
  }
  if (error instanceof UnreadableRecord) {
    return messages.unreadable(error.kind, error.value);
  }
  if (error instanceof AppError) {
    return messages.appFault(error.message);
  }
  return null;
}
