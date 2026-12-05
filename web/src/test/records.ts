/**
 * Records of the API contract for the tests, typed by the generated schema so a change
 * of the contract breaks the tests that use them.
 */
import type { components } from "../api/schema";

type DueToday = components["schemas"]["DueToday"];
type PlannedWeek = components["schemas"]["PlannedWeek"];
type PlannedSession = components["schemas"]["PlannedSession"];
type WeekGoal = components["schemas"]["WeekGoal"];
type MemoryView = components["schemas"]["MemoryView"];
type RecordedFacts = components["schemas"]["RecordedFacts"];
type MessageJob = components["schemas"]["MessageJobAnswer"];
type MessageReply = components["schemas"]["MessageReply"];
type SessionLoad = components["schemas"]["SessionLoad"];
type WindowTotals = components["schemas"]["WindowTotals"];
type FetchJob = components["schemas"]["FetchJobAnswer"];
type WeekProposalJob = components["schemas"]["WeekProposalJobAnswer"];
type WeekReplanJob = components["schemas"]["WeekReplanJobAnswer"];
type RatedEffort = components["schemas"]["RatedEffort"];
type Activity = components["schemas"]["Activity"];
type ListedActivity = components["schemas"]["ListedActivity"];
type ActivityPage = components["schemas"]["ActivityPage"];
type ListedWaterPolo = components["schemas"]["ListedWaterPolo"];
type SessionFact = components["schemas"]["SessionFact"];
type RestoredWeek = components["schemas"]["RestoredWeek"];
type TodayBrief = components["schemas"]["TodayBrief"];
type BriefSession = components["schemas"]["BriefSession"];
type SeasonOutline = components["schemas"]["SeasonOutline"];
type AthleteProfile = components["schemas"]["AthleteProfile"];
type AthleteConstraints = components["schemas"]["AthleteConstraints"];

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
    estimated_load: 0,
    estimated_load_highest: 0,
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
    session_id: null,
    water_polo_kind: null,
    duration_minutes: 45,
    effort: null,
    effort_source: "unknown",
    lowest_effort: null,
    highest_effort: null,
    systemic_load: null,
    trimp: null,
    heart_rate_outside_profile: false,
    heart_rate_effort: null,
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
 * @param brief - The brief of the day; none, as for a week without plan, when left out.
 * @param painCheckIns - The painful body areas asked about today; none when left out.
 * @returns What is due.
 */
export function dueToday(
  debrief: Partial<DueToday["debrief"]> = {},
  brief: DueToday["brief"] = null,
  painCheckIns: DueToday["pain_check_ins"] = [],
): DueToday {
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
    debrief: {
      to_ask: [],
      estimated: [],
      cannot_reach: [],
      ask: null,
      answer_words: {},
      ...debrief,
    },
    brief,
    effort_bands: [
      { band: "easy", lowest: 1, highest: 3 },
      { band: "moderate", lowest: 4, highest: 6 },
      { band: "high", lowest: 7, highest: 8 },
      { band: "maximal", lowest: 9, highest: 10 },
    ],
    pain_check_ins: painCheckIns,
  };
}

/**
 * Build a job processing a message.
 *
 * @param changes - Fields that differ from a job still queued.
 * @returns The job.
 */
export function messageJob(changes: Partial<MessageJob> = {}): MessageJob {
  return {
    job_id: "job-1",
    status: "queued",
    asked_at: "2026-11-27T08:00:00+01:00",
    finished_at: null,
    failure: null,
    result: null,
    ...changes,
  };
}

/**
 * Build what came of a message the coach understood.
 *
 * @param text - The athlete's words.
 * @param changes - Fields that differ from a message stating nothing.
 * @returns The reply.
 */
export function messageReply(text: string, changes: Partial<MessageReply> = {}): MessageReply {
  return {
    message: {
      message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      received_at: "2026-11-27T08:00:00+01:00",
      text,
    },
    outcome: "understood",
    facts: [],
    memory_updates: [],
    proposals: [],
    proposals_failed: false,
    ...changes,
  };
}

