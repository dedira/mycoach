/**
 * Days of a week as the app shows them: no coaching, only calendar arithmetic on the
 * days the API gives.
 */

import { UnreadableRecord } from "@/api/errors";

/** Shape of a day as the API gives it. */
const ISO_DAY = /^(?<year>\d{4})-(?<month>\d{2})-(?<day>\d{2})$/;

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
  return `${String(date.getFullYear())}-${month}-${day}`;
}

/**
 * List the seven days of a week.
 *
 * @param weekStart - Its Monday, as the API gives it.
 * @returns Its days, Monday first.
 * @throws {UnreadableRecord} When it is not a day.
 */
export function weekDays(weekStart: string): string[] {
  const groups = ISO_DAY.exec(weekStart)?.groups;
  if (groups === undefined) {
    throw new UnreadableRecord(`The coach sent a week the app cannot read: ${weekStart}`);
  }
  const monday = new Date(Number(groups.year), Number(groups.month) - 1, Number(groups.day));
  return Array.from({ length: DAYS_IN_WEEK }, (_, offset) => {
    const date = new Date(monday);
    date.setDate(monday.getDate() + offset);
    return isoDay(date);
  });
}
