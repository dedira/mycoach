/**
 * The athlete's words for the values of the profile the API names by key.
 */
import type { components } from "@/api/schema";

type ProfileValue = components["schemas"]["ProfileValue"];
type CommitmentKind = components["schemas"]["CommitmentKind"];
type Intensity = components["schemas"]["Intensity"];
type Slot = components["schemas"]["Slot"];
type HillAccess = components["schemas"]["HillAccess"];
type PoolLength = components["schemas"]["PoolLength"];
type CoefficientSet = components["schemas"]["CoefficientSet"];
type RacePriority = components["schemas"]["RacePriority"];
type SportRole = components["schemas"]["SportRole"];
type SportLevel = components["schemas"]["SportLevel"];
type BodyArea = components["schemas"]["BodyArea"];
type HealthStatus = components["schemas"]["HealthStatus"];
type AnswerLength = components["schemas"]["AnswerLength"];
type RationaleMode = components["schemas"]["RationaleMode"];

/** The name of each value of the profile, said when it is missing. */
export const VALUE_NAMES: Readonly<Record<ProfileValue, string>> = {
  weight: "Weight",
  weight_set_on: "Date of the weight",
  tested_on: "Date of the tests",
  max_heart_rate: "Maximal heart rate",
  resting_heart_rate: "Resting heart rate",
  lactate_threshold_heart_rate: "Lactate threshold heart rate",
  threshold_power: "Threshold power (FTP)",
  maximal_aerobic_speed: "Maximal aerobic speed (VMA)",
  threshold_power_tested_on: "Date of the threshold power test",
  maximal_aerobic_speed_tested_on: "Date of the maximal aerobic speed test",
  sports: "Sports and their roles",
  running_volume: "Usual running volume",
  races: "Target races",
  constraints: "Constraints and availability",
  health: "Body areas at risk",
  interaction: "Answer length and reasons",
};

/** The name of each kind of commitment. */
export const COMMITMENT_KIND_NAMES: Readonly<Record<CommitmentKind, string>> = {
  practice: "practice",
  match: "match",
  other: "commitment",
};

/** The name of each intensity a commitment may have. */
export const INTENSITY_NAMES: Readonly<Record<Intensity, string>> = {
  easy: "easy",
  moderate: "moderate",
  high: "high",
  maximal: "maximal",
};

/** The name of each part of the day the athlete is available in. */
export const SLOT_NAMES: Readonly<Record<Slot, string>> = {
  morning: "morning",
  midday: "midday",
  afternoon: "afternoon",
  evening: "evening",
};

/** How often each kind of hill access lets the athlete climb. */
export const HILL_ACCESS_NAMES: Readonly<Record<HillAccess, string>> = {
  daily: "any day",
  weekend: "at the weekend",
  none: "none",
};

/** How each pool length is written, in the order offered. */
export const POOL_LENGTH_NAMES: Readonly<Record<PoolLength, string>> = {
  "25": "25 m",
  "50": "50 m",
};

/** The name of each coefficient set of the heart rate impulse. */
export const COEFFICIENT_SET_NAMES: Readonly<Record<CoefficientSet, string>> = {
  male: "male",
  female: "female",
};

/** The priorities a race may have, the season's peaks first. */
export const RACE_PRIORITIES: readonly RacePriority[] = ["A", "B", "C"];

/** The athlete's words for each role a sport may have in the season. */
export const SPORT_ROLE_NAMES: Readonly<Record<SportRole, string>> = {
  goal: "goal sport",
  cross_training: "cross-training",
  fixed_commitment: "fixed commitment",
  social: "social",
  not_practised: "not practised",
};

/** The athlete's words for each level in a goal sport. */
export const SPORT_LEVEL_NAMES: Readonly<Record<SportLevel, string>> = {
  beginner: "beginner",
  intermediate: "intermediate",
  advanced: "advanced",
};

/** The role whose sport is given a level: what the season aims at. */
export const GOAL_ROLE: SportRole = "goal";

/** The name of each body area the athlete may record as at risk, in the order offered. */
export const BODY_AREA_NAMES: Readonly<Record<BodyArea, string>> = {
  foot: "Foot",
  ankle: "Ankle",
  achilles_tendon: "Achilles tendon",
  calf: "Calf",
  shin: "Shin",
  knee: "Knee",
  hamstring: "Hamstring",
  quadriceps: "Quadriceps",
  hip: "Hip",
  lower_back: "Lower back",
  shoulder: "Shoulder",
  elbow: "Elbow",
  wrist: "Wrist",
  neck: "Neck",
};

/** The athlete's words for how a body area at risk is now. */
export const HEALTH_STATUS_NAMES: Readonly<Record<HealthStatus, string>> = {
  fine: "fine",
  to_watch: "to watch",
  painful: "painful",
};

/** The athlete's words for each length of the coach's text. */
export const ANSWER_LENGTH_NAMES: Readonly<Record<AnswerLength, string>> = {
  short: "short",
  detailed: "detailed",
};

/** The athlete's words for when the coach gives its reasons at length. */
export const RATIONALE_NAMES: Readonly<Record<RationaleMode, string>> = {
  always: "always given",
  on_demand: "on demand",
};
