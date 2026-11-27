/**
 * What the athlete sees when a call to the API, or showing its answer, failed.
 */
import { useEffect } from "react";

import { AppError, isProblem } from "../api/errors";

/** Said for a failure the app did not expect: a bug, details in the browser's console. */
const UNEXPECTED = "Something went wrong in the app. Reload the page; details are in the console.";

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
  const isExpected = isProblem(error) || error instanceof AppError;
  useEffect(() => {
    if (!isExpected) {
      console.error(error);
    }
  }, [error, isExpected]);
  return (
    <p role="alert" className="m-0 text-sm text-maximal-ink">
      {describeFailure(error)}
    </p>
  );
}

/**
 * Say in words what a call failed with.
 *
 * @param error - What the call failed with.
 * @returns The words.
 */
export function describeFailure(error: unknown): string {
  if (isProblem(error)) {
    return error.detail;
  }
  if (error instanceof AppError) {
    return error.message;
  }
  return UNEXPECTED;
}
