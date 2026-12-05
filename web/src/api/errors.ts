/**
 * What a call to the API can fail with: a problem the API answered, a failure the
 * server answered without one, or no answer at all.
 */
import type { components } from "./schema";

/** Body of every error answer of the API. */
export type Problem = components["schemas"]["Problem"];

/** Kind of the problem answered for what the API does not have, such as no job yet. */
export const NOT_FOUND: components["schemas"]["ErrorKind"] = "not_found";

/** Kind of the problem answered for a request that clashes with one under way. */
export const CONFLICT: components["schemas"]["ErrorKind"] = "conflict";

/**
 * Tell whether a call was refused for clashing with one under way.
 *
 * @param error - What the call failed with, `null` when it did not.
 * @returns Whether the API answered a conflict.
 */
export function isConflict(error: unknown): boolean {
  return isProblem(error) && error.kind === CONFLICT;
}

/**
 * Tell whether a call named something the API does not have.
 *
 * @param error - What the call failed with, `null` when it did not.
 * @returns Whether the API answered that it found nothing.
 */
export function isNotFound(error: unknown): boolean {
  return isProblem(error) && error.kind === NOT_FOUND;
}

/**
 * Base of every error the app raises itself. Its message is in English, for the console;
 * where it is shown, the app words it by its class in the language of the app.
 */
export class AppError extends Error {
  /**
   * Describe the error.
   *
   * @param message - What went wrong, in English.
   * @param options - The error that caused it, kept for the console.
   */
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = new.target.name;
  }
}

/**
 * An error answer whose body is not a problem, such as one written by a proxy or a
 * server that failed before the API could answer.
 */
export class ServerFailure extends AppError {
  /**
   * Describe the failure.
   *
   * @param status - The HTTP status of the answer.
   * @param options - The error met while reading its body, if any.
   */
  constructor(
    readonly status: number,
    options?: ErrorOptions,
  ) {
    super(`The server failed (status ${String(status)}).`, options);
  }
}

/** What a value the app cannot read was meant to be. */
export type UnreadableKind = "day" | "fact";

/** A value the API returned that the app cannot show, such as a malformed day. */
export class UnreadableRecord extends AppError {
  /**
   * Describe the value.
   *
   * @param kind - What it was meant to be.
   * @param value - The value as the API sent it.
   */
  constructor(
    readonly kind: UnreadableKind,
    readonly value: string,
  ) {
    super(`The coach sent a ${kind} the app cannot read: ${value}`);
  }
}

/** No answer came from the server: it is stopped, or the network is down. */
export class Unreachable extends AppError {
  /**
   * Describe the failure.
   *
   * @param cause - What `fetch` rejected with.
   */
  constructor(cause: unknown) {
    super("The coach cannot be reached. Is the server running?", { cause });
  }
}

/**
 * Send a request, a missing answer said as {@link Unreachable}; a request the app
 * cancelled stays as it is.
 *
 * @param request - The request.
 * @param init - Further options of the request.
 * @returns The answer.
 * @throws {Unreachable} When no answer came.
 */
export async function fetchOrUnreachable(request: Request, init?: RequestInit): Promise<Response> {
  try {
    return await globalThis.fetch(request, init);
  } catch (cause) {
    const isCancelled = cause instanceof Error && cause.name === "AbortError";
    if (isCancelled) {
      throw cause;
    }
    throw new Unreachable(cause);
  }
}

/**
 * Tell whether a value is a problem answered by the API.
 *
 * @param value - What a request failed with, or an answer's body.
 * @returns Whether it has the shape of a problem.
 */
export function isProblem(value: unknown): value is Problem {
  return (
    typeof value === "object" &&
    value !== null &&
    "kind" in value &&
    typeof value.kind === "string" &&
    "code" in value &&
    typeof value.code === "string" &&
    "detail" in value &&
    typeof value.detail === "string" &&
    "values" in value &&
    typeof value.values === "object" &&
    value.values !== null &&
    "names" in value.values &&
    Array.isArray(value.values.names)
  );
}

/**
 * Check an answer of the API: an error answer must carry a problem.
 *
 * @param response - The answer.
 * @returns The answer, unchanged.
 * @throws {ServerFailure} When an error answer carries no problem.
 */
export async function requireProblemOnError(response: Response): Promise<Response> {
  if (response.ok) {
    return response;
  }
  let body: unknown;
  try {
    body = await response.clone().json();
  } catch (cause) {
    throw new ServerFailure(response.status, { cause });
  }
  if (!isProblem(body)) {
    throw new ServerFailure(response.status);
  }
  return response;
}
