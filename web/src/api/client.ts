/**
 * The typed client of the MyCoach API.
 *
 * Paths, parameters and records come from the types generated from the OpenAPI
 * document, so a call that does not match the contract fails the type check.
 */
import createClient from "openapi-fetch";

import type { paths } from "./schema";

/**
 * Create a client of the API.
 *
 * @param baseUrl - Origin of the API server; the page's own origin when empty, as when
 * the API serves the app or the development server forwards `/api` to it.
 * @returns The client.
 */
export function createApiClient(baseUrl = "") {
  return createClient<paths>({ baseUrl });
}
