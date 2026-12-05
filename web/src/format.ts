/**
 * How the app reads the days the API gives and writes the values it returns: days,
 * weekdays, durations and distances. It only reads and formats, it never computes.
 */
import { UnreadableRecord } from "./api/errors";
import type { components } from "./api/schema";

/** Language of the app's own words and dates. */
export const DISPLAY_LOCALE = "en-GB";

/** Shape of a day as the API gives it. */
const ISO_DAY = /^(?<year>\d{4})-(?<month>\d{2})-(?<day>\d{2})$/;

/** How a day is written, such as "Thursday 26 November". */
const DAY_FORMAT = new Intl.DateTimeFormat(DISPLAY_LOCALE, {
  weekday: "long",
  day: "numeric",
  month: "long",
});

/** How a day of another year is written, such as "Wednesday, 26 November 2025". */
const DAY_WITH_YEAR_FORMAT = new Intl.DateTimeFormat(DISPLAY_LOCALE, {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});

/** How a day is written in a list, such as "Thu 26 Nov". */
const SHORT_DAY_FORMAT = new Intl.DateTimeFormat(DISPLAY_LOCALE, {
  weekday: "short",
  day: "numeric",
  month: "short",
});

/**
 * Read a day the API gives as `YYYY-MM-DD`, at midnight in the athlete's calendar.
 *
 * @param isoDay - The day.
 * @returns The day.
 * @throws {UnreadableRecord} When it is not a day of the calendar, such as 30 February.
 */
export function parseDay(isoDay: string): Date {
  const groups = ISO_DAY.exec(isoDay)?.groups;
  const year = Number(groups?.year);
  const month = Number(groups?.month);
  const day = Number(groups?.day);
  const date = new Date(0);
  date.setFullYear(year, month - 1, day);
  date.setHours(0, 0, 0, 0);
  const isCalendarDay =
    date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day;
  if (!isCalendarDay) {
    throw new UnreadableRecord(`The coach sent a day the app cannot read: ${isoDay}`);
  }
  return date;
}

/**
 * Write a day the API gives as `YYYY-MM-DD`, in the athlete's calendar, with its year
 * when it is not the current one, so a day of last year never reads as one of this year.
 *
 * @param isoDay - The day.
 * @param today - The athlete's today, now by default.
 * @returns The day in words.
 * @throws {UnreadableRecord} When it is not a day of the calendar.
 */
export function formatDay(isoDay: string, today: Date = new Date()): string {
  const day = parseDay(isoDay);
  const isThisYear = day.getFullYear() === today.getFullYear();
  return (isThisYear ? DAY_FORMAT : DAY_WITH_YEAR_FORMAT).format(day);
}

/**
 * Write a day the API gives as `YYYY-MM-DD` in short, for a list.
 *
 * @param isoDay - The day.
 * @returns The day in short, such as "Thu 26 Nov".
 * @throws {UnreadableRecord} When it is not a day of the calendar.
 */
export function formatShortDay(isoDay: string): string {
  return SHORT_DAY_FORMAT.format(parseDay(isoDay));
}

/** Characters of a time of day the athlete reads: hours and minutes, such as "19:00". */
const CLOCK_LENGTH = 5;

/**
 * Write a time of day in hours and minutes, without its seconds.
 *
 * @param time - The time, as the API gives it, such as "19:00:00".
 * @returns The time, such as "19:00".
 */
export function formatClock(time: string): string {
  return time.slice(0, CLOCK_LENGTH);
}

/**
 * Write a duration in whole minutes.
 *
 * @param minutes - The duration.
 * @returns The duration, such as "45 min".
 */
export function formatMinutes(minutes: number): string {
  return `${String(Math.round(minutes))} min`;
}

/**
 * Write a distance to the tenth of a kilometre.
 *
 * @param kilometres - The distance.
 * @returns The distance, such as "10.2 km".
 */
export function formatKilometres(kilometres: number): string {
  return `${kilometres.toFixed(1)} km`;
}

type Weekday = components["schemas"]["Weekday"];

/** The athlete's word for each weekday the API names in lower case. */
const WEEKDAY_NAMES: Readonly<Record<Weekday, string>> = {
  monday: "Monday",
  tuesday: "Tuesday",
  wednesday: "Wednesday",
  thursday: "Thursday",
  friday: "Friday",
  saturday: "Saturday",
  sunday: "Sunday",
};

/**
 * Write weekdays the API names, such as "tuesday" and "thursday", as the athlete reads them.
 *
 * @param weekdays - The weekdays.
 * @returns The weekdays in words, such as "Tuesday, Thursday".
 */
export function formatWeekdays(weekdays: readonly Weekday[]): string {
  return weekdays.map((weekday) => WEEKDAY_NAMES[weekday]).join(", ");
}