/** The level of each zone, as the rules give them. */
const ZONE_BANDS: PlannedWeek["zone_bands"] = [
  { zone: 1, band: "easy" },
  { zone: 2, band: "easy" },
  { zone: 3, band: "moderate" },
  { zone: 4, band: "high" },
  { zone: 5, band: "high" },
  { zone: 6, band: "maximal" },
  { zone: 7, band: "maximal" },
];

/**
 * Build a planned session.
 *
 * @param changes - Fields that differ from an easy 50-minute run on 26 November 2026.
 * @returns The session.
 */
export function plannedSession(changes: Partial<PlannedSession> = {}): PlannedSession {
  return {
    day: "2026-11-26",
    slot: "morning",
    sport: "running",
    title: "Easy run",
    purpose: "Recovery",
    zone: 2,
    duration_minutes: 50,
    distance_km: null,
    is_key: false,
    description: "Flat route, conversation pace.",
    ...changes,
  };
}

/** The goal of a general aerobic week. */
export const AEROBIC_GOAL: WeekGoal = {
  energy_system: "aerobic",
  sport: null,
  summary: "Consolidate the aerobic base before the build weeks.",
};

/**
 * Build the week of 23 November 2026.
 *
 * @param sessions - Its planned sessions; no plan at all when left out.
 * @param goal - The plan's goal; a general aerobic week when left out, `null` for a plan
 * stored before plans had one.
 * @returns The week.
 */
export function plannedWeek(
  sessions?: PlannedSession[],
  goal: WeekGoal | null = AEROBIC_GOAL,
): PlannedWeek {
  const hasPlan = sessions !== undefined;
  return {
    week_start: "2026-11-23",
    zone_bands: ZONE_BANDS,
    checked: hasPlan
      ? {
          stored: {
            version: 1,
            created_at: "2026-11-22T18:00:00+01:00",
            author: "coach",
            plan: {
              week_start: "2026-11-23",
              commitments: [],
              sessions,
              rationale: "Build week.",
              goal,
            },
          },
          report: { violations: [], notices: [] },
        }
      : null,
  };
}

/**
 * Build the memory.
 *
 * @param changes - Fields that differ from a memory with nothing remembered or waiting.
 * @returns The memory.
 */
export function memoryView(changes: Partial<MemoryView> = {}): MemoryView {
  const day = { minutes: null, slots: [] };
  return {
    constraints: {
      schema_version: 1,
      weekly_commitments: [],
      dated_commitments: [],
      availability: {
        monday: day,
        tuesday: day,
        wednesday: day,
        thursday: day,
        friday: day,
        saturday: day,
        sunday: day,
      },
      facilities: {
        indoor_trainer: null,
        treadmill: null,
        pool: { weekdays: [], length_m: null },
        hills: { climb_m_per_session: null, access: null },
      },
      preferences: { long_run_weekdays: [], rest_weekdays: [] },
    },
    upcoming_dated_commitments: [],
    pending: [],
    next_week_start: "2026-11-30",
    next_week_commitments: [],
    ...changes,
  };
}

/**
 * Build the recorded facts.
 *
 * @param facts - The facts, as listed.
 * @returns The facts.
 */
export function recordedFacts(facts: RecordedFacts["facts"] = []): RecordedFacts {
  return { facts, messages: {} };
}

/**
 * Build an activity fetched from the activity platform.
 *
 * @param changes - Fields that differ from a 45-minute indoor ride on 26 November 2026.
 * @returns The activity.
 */
export function fetchedActivity(changes: Partial<Activity> = {}): Activity {
  return {
    source: "garmin",
    source_id: "1",
    name: null,
    sport: "indoor_cycling",
    sport_family: "cycling",
    start_local: "2026-11-26T18:00:00",
    duration_s: 2_700,
    moving_duration_s: null,
    distance_m: null,
    elevation_gain_m: null,
    elevation_loss_m: null,
    min_elevation_m: null,
    max_elevation_m: null,
    average_hr_bpm: null,
    max_hr_bpm: null,
    normalized_power_w: null,
    ...changes,
  };
}

