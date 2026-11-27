/**
 * The query client of the app: how long data read from the API stays fresh, and which
 * failures are tried again.
 */
import { QueryClient } from "@tanstack/react-query";

import { isProblem, ServerFailure, type Problem } from "./errors";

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
 * or when the server could not be reached, never for one the athlete must act on or a
 * failure of the server.
 *
 * @param failures - How many times the read was tried again already: 0 after the first
 * failure.
 * @param error - What it last failed with.
 * @returns Whether to try again.
 */
export function shouldRetry(failures: number, error: unknown): boolean {
  const isUnreachable = !isProblem(error) && !(error instanceof ServerFailure);
  const passes = isUnreachable || (isProblem(error) && PASSING_KINDS.has(error.kind));
  return passes && failures < MAX_RETRIES;
}

/**
 * Create the query client of the app.
 *
 * @returns The client.
 */
export function createAppQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: FRESH_FOR_MS, retry: shouldRetry },
      mutations: { retry: false },
    },
  });
}
