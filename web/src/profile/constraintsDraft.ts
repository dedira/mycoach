/**
 * The Constraints and availability section as its form holds it: every number as its
 * input holds it, turned into the section the API reads once the athlete saves.
 */
import type { components } from "@/api/schema";
import { UnreadableRecord } from "@/api/errors";
import { formatClock, parseDay } from "@/format";

type AthleteConstraints = components["schemas"]["AthleteConstraints"];
type ConstraintsEdit = components["schemas"]["ConstraintsEdit"];
type CommitmentKind = components["schemas"]["CommitmentKind"];
type Sport = components["schemas"]["Sport"];
type Intensity = components["schemas"]["Intensity"];
type Weekday = components["schemas"]["Weekday"];
type Slot = components["schemas"]["Slot"];
type PoolLength = components["schemas"]["PoolLength"];
type HillAccess = components["schemas"]["HillAccess"];

/** The days of the week, Monday first. */
export const WEEK: readonly Weekday[] = [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday",
  "saturday",
  "sunday",
];

/** The parts of the day, morning first. */
export const SLOTS: readonly Slot[] = ["morning", "midday", "afternoon", "evening"];

/** What every commitment holds, weekly or dated, as typed. */
export interface CommitmentDraft {
  /** Keeps the row of a commitment while others are added or removed. */
  readonly key: number;
  /** The athlete's name for it. */
  readonly name: string;
  /** Practice, match or other. */
  readonly kind: CommitmentKind;
  /** Its sport. */
  readonly sport: Sport;
  /** Start time, `HH:MM`, empty when not given. */
  readonly start: string;
  /** Duration in minutes, empty when not given. */
  readonly durationMinutes: string;
  /** Usual intensity, null when not given. */
  readonly intensity: Intensity | null;
}

/** A commitment fixed every week, as typed. */
export interface WeeklyDraft extends CommitmentDraft {
  /** The days it happens. */
  readonly weekdays: readonly Weekday[];
  /** The dates it does not happen, `YYYY-MM-DD`. */
  readonly skippedDates: readonly string[];
}

/** A commitment fixed on a date, as typed. */
export interface DatedDraft extends CommitmentDraft {
  /** Its date, `YYYY-MM-DD`, empty until typed. */
  readonly date: string;
}

/** The availability of one weekday, as typed. */
export interface DayDraft {
  /** Minutes available, empty when not said. */
  readonly minutes: string;
  /** Parts of the day when training is possible. */
  readonly slots: readonly Slot[];
}

/** The whole section, as typed. */
export interface ConstraintsDraft {
  /** Sessions fixed every week. */
  readonly weekly: readonly WeeklyDraft[];
  /** Sessions fixed on a date. */
  readonly dated: readonly DatedDraft[];
  /** The availability of each weekday. */
  readonly availability: Readonly<Record<Weekday, DayDraft>>;
  /** An indoor bike trainer at hand, null when not said. */
  readonly indoorTrainer: boolean | null;
  /** A treadmill at hand, null when not said. */
  readonly treadmill: boolean | null;
  /** Days the athlete can swim outside commitments. */
  readonly poolWeekdays: readonly Weekday[];
  /** Pool length, null when not said. */
  readonly poolLength: PoolLength | null;
  /** Climbing reachable in one session, empty when not said. */
  readonly climbPerSession: string;
  /** How often hills are reachable, null when not said. */
  readonly hillAccess: HillAccess | null;
  /** Preferred long-run days. */
  readonly longRunWeekdays: readonly Weekday[];
  /** Preferred rest days. */
  readonly restWeekdays: readonly Weekday[];
}

/** Said when a commitment lacks what every commitment needs. */
export const COMMITMENT_INCOMPLETE =
  "Each commitment needs a name and a duration above zero when one is given; a weekly one needs a weekday and a date for each day skipped, a dated one its date.";

/** Said when a number of minutes or metres is not a whole number of zero or more. */
export const NOT_A_COUNT =
  "Available minutes and climb per session are whole numbers of zero or more.";

/** Said when a day's minutes and parts of the day disagree. */
export const TIME_WITHOUT_PARTS =
  "A day with minutes above zero needs a part of the day, and a day with zero minutes none.";

/** Said when a weekly commitment is skipped on a date off its weekdays, or on one twice. */
export const SKIPPED_OFF_ITS_DAYS =
  "Each date a weekly commitment is skipped falls on one of its weekdays, and is listed once.";

/** Said when a day is chosen both for the long run and for rest. */
export const LONG_RUN_AND_REST = "A day cannot be both a long-run day and a rest day.";

/** Days from Monday of a date's weekday as `Date.getDay` counts it, Sunday first. */
const DAYS_FROM_MONDAY = 6;

/** Days in a week. */
const DAYS_IN_WEEK = 7;

/**
 * Write a number the API gives as its input holds it.
 *
 * @param value - The number, or null when not given.
 * @returns The text, empty for none.
 */