/**
 * Build a job fetching the activities of the last 28 days.
 *
 * @param changes - Fields that differ from a job still queued.
 * @returns The job.
 */
export function fetchJob(changes: Partial<FetchJob> = {}): FetchJob {
  return {
    job_id: "f-1",
    status: "queued",
    asked_at: "2026-11-27T08:00:00+01:00",
    finished_at: null,
    failure: null,
    result: null,
    ...changes,
  };
}

/**
 * Build a job proposing next week.
 *
 * @param changes - Fields that differ from a job still queued.
 * @returns The job.
 */
export function weekProposalJob(changes: Partial<WeekProposalJob> = {}): WeekProposalJob {
  return {
    job_id: "w-1",
    status: "queued",
    asked_at: "2026-11-27T08:00:00+01:00",
    finished_at: null,
    failure: null,
    result: null,
    ...changes,
  };
}

/**
 * Build a job that proposed next week and stored it.
 *
 * @returns The job, succeeded.
 */
export function storedWeekProposalJob(): WeekProposalJob {
  const { checked } = plannedWeek([plannedSession({ day: "2026-12-01" })]);
  return weekProposalJob({
    status: "succeeded",
    finished_at: "2026-11-27T08:01:00+01:00",
    result: {
      proposal: {
        plan: checked?.stored.plan ?? null,
        report: { violations: [], notices: [] },
        attempts: [],
        usages: [],
      },
      checked,
      changed_inputs: [],
      refused: null,
    },
  });
}

/**
 * Build a job planning the rest of the week of 23 November again.
 *
 * @param changes - Fields that differ from a job still queued.
 * @returns The job.
 */
export function weekReplanJob(changes: Partial<WeekReplanJob> = {}): WeekReplanJob {
  return {
    job_id: "r-1",
    status: "queued",
    asked_at: "2026-11-25T08:00:00+01:00",
    finished_at: null,
    failure: null,
    result: null,
    ...changes,
  };
}

/**
 * Build a job that replanned the week of 23 November from Wednesday, changing Thursday.
 *
 * @param rationale - The coach's reason.
 * @returns The job, succeeded, its new version stored.
 */
export function storedWeekReplanJob(rationale: string): WeekReplanJob {
  const week = plannedWeek([plannedSession({ sport: "indoor_cycling", title: "Indoor ride" })]);
  const checked =
    week.checked === null
      ? null
      : {
          ...week.checked,
          stored: {
            ...week.checked.stored,
            version: 2,
            plan: { ...week.checked.stored.plan, rationale },
          },
        };
  return weekReplanJob({
    status: "succeeded",
    finished_at: "2026-11-25T08:01:00+01:00",
    result: {
      plans_from: "2026-11-25",
      proposal: {
        plan: checked?.stored.plan ?? null,
        report: { violations: [], notices: [] },
        attempts: [],
        usages: [],
      },
      checked,
      changed_days: ["2026-11-26"],
      changed_inputs: [],
      refused: null,
    },
  });
}

/**
 * Build a week of 23 November at a later version, made by the coach or the athlete.
 *
 * @param version - Its version.
 * @param author - Who made it.
 * @returns The week, with one easy run.
 */
export function weekAtVersion(version: number, author: "coach" | "athlete"): PlannedWeek {
  const week = plannedWeek([plannedSession()]);
  return week.checked === null
    ? week
    : {
        ...week,
        checked: { ...week.checked, stored: { ...week.checked.stored, version, author } },
      };
}

/**
 * Build the answer to restoring the previous version of the week of 23 November.
 *
 * @param refusedSubjects - The sessions the previous version breaks a rule for now; restored
 * when left out.
 * @returns The answer: version 1 restored as version 3, or refused.
 */
