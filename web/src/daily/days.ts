/**
 * Days of a week as the app shows them: no coaching, only calendar arithmetic on the
 * days the API gives.
 */

import { parseDay } from "@/format";

/** Days in a week. */
const DAYS_IN_WEEK = 7;

/**
 * Write a day of the athlete's calendar as the API does, `YYYY-MM-DD`.
 *
 * @param date - The day.
 * @returns The day.
 */
export function isoDay(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const year = String(date.getFullYear()).padStart(4, "0");
  return `${year}-${month}-${day}`;
}

/**
 * List the seven days of a week.
 *
 * @param weekStart - Its Monday, as the API gives it.
 * @returns Its days, Monday first.
 * @throws {UnreadableRecord} When it is not a day of the calendar.
 */
export function weekDays(weekStart: string): string[] {
  const monday = parseDay(weekStart);
  return Array.from({ length: DAYS_IN_WEEK }, (_, offset) => {
    const date = new Date(monday);
    date.setDate(monday.getDate() + offset);
    return isoDay(date);
  });
}
