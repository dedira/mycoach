/**
 * How the app follows a slow operation the API runs as a job: asked about again until it
 * ends, or until the API answers a problem that will not pass by itself.
 */
import { isProblem } from "./errors";
import { passesByItself } from "./queryClient";

/**
 * Say whether reading a job failed for good, so that it is no longer followed.
 *
 * @param error - What the last read failed with, `null` when it did not.
 * @returns Whether the API answered a problem that will not pass by itself.
 */
export function isLasting(error: unknown): boolean {
  return isProblem(error) && !passesByItself(error);
}

/**
 * Make the wait between two reads of a job, for a query's `refetchInterval`.
 *
 * @param intervalMs - How long to wait while the job runs.
 * @param isOver - Whether the job as last read is over.
 * @returns The function giving the wait, or `false` once the job is over or its read
 * failed for good.
 */
export function pollUntilOver<Job>(
  intervalMs: number,
  isOver: (job: Job | undefined) => boolean,
): (query: { state: { data: Job | undefined; error: unknown } }) => number | false {
  return ({ state }) => (isOver(state.data) || isLasting(state.error) ? false : intervalMs);
}
