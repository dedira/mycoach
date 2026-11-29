/**
 * How the app follows a slow operation the API runs as a job: asked about again until it
 * ends, or until the API answers a problem that will not pass by itself, and never read
 * again once it ended, since it will not change any more.
 */
import { isProblem } from "./errors";
import { passesByItself } from "./queryClient";
import type { components } from "./schema";

type JobStatus = components["schemas"]["JobStatus"];

/** Status of a job that ended with its result. */
export const SUCCEEDED: JobStatus = "succeeded";

/** Status of a job that ended without its result. */
export const FAILED: JobStatus = "failed";

/** Statuses of a job that is over: it will not change any more. */
const FINISHED: ReadonlySet<JobStatus> = new Set([SUCCEEDED, FAILED]);

/** How often a slow job, such as a fetch or a week proposal, is asked about again. */
export const SLOW_JOB_POLL_MS = 2_000;

/** A job as the app reads it: only its status matters to follow it. */
interface Followed {
  /** Where the job is. */
  readonly status: JobStatus;
}

/**
 * Tell whether a job is over.
 *
 * @param job - The job, `undefined` before it is first read.
 * @returns Whether it succeeded or failed.
 */
export function isFinished(job: Followed | undefined): boolean {
  return job !== undefined && FINISHED.has(job.status);
}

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
 * Give the error of a read to show: only one that will not pass by itself, since a read
 * failing for a passing reason is asked again and what it showed still holds.
 *
 * @param read - The read.
 * @param read.isError - Whether its last attempt failed.
 * @param read.error - What it failed with.
 * @returns The error to show, or `null` when there is none to show.
 */
export function lastingError(read: { isError: boolean; error: unknown }): unknown {
  return read.isError && isLasting(read.error) ? read.error : null;
}

/**
 * Make the wait before a read that never goes stale is asked again, for a query's
 * `refetchInterval`: only while its last failure may pass by itself.
 *
 * @param intervalMs - How long to wait after a failure that may pass.
 * @returns The function giving the wait, or `false` once the read succeeded or failed
 * for good.
 */
export function retryWhilePassing(
  intervalMs: number,
): (query: { state: { error: unknown } }) => number | false {
  return ({ state }) => (state.error == null || isLasting(state.error) ? false : intervalMs);
}

/**
 * Make the wait between two reads of a job, for a query's `refetchInterval`: a busy
 * server, a server away or an answer without a problem, as from a restarting proxy, is
 * asked about again.
 *
 * @param intervalMs - How long to wait while the job runs.
 * @returns The function giving the wait, or `false` once the job is over or its read
 * failed for good.
 */
export function pollUntilFinished(
  intervalMs: number,
): (query: { state: { data: Followed | undefined; error: unknown } }) => number | false {
  return ({ state }) => (isFinished(state.data) || isLasting(state.error) ? false : intervalMs);
}

/**
 * Say how long a job read stays fresh, for a query's `staleTime`: for ever once the job
 * is over, so a finished job is never read again.
 *
 * @param query - The query reading the job.
 * @param query.state - What it read last.
 * @param query.state.data - The job as last read.
 * @returns How long the read stays fresh, in milliseconds.
 */
export function freshUntilFinished(query: { state: { data: Followed | undefined } }): number {
  return isFinished(query.state.data) ? Infinity : 0;
}
