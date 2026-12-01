/**
 * Where a slow job asked from a button is, as the button shows it: running, ended, or
 * failed to be asked or read, the latest attempt hiding what the one before said.
 */
import { isFinished, lastingError, SUCCEEDED } from "./jobs";
import type { components } from "./schema";
import { useKeepsFailing } from "./useKeepsFailing";

type JobStatus = components["schemas"]["JobStatus"];

/** The request asking for the job, as a mutation hook gives it. */
interface Ask {
  /** Whether it is on its way. */
  readonly isPending: boolean;
  /** Whether it failed. */
  readonly isError: boolean;
}

/** The read of the job, as a query hook gives it. */
interface JobRead {
  /** The job as last read, `undefined` before. */
  readonly data: { readonly status: JobStatus } | undefined;
  /** Whether the last read failed. */
  readonly isError: boolean;
  /** What it last failed with. */
  readonly error: unknown;
  /** When it last succeeded, `0` before a first success. */
  readonly dataUpdatedAt: number;
  /** How many times it failed since it was created. */
  readonly errorUpdateCount: number;
}

/** What a job button shows. */
export interface JobProgress {
  /** The job is asked for, queued or running. */
  readonly isRunning: boolean;
  /** No new attempt hides what the last job ended with. */
  readonly isPreviousShown: boolean;
  /** A read of the job failed for good, and no new attempt hides it; `null` otherwise. */
  readonly shownJobError: unknown;
  /** Reads keep failing for a passing reason while the job runs. */
  readonly isStillTrying: boolean;
  /** The job ended with its result. */
  readonly hasSucceeded: boolean;
}

/**
 * Tell where a job asked from a button is.
 *
 * @param ask - The request asking for it.
 * @param job - The read following it.
 * @param hasJob - Whether a job was asked for, so it is followed.
 * @returns What the button shows.
 */
export function useJobProgress(ask: Ask, job: JobRead, hasJob: boolean): JobProgress {
  const jobError = lastingError(job);
  const hasLastingFailure = jobError !== null;
  const isRunning = ask.isPending || (hasJob && !hasLastingFailure && !isFinished(job.data));
  const isAskSent = ask.isPending || ask.isError;
  const keepsFailing = useKeepsFailing(job);
  return {
    isRunning,
    isPreviousShown: !isRunning && !ask.isError,
    shownJobError: isAskSent ? null : jobError,
    isStillTrying: keepsFailing && isRunning && !isAskSent,
    hasSucceeded: job.data?.status === SUCCEEDED,
  };
}