function typed(value: number | null): string {
  return value === null ? "" : String(value);
}

/**
 * Read a number typed, empty for none.
 *
 * @param text - What the input holds.
 * @returns The number, or null when empty.
 */
function counted(text: string): number | null {
  return text.trim() === "" ? null : Number(text);
}

/**
 * Tell whether a text is empty or a whole number at least some minimum.
 *
 * @param text - What the input holds.
 * @param minimum - The least number allowed.
 * @returns True when it may be saved.
 */
function isCountOrEmpty(text: string, minimum: number): boolean {
  const value = counted(text);
  return value === null || (Number.isInteger(value) && value >= minimum);
}

/**
 * Start one weekday's availability from the section.
 *
 * @param constraints - The constraints, or null when none are recorded.
 * @param day - The weekday.
 * @returns Its availability as typed, nothing said when none is recorded.
 */
function dayDraft(constraints: AthleteConstraints | null, day: Weekday): DayDraft {
  const available = constraints?.availability[day];
  return { minutes: typed(available?.minutes ?? null), slots: available?.slots ?? [] };
}

/**
 * Start the parts every commitment shares from the section.
 *
 * @param commitment - The commitment as the API gives it.
 * @param key - The key of its row.
 * @returns Those parts as typed.
 */
function commitmentDraft(
  commitment:
    | AthleteConstraints["weekly_commitments"][number]
    | AthleteConstraints["dated_commitments"][number],
  key: number,
): CommitmentDraft {
  return {
    key,
    name: commitment.name,
    kind: commitment.kind,
    sport: commitment.sport,
    start: commitment.start === null ? "" : formatClock(commitment.start),
    durationMinutes: typed(commitment.duration_minutes),
    intensity: commitment.intensity,
  };
}

/**
 * Start the form from the section as the API gives it, or from nothing said.
 *
 * @param constraints - The constraints, or null when none are recorded.
 * @returns The section as typed.
 */
export function draftOf(constraints: AthleteConstraints | null): ConstraintsDraft {
  const weekly = constraints?.weekly_commitments ?? [];
  const dated = constraints?.dated_commitments ?? [];
  return {
    weekly: weekly.map((commitment, index) => ({
      ...commitmentDraft(commitment, index),
      weekdays: commitment.weekdays,
      skippedDates: commitment.skipped_dates,
    })),
    dated: dated.map((commitment, index) => ({
      ...commitmentDraft(commitment, weekly.length + index),
      date: commitment.date,
    })),
    availability: {
      monday: dayDraft(constraints, "monday"),
      tuesday: dayDraft(constraints, "tuesday"),
      wednesday: dayDraft(constraints, "wednesday"),
      thursday: dayDraft(constraints, "thursday"),
      friday: dayDraft(constraints, "friday"),
      saturday: dayDraft(constraints, "saturday"),
      sunday: dayDraft(constraints, "sunday"),
    },
    indoorTrainer: constraints?.facilities.indoor_trainer ?? null,
    treadmill: constraints?.facilities.treadmill ?? null,
    poolWeekdays: constraints?.facilities.pool.weekdays ?? [],
    poolLength: constraints?.facilities.pool.length_m ?? null,
    climbPerSession: typed(constraints?.facilities.hills.climb_m_per_session ?? null),
    hillAccess: constraints?.facilities.hills.access ?? null,
    longRunWeekdays: constraints?.preferences.long_run_weekdays ?? [],
    restWeekdays: constraints?.preferences.rest_weekdays ?? [],
  };
}

/**
 * Tell whether a commitment may be saved as typed.
 *
 * @param commitment - The commitment as typed.
 * @returns True when it has a name and its duration, if given, is above zero.
 */
function isCommitmentComplete(commitment: CommitmentDraft): boolean {
  return commitment.name.trim() !== "" && isCountOrEmpty(commitment.durationMinutes, 1);
}

/**
 * Tell whether every commitment may be saved as typed.
 *
 * @param draft - The section as typed.
 * @returns True when each has what it needs.
 */
export function areCommitmentsComplete(draft: ConstraintsDraft): boolean {
  return (
    draft.weekly.every(
      (c) =>
        isCommitmentComplete(c) &&
        c.weekdays.length > 0 &&
        c.skippedDates.every((day) => day !== ""),
    ) && draft.dated.every((c) => isCommitmentComplete(c) && c.date !== "")
  );
}

/**
 * Tell whether every count typed is a whole number of zero or more.
 *
 * @param draft - The section as typed.
 * @returns True when the minutes and the climb may be saved.
 */
export function areCountsValid(draft: ConstraintsDraft): boolean {
  return (
    WEEK.every((day) => isCountOrEmpty(draft.availability[day].minutes, 0)) &&
    isCountOrEmpty(draft.climbPerSession, 0)
  );
}

/**
 * Tell whether a day's minutes and parts of the day agree, as the API requires: parts of
 * the day exactly when minutes above zero are given; minutes left unsaid take any.
 *
 * @param day - The day as typed.
 * @returns True when they agree.
 */
