/**
 * What a call to the API can fail with: a problem the API answered, a failure the
 * server answered without one, or no answer at all.
 */
import type { components } from "./schema";

/** Body of every error answer of the API. */
export type Problem = components["schemas"]["Problem"];

/**
 * An error answer whose body is not a problem, such as one written by a proxy or a
 * server that failed before the API could answer.
 */
export class ServerFailure extends Error {
  /**
   * Describe the failure.
   *
   * @param status - The HTTP status of the answer.
   */
  constructor(readonly status: number) {
    super(`The server failed (status ${String(status)}).`);
    this.name = "ServerFailure";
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
    "detail" in value &&
    typeof value.detail === "string"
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
  const body: unknown = await response
    .clone()
    .json()
    .catch(() => undefined);
  if (!isProblem(body)) {
    throw new ServerFailure(response.status);
  }
  return response;
}