export function restoredWeek(refusedSubjects?: string[]): RestoredWeek {
  const restored = weekAtVersion(3, "athlete").checked;
  if (refusedSubjects !== undefined) {
    return {
      restored_version: 1,
      checked: null,
      changed_days: [],
      refused: {
        violations: refusedSubjects.map((subject) => ({
          check: "constraints/availability",
          day: "2026-11-26",
          reason: "90 min planned for 60 min available",
          subject,
        })),
        notices: [],
      },
    };
  }
  return { restored_version: 1, checked: restored, changed_days: ["2026-11-26"], refused: null };
}

/**
 * Build the answer to an effort tapped on the indoor ride of 26 November.
 *
 * @param effort - The effort tapped.
 * @returns The reported session recorded for it.
 */
export function ratedEffort(effort: number): RatedEffort {
  return {
    fact: {
      kind: "session",
      message_id: "0b4c3c2e-1d6f-4f7a-9c3e-2a5b8d9e1f00",
      status: "reported",
      day: "2026-11-26",
      sport: "indoor_cycling",
      label: null,
      duration_minutes: null,
      intensity: null,
      effort,
      in_group: null,
    },
    recorded: true,
  };
}

/**
 * Build a recorded activity as the activities list gives it.
 *
 * @param changes - Fields that differ from a 45-minute indoor ride on 26 November 2026,
 * its effort unknown and a rating able to reach it.
 * @returns The activity.
 */
export function listedActivity(changes: Partial<ListedActivity> = {}): ListedActivity {
  return {
    activity_id: "1",
    start_local: "2026-11-26T18:00:00",
    name: "Indoor ride",
    sport: "indoor_cycling",
    sport_family: "cycling",
    duration_minutes: 45,
    distance_km: null,
    effort: null,
    effort_source: "unknown",
    lowest_effort: null,
    highest_effort: null,
    heart_rate_effort: null,
    rateable: true,
    ...changes,
  };
}

/**
 * Build a reported water-polo session as the activities page lists it.
 *
 * @param changes - Fields that differ from a 90-minute practice added on 24 November
 * 2026, rated 6.
 * @returns The session.
 */
export function listedWaterPolo(changes: Partial<ListedWaterPolo> = {}): ListedWaterPolo {
  return {
    session_id: "5f0c3a52-7b1e-4c9a-8d2f-6e4b3a1c9d07",
    day: "2026-11-24",
    water_polo_kind: "practice",
    duration_minutes: 90,
    effort: 6,
    effort_source: "rated",
    lowest_effort: null,
    highest_effort: null,
    systemic_load: 540,
    ...changes,
  };
}

/**
 * Build the report of a water-polo session added from the table, as the API records it.
 *
 * @param changes - Fields that differ from the report of `listedWaterPolo()`.
 * @returns The report.
 */
export function waterPoloReport(changes: Partial<SessionFact> = {}): SessionFact {
  return {
    kind: "session",
    message_id: "5f0c3a52-7b1e-4c9a-8d2f-6e4b3a1c9d07",
    status: "reported",
    day: "2026-11-24",
    sport: "water_polo",
    label: null,
    duration_minutes: 90,
    intensity: null,
    effort: 6,
    in_group: null,
    water_polo_kind: "practice",
    session_id: "5f0c3a52-7b1e-4c9a-8d2f-6e4b3a1c9d07",
    ...changes,
  };
}

/**
 * Build one page of the recorded activities.
 *
 * @param activities - The activities of the page; none when left out.
 * @param changes - Fields that differ from a single page.
 * @returns The page.
 */
export function activityPage(
  activities: ListedActivity[] = [],
  changes: Partial<ActivityPage> = {},
): ActivityPage {
  return {
    activities,
    page: 1,
    page_count: 1,
    total: activities.length,
    first_day: activities.length === 0 ? null : "2026-11-26",
    effort_bands: dueToday().effort_bands,
    water_polo: [],
    water_polo_minutes: null,
    ...changes,
  };
}

