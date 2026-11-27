/**
 * Records of the API contract for the tests, typed by the generated schema so a change
 * of the contract breaks the tests that use them.
 */
import type { components } from "../api/schema";

type DueToday = components["schemas"]["DueToday"];
type SessionLoad = components["schemas"]["SessionLoad"];
type WindowTotals = components["schemas"]["WindowTotals"];

/**
 * Build the totals of an empty load window.
 *
 * @param days - Length of the window.
 * @param firstDay - Its first day.
 * @returns The totals.
 */
function emptyWindow(days: number, firstDay: string): WindowTotals {
  return {
    days,
    first_day: firstDay,
    sessions: 0,
    rated_load: 0,
    level_load: 0,
    level_load_highest: 0,
    sessions_without_load: 0,
    sessions_without_sport: 0,
    foot_sessions: 0,
    foot_minutes: 0,
    foot_sessions_without_duration: 0,
    foot_distance_km: 0,
    foot_sessions_without_distance: 0,
    foot_elevation_gain_m: 0,
    foot_elevation_loss_m: 0,
    foot_sessions_without_elevation: 0,
  };
}

/**
 * Build a recorded activity without effort.
 *
 * @param changes - Fields that differ from a 45-minute indoor ride on 26 November 2026.
 * @returns The activity's load.
 */
export function unratedSession(changes: Partial<SessionLoad> = {}): SessionLoad {
  return {
    day: "2026-11-26",
    sport: "indoor_cycling",
    sport_family: "cycling",
    on_foot: false,
    is_run: false,
    origin: "recorded",
    activity_id: "1",
    duration_minutes: 45,
    effort: null,
    effort_source: "unknown",
    lowest_effort: null,
    highest_effort: null,
    systemic_load: null,
    trimp: null,
    heart_rate_outside_profile: false,
    distance_km: null,
    elevation_gain_m: null,
    elevation_loss_m: null,
    ...changes,
  };
}

/**
 * Build what is due on 27 November 2026.
 *
 * @param debrief - The debrief; nothing to ask when left out.
 * @returns What is due.
 */
export function dueToday(debrief: Partial<DueToday["debrief"]> = {}): DueToday {
  return {
    summary: {
      day: "2026-11-27",
      sessions: [],
      short: emptyWindow(7, "2026-11-21"),
      long: emptyWindow(28, "2026-10-31"),
      spikes: [],
      runs_without_reference: [],
      unassigned_reports: [],
      undated_reports: 0,
      heart_rate_profile_known: true,
    },
    debrief: { to_ask: [], cannot_reach: [], ask: null, answer_words: {}, ...debrief },
  };
}
