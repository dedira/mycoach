/**
 * How the app writes the values the API returns: days, durations and distances. It only
 * formats, it never computes.
 */

/** Language of the app's own words and dates. */
const DISPLAY_LOCALE = "en-GB";

/** Shape of a day as the API gives it. */
const ISO_DAY = /^(\d{4})-(\d{2})-(\d{2})$/;

/** How a day is written, such as "Thursday 26 November". */
const DAY_FORMAT = new Intl.DateTimeFormat(DISPLAY_LOCALE, {
  weekday: "long",
  day: "numeric",
  month: "long",
});

/**
 * Write a day the API gives as `YYYY-MM-DD`, in the athlete's calendar.
 *
 * @param isoDay - The day.
 * @returns The day in words.
 */
export function formatDay(isoDay: string): string {
  const parts = ISO_DAY.exec(isoDay);
  if (parts === null) {
    throw new Error(`Not a day: ${isoDay}`);
  }
  const [, year, month, day] = parts.map(Number);
  if (year === undefined || month === undefined || day === undefined) {
    throw new Error(`Not a day: ${isoDay}`);
  }
  return DAY_FORMAT.format(new Date(year, month - 1, day));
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