function isDayConsistent(day: DayDraft): boolean {
  const minutes = counted(day.minutes);
  const hasParts = day.slots.length > 0;
  const isNoTimeWithParts = minutes === 0 && hasParts;
  const isTimeWithoutParts = minutes !== null && minutes > 0 && !hasParts;
  return !isNoTimeWithParts && !isTimeWithoutParts;
}

/**
 * Give the weekday of a date typed, or null when it is not a day the app can read, such
 * as one whose year has five digits, which the API then judges.
 *
 * @param day - The date, `YYYY-MM-DD`.
 * @returns The weekday, or null.
 */
function weekdayOf(day: string): Weekday | null {
  try {
    return WEEK[(parseDay(day).getDay() + DAYS_FROM_MONDAY) % DAYS_IN_WEEK] ?? null;
  } catch (error) {
    if (error instanceof UnreadableRecord) {
      return null;
    }
    throw error;
  }
}

/**
 * Tell whether every date a weekly commitment is skipped falls on one of its weekdays,
 * and is listed once.
 *
 * @param commitment - The commitment as typed.
 * @returns True when they do; a date not typed yet, or one the app cannot read, is left
 *   to the completeness check and to the API.
 */
function isSkippedOnItsDays(commitment: WeeklyDraft): boolean {
  const typedDays = commitment.skippedDates.filter((day) => day !== "");
  const isListedOnce = new Set(typedDays).size === typedDays.length;
  return (
    isListedOnce &&
    typedDays.every((day) => {
      const weekday = weekdayOf(day);
      return weekday === null || commitment.weekdays.includes(weekday);
    })
  );
}

/** One kind of disagreement the form says before saving. */
interface Disagreement {
  /** True when the section is free of it. */
  readonly isFine: boolean;
  /** What the form says when it is not. */
  readonly sentence: string;
}

/**
 * Say what in the section disagrees with itself, before the API would refuse it.
 *
 * @param draft - The section as typed.
 * @returns A sentence for each kind of disagreement found, none when it may be saved.
 */
export function disagreementsOf(draft: ConstraintsDraft): readonly string[] {
  const kinds: readonly Disagreement[] = [
    {
      isFine: WEEK.every((day) => isDayConsistent(draft.availability[day])),
      sentence: TIME_WITHOUT_PARTS,
    },
    { isFine: draft.weekly.every(isSkippedOnItsDays), sentence: SKIPPED_OFF_ITS_DAYS },
    {
      isFine: !draft.longRunWeekdays.some((day) => draft.restWeekdays.includes(day)),
      sentence: LONG_RUN_AND_REST,
    },
  ];
  return kinds.filter((kind) => !kind.isFine).map((kind) => kind.sentence);
}

/**
 * Write the parts every commitment shares as the API reads them.
 *
 * @param commitment - The commitment as typed.
 * @returns Those parts.
 */
function commitmentOf(commitment: CommitmentDraft) {
  return {
    name: commitment.name.trim(),
    kind: commitment.kind,
    sport: commitment.sport,
    start: commitment.start === "" ? null : commitment.start,
    duration_minutes: counted(commitment.durationMinutes),
    intensity: commitment.intensity,
  };
}

/**
 * Write the section as the API reads it.
 *
 * @param draft - The section as typed.
 * @returns The section to save.
 */
export function editOf(draft: ConstraintsDraft): ConstraintsEdit {
  return {
    weekly_commitments: draft.weekly.map((commitment) => ({
      ...commitmentOf(commitment),
      weekdays: [...commitment.weekdays],
      skipped_dates: [...commitment.skippedDates],
    })),
    dated_commitments: draft.dated.map((commitment) => ({
      ...commitmentOf(commitment),
      date: commitment.date,
    })),
    availability: {
      monday: dayOf(draft.availability.monday),
      tuesday: dayOf(draft.availability.tuesday),
      wednesday: dayOf(draft.availability.wednesday),
      thursday: dayOf(draft.availability.thursday),
      friday: dayOf(draft.availability.friday),
      saturday: dayOf(draft.availability.saturday),
      sunday: dayOf(draft.availability.sunday),
    },
    facilities: {
      indoor_trainer: draft.indoorTrainer,
      treadmill: draft.treadmill,
      pool: { weekdays: [...draft.poolWeekdays], length_m: draft.poolLength },
      hills: { climb_m_per_session: counted(draft.climbPerSession), access: draft.hillAccess },
    },
    preferences: {
      long_run_weekdays: [...draft.longRunWeekdays],
      rest_weekdays: [...draft.restWeekdays],
    },
  };
}

/**
 * Write one weekday's availability as the API reads it.
 *
 * @param day - The day as typed.
 * @returns The availability.
 */
function dayOf(day: DayDraft) {
  return { minutes: counted(day.minutes), slots: [...day.slots] };
}
