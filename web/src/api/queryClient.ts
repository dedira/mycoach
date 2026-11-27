/**
 * The query client of the app: how long data read from the API stays fresh, and which
 * failures are tried again.
 */
import { QueryClient } from "@tanstack/react-query";

import { isProblem, Unreachable, type Problem } from "./errors";

/** Kinds of error that pass by themselves: the server was busy or a service was away. */
const PASSING_KINDS: ReadonlySet<Problem["kind"]> = new Set(["busy", "unavailable"]);

/** Attempts after the first one for an error that passes by itself. */
const MAX_RETRIES = 2;

/**
 * Data read from the API is shown at once when a screen opens again, and read again in
 * the background once it is older than this.
 */
const FRESH_FOR_MS = 30_000;

/**
 * Tell whether a failed read is tried again: only for an error that passes by itself,
 * or when the server could not be reached, never for one the athlete must act on, a
 * failure of the server or a bug.
 *
 * @param failures - How many times the read was tried again already: 0 after the first
 * failure.
 * @param error - What it last failed with.
 * @returns Whether to try again.
 */
export function shouldRetry(failures: number, error: unknown): boolean {
  return passesByItself(error) && failures < MAX_RETRIES;
}

/**
 * Tell whether a failure passes by itself: the server was busy, a service was away, or
 * no answer came.
 *
 * @param error - What a call failed with.
 * @returns Whether asking again later may succeed.
 */
export function passesByItself(error: unknown): boolean {
  const isAway = error instanceof Unreachable;
  return isAway || (isProblem(error) && PASSING_KINDS.has(error.kind));
}

/**
 * Create the query client of the app. Requests are sent whether or not the device says
 * it is online: the server runs on the same computer.
 *
 * @param retryDelayMs - Wait before trying a read again; the library's growing wait when
 * left out, a test passing none.
 * @returns The client.
 */
export function createAppQueryClient(retryDelayMs?: number): QueryClient {
  const retryDelay = retryDelayMs === undefined ? {} : { retryDelay: retryDelayMs };
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: FRESH_FOR_MS,
        retry: shouldRetry,
        networkMode: "always",
        ...retryDelay,
      },
      mutations: { retry: false, networkMode: "always" },
    },
  });
}