/**
 * Build a session of today as the brief gives it.
 *
 * @param changes - Fields that differ from an easy run still planned.
 * @returns The session.
 */
export function briefSession(changes: Partial<BriefSession> = {}): BriefSession {
  return {
    index: 0,
    title: "Easy run",
    sport: "running",
    slot: "morning",
    zone: 2,
    band: "easy",
    duration_minutes: 50,
    distance_km: 8,
    is_key: false,
    purpose: "Keep the legs moving after yesterday's match",
    description: "Flat route, conversation pace.",
    state: "planned",
    ...changes,
  };
}

/**
 * Build the brief of Friday 27 November, from version 2 of the week.
 *
 * @param sessions - Today's sessions; one easy run still planned when left out.
 * @param changes - Fields that differ.
 * @returns The brief.
 */
export function todayBrief(
  sessions: BriefSession[] = [briefSession()],
  changes: Partial<TodayBrief> = {},
): TodayBrief {
  return {
    day: "2026-11-27",
    plan_version: 2,
    plan_author: "coach",
    sessions,
    commitments: [],
    rationale: "Build week, aerobic.",
    goal: null,
    done: [],
    announced: [],
    ...changes,
  };
}

/**
 * Build the season outline of 26 November 2026, in the base before a race in April.
 *
 * @param changes - Fields that differ from that outline.
 * @returns The outline.
 */
export function seasonOutline(changes: Partial<SeasonOutline> = {}): SeasonOutline {
  const base = {
    kind: "base" as const,
    start: "2026-11-26",
    end: "2027-01-24",
    race: "Spring trail",
  };
  return {
    today: "2026-11-26",
    next_race: { name: "Spring trail", date: "2027-04-04", weeks_until: 18, days_until: 129 },
    current: base,
    phases: [base],
    ...changes,
  };
}

/** A day of availability: an hour in the evening. */
const EVENING_HOUR = { minutes: 60, slots: ["evening" as const] };

/**
 * Build the constraints of an invented athlete: a weekly water-polo practice, an hour
 * each evening, no facility said.
 *
 * @returns The constraints.
 */
export function athleteConstraints(): AthleteConstraints {
  return {
    schema_version: 1,
    weekly_commitments: [
      {
        name: "Club practice",
        kind: "practice",
        sport: "water_polo",
        weekdays: ["tuesday", "thursday"],
        start: "20:00",
        duration_minutes: 90,
        intensity: null,
        skipped_dates: [],
      },
    ],
    dated_commitments: [],
    availability: {
      monday: EVENING_HOUR,
      tuesday: EVENING_HOUR,
      wednesday: EVENING_HOUR,
      thursday: EVENING_HOUR,
      friday: EVENING_HOUR,
      saturday: { minutes: null, slots: [] },
      sunday: { minutes: 180, slots: ["morning"] },
    },
    facilities: {
      indoor_trainer: true,
      treadmill: null,
      pool: { weekdays: [], length_m: null },
      hills: { climb_m_per_session: null, access: null },
    },
    preferences: { long_run_weekdays: ["sunday"], rest_weekdays: [] },
  };
}

/**
 * Build the training zones of the invented athlete: resting 50 bpm, maximum 190 bpm,
 * VMA 16 km/h and FTP 230 W, as the API computes them.
 *
 * @returns The section, every system computed.
 */
