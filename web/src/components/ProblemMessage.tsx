/**
 * What the athlete sees when a call to the API failed.
 */
import { isProblem, ServerFailure } from "../api/errors";

/** Said when the server could not be reached at all. */
const UNREACHABLE = "The coach cannot be reached. Is the server running?";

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
function describeFailure(error: unknown): string {
  if (isProblem(error)) {
    return error.detail;
  }
  if (error instanceof ServerFailure) {
    return error.message;
  }
  return UNREACHABLE;
}
