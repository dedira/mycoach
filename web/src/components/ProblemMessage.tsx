/**
 * What the athlete sees when a call to the API, or showing its answer, failed.
 */
import { AppError, isProblem, isUnreachable } from "../api/errors";

/** Said when the server could not be reached at all. */
const UNREACHABLE = "The coach cannot be reached. Is the server running?";

/** Said for a failure the app did not expect: a bug, details in the browser's console. */
const UNEXPECTED = "Something went wrong in the app. Reload the page; details are in the console.";

/**
 * Show why a call failed: in the API's own words when it answered with a problem.
 *
 * @param props - The error.
 * @param props.error - What the call failed with.
 * @returns The message.
 */
export function ProblemMessage({ error }: { readonly error: unknown }) {
  return <p role="alert">{describeFailure(error)}</p>;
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
  if (isUnreachable(error)) {
    return UNREACHABLE;
  }
  return UNEXPECTED;
}