export function trainingZones(): AthleteProfile["training_zones"] {
  return {
    zones: [
      {
        zone: 1,
        name: "recovery",
        running_heart_rate_bpm: { low: 50.0, high: 140.0 },
        cycling_heart_rate_bpm: { low: 50.0, high: 137.0 },
        speed_kmh: { low: 0.0, high: 9.0 },
        pace: { fastest_s_per_km: 402.0, slowest_s_per_km: null },
        power_w: { low: 0.0, high: 127.0 },
      },
      {
        zone: 2,
        name: "endurance",
        running_heart_rate_bpm: { low: 140.0, high: 158.0 },
        cycling_heart_rate_bpm: { low: 137.0, high: 149.0 },
        speed_kmh: { low: 9.0, high: 10.9 },
        pace: { fastest_s_per_km: 331.0, slowest_s_per_km: 402.0 },
        power_w: { low: 127.0, high: 173.0 },
      },
      {
        zone: 3,
        name: "tempo",
        running_heart_rate_bpm: { low: 158.0, high: 168.0 },
        cycling_heart_rate_bpm: { low: 149.0, high: 169.0 },
        speed_kmh: { low: 10.9, high: 12.6 },
        pace: { fastest_s_per_km: 285.0, slowest_s_per_km: 331.0 },
        power_w: { low: 173.0, high: 207.0 },
      },
      {
        zone: 4,
        name: "threshold",
        running_heart_rate_bpm: { low: 168.0, high: 180.0 },
        cycling_heart_rate_bpm: { low: 169.0, high: 182.0 },
        speed_kmh: { low: 12.6, high: 14.9 },
        pace: { fastest_s_per_km: 242.0, slowest_s_per_km: 285.0 },
        power_w: { low: 207.0, high: 242.0 },
      },
      {
        zone: 5,
        name: "vo2max",
        running_heart_rate_bpm: { low: 180.0, high: 190.0 },
        cycling_heart_rate_bpm: { low: 182.0, high: 190.0 },
        speed_kmh: { low: 14.9, high: 16.8 },
        pace: { fastest_s_per_km: 214.0, slowest_s_per_km: 242.0 },
        power_w: { low: 242.0, high: 276.0 },
      },
      {
        zone: 6,
        name: "anaerobic",
        running_heart_rate_bpm: null,
        cycling_heart_rate_bpm: null,
        speed_kmh: { low: 16.8, high: null },
        pace: { fastest_s_per_km: null, slowest_s_per_km: 214.0 },
        power_w: { low: 276.0, high: null },
      },
      {
        zone: 7,
        name: "sprint",
        running_heart_rate_bpm: null,
        cycling_heart_rate_bpm: null,
        speed_kmh: null,
        pace: null,
        power_w: null,
      },
    ],
    missing: [],
  };
}

/**
 * Build the profile of an invented athlete, every value written.
 *
 * @param changes - Sections that differ.
 * @returns The profile.
 */
export function athleteProfile(changes: Partial<AthleteProfile> = {}): AthleteProfile {
  return {
    profile: {
      sports: [
        { sport: "trail_running", role: "goal", level: "intermediate" },
        { sport: "road_cycling", role: "cross_training", level: null },
        { sport: "water_polo", role: "fixed_commitment", level: null },
      ],
      running_volume_km: 24.5,
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    morphology: {
      weight_kg: 70,
      weight_set_on: "2026-11-02",
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    performance: {
      max_heart_rate_bpm: 190,
      max_heart_rate_tested_on: "2026-10-12",
      resting_heart_rate_bpm: 50,
      resting_heart_rate_tested_on: "2026-11-01",
      lactate_threshold_bpm: 170,
      lactate_threshold_tested_on: "2026-10-12",
      coefficient_set: "male",
      threshold_power_w: 230,
      threshold_power_tested_on: "2026-11-02",
      maximal_aerobic_speed_kmh: 16,
      maximal_aerobic_speed_tested_on: "2026-09-20",
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    training_zones: trainingZones(),
    goals: {
      races: [
        {
          name: "Invented spring trail",
          sport: "trail_running",
          date: "2027-04-11",
          start: "08:00",
          distance_km: 43,
          climb_m: 1500,
          priority: "A",
        },
      ],
      has_a_race: true,
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    constraints: {
      constraints: athleteConstraints(),
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    health: {
      areas: [
        {
          area: "ankle",
          history: "recurrent sprains",
          status: "fine",
          last_episode: "2026-09-14",
        },
      ],
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    interaction: {
      preferences: { answer_length: "short", rationale: "always" },
      missing: [],
      unreadable_values: [],
      unreadable_files: [],
    },
    ...changes,
  };
}
