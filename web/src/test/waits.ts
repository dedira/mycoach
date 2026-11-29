/**
 * Waits and sentences shared by the tests of the buttons that follow a slow job.
 */

/** Longest wait for a read asked again after a failure: one poll interval and margin. */
export const AFTER_ONE_POLL = { timeout: 4_000 };

/** What a button says once a read keeps failing for a passing reason. */
export const STILL_TRYING = "The coach cannot be reached for now; still trying.";
