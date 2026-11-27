/**
 * What the athlete sees when a read of the API failed.
 */
import { isProblem } from "../api/queryClient";

/** Said when the server could not be reached at all. */
const UNREACHABLE = "The coach cannot be reached. Is the server running?";

/**
 * Show why a read failed, in the API's own words when it answered.
 *
 * @param props - The error.
 * @param props.error - What the read failed with.
 * @returns The message.
 */
export function ProblemMessage({ error }: { readonly error: unknown }) {
  return <p role="alert">{isProblem(error) ? error.detail : UNREACHABLE}</p>;
}
