/**
 * The typed client of the MyCoach API, and the query hooks screens read it with.
 *
 * Paths, parameters and records come from the types generated from the OpenAPI
 * document, so a call that does not match the contract fails the type check.
 */
import createClient from "openapi-fetch";
import createQueryHooks from "openapi-react-query";

import { fetchOrUnreachable, requireProblemOnError } from "./errors";
import type { components, paths } from "./schema";

/**
 * Create a client of the API.
 *
 * @param baseUrl - Origin of the API server, such as the page's own origin when the API
 * serves the app or the development server forwards `/api` to it.
 * @returns The client.
 */
export function createApiClient(baseUrl: string) {
  return createClient<paths>({ baseUrl, fetch: sendRequest });
}

/**
 * Send a request with the browser's `fetch` as it is when the request is sent, not as
 * it was when the client was created, so a test's simulated server receives it.
 *
 * @param request - The request.
 * @param init - Further options of the request, passed on as given.
 * @returns The answer; an error answer always carries a problem.
 * @throws {Unreachable} When no answer came.
 * @throws {ServerFailure} When an error answer carries no problem.
 */
async function sendRequest(request: Request, init?: RequestInit): Promise<Response> {
  return requireProblemOnError(await fetchOrUnreachable(request, init));
}

/**
 * Create the query hooks of the API, typed by the contract.
 *
 * @param baseUrl - Origin of the API server.
 * @returns The hooks: `useQuery` for reads, `useMutation` for writes.
 */
export function createApiHooks(baseUrl: string) {
  return createQueryHooks(createApiClient(baseUrl));
}

/** The week of today, as the week routes name it. */
export const CURRENT_WEEK: components["schemas"]["Week"] = "current";

/** Address of what is due today: the debrief question the chat opens on. */
export const TODAY_PATH = "/api/v1/today";

/** Address of the memory, read again once a message or a decision may have changed it. */
export const MEMORY_PATH = "/api/v1/memory";

/** Address of the recorded activities, a page at a time, with their efforts. */
export const ACTIVITIES_PATH = "/api/v1/activities";

/** Address that records an effort tapped on a recorded activity, or a new one replacing it. */
export const EFFORTS_PATH = "/api/v1/efforts";

/** Address that sets a recorded activity aside, with the efforts given to it. */
export const REMOVE_ACTIVITY_PATH = "/api/v1/activities/{activity_id}/removal";

/** Address that brings a removed activity back, with the efforts given to it. */
export const RESTORE_ACTIVITY_PATH = "/api/v1/activities/{activity_id}/restore";

/** Address that records a water-polo session added from the activities table. */
export const WATER_POLO_SESSIONS_PATH = "/api/v1/water-polo/sessions";

/** Address that records a new duration and effort for a listed water-polo session. */
export const WATER_POLO_CORRECTIONS_PATH = "/api/v1/water-polo/corrections";

/** Address that removes a listed water-polo session with every report of it. */
export const WATER_POLO_REMOVALS_PATH = "/api/v1/water-polo/removals";

/** Address that records again the reports of a water-polo session just removed. */
export const WATER_POLO_RESTORES_PATH = "/api/v1/water-polo/restores";

/** Address of what the coach reads about the athlete, by section. */
export const PROFILE_PATH = "/api/v1/profile";

/** Saves the Morphology section of the profile. */
export const PROFILE_MORPHOLOGY_PATH = "/api/v1/profile/morphology";

/** Saves the Performance section of the profile. */
export const PROFILE_PERFORMANCE_PATH = "/api/v1/profile/performance";

/** Saves the Goals section of the profile. */
export const PROFILE_GOALS_PATH = "/api/v1/profile/goals";

/** Saves the sports of the Profile section. */
export const PROFILE_SPORTS_PATH = "/api/v1/profile/sports";

/** Saves the Health section of the profile. */
export const PROFILE_HEALTH_PATH = "/api/v1/profile/health";

/** Saves the Interaction preferences section of the profile. */
export const PROFILE_INTERACTION_PATH = "/api/v1/profile/interaction";

/** Saves the Constraints and availability section of the profile. */
export const PROFILE_CONSTRAINTS_PATH = "/api/v1/profile/constraints";

/** Address of the recorded facts, read again once a message or a removal changed them. */
export const FACTS_PATH = "/api/v1/facts";

/** Address that starts a fetch of the latest activities. */
export const FETCHES_PATH = "/api/v1/fetches";

/** Address of the fetch asked for last, found again when the view opens. */
export const FETCHES_LATEST_PATH = "/api/v1/fetches/latest";

/** Address of one fetch, polled until it ends. */
export const FETCH_JOB_PATH = "/api/v1/fetches/{job_id}";

/** Address of a planned week, read again once the memory or a message changed its checks. */
export const WEEK_PATH = "/api/v1/weeks/{week}";

/**
 * Address of the replanning of this week asked for last, read again after each change
 * that may have asked for one: a message processed, a fetch, an effort tapped or a memory
 * change accepted.
 */
export const WEEK_REPLANS_LATEST_PATH = "/api/v1/week-replans/latest";

/** Address that brings the previous version of a week back, with the athlete as author. */
export const WEEK_RESTORE_PATH = "/api/v1/weeks/{week}/restore";

/** Address of the load of the recent calendar weeks, done and targeted by their plans. */
export const WEEKLY_LOAD_PATH = "/api/v1/load/weeks";

/** Address of where today sits in the season, between the athlete's A races. */
export const SEASON_PATH = "/api/v1/season";

/** The query hooks of the API served from the page's own origin. */
export const api = createApiHooks(window.location.origin);
