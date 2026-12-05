/**
 * How the app reads the days the API gives and writes the values it returns: days,
 * weekdays, durations, distances and numbers, in the locale of the app's language. It
 * only reads and formats, it never computes.
 */
import { UnreadableRecord } from "./api/errors";
import type { components } from "./api/schema";
import { type Language, LOCALES } from "./i18n/language";
import { useLanguage } from "./i18n/LanguageProvider";

/** Shape of a day as the API gives it. */
const ISO_DAY = /^(?<year>\d{4})-(?<month>\d{2})-(?<day>\d{2})$/;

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
    throw new UnreadableRecord("day", isoDay);
  }
  return date;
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

type Weekday = components["schemas"]["Weekday"];

/** Every weekday the API names, Monday first. */
export const WEEKDAYS: readonly Weekday[] = [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday",
  "saturday",
  "sunday",
];

/** A Monday, from which each weekday's name is read in the locale. */
const A_MONDAY = new Date(2024, 0, 1);

/** How the app writes days, durations, distances and weekdays in one language. */
export interface Formats {
  /**
   * Write a day the API gives as `YYYY-MM-DD`, with its year when it is not the current
   * one, so a day of last year never reads as one of this year.
   *
   * @throws {UnreadableRecord} When it is not a day of the calendar.
   */
  readonly formatDay: (isoDay: string, today?: Date) => string;
  /**
   * Write a day the API gives as `YYYY-MM-DD` in short, for a list.
   *
   * @throws {UnreadableRecord} When it is not a day of the calendar.
   */
  readonly formatShortDay: (isoDay: string) => string;
  /** Write a duration in whole minutes, such as "45 min". */
  readonly formatMinutes: (minutes: number) => string;
  /** Write a distance to the tenth of a kilometre, such as "10.2 km". */
  readonly formatKilometres: (kilometres: number) => string;
  /** Write weekdays the API names, such as "tuesday", in words, separated by commas. */
  readonly formatWeekdays: (weekdays: readonly Weekday[]) => string;
  /** Write names as one list, such as "knee and ankle". */
  readonly formatList: (names: readonly string[]) => string;
  /** Write a date in long, without its year, such as "Thursday 26 November". */
  readonly formatLongDate: (date: Date) => string;
  /** Write a day the API gives by its weekday in short and its date, such as "Thu 26". */
  readonly formatWeekdayDate: (isoDay: string) => string;
  /** Write a day the API gives by its date and month in short, such as "24 Nov". */
  readonly formatDayMonth: (isoDay: string) => string;
  /** Write a value of a chart's axis, at most one decimal and no grouping, such as "2.5". */
  readonly formatAxisValue: (value: number) => string;
  /** Write a count, whole and grouped, such as "1,200,000". */
  readonly formatCount: (count: number) => string;
  /** Write a number with a fixed count of decimals and no grouping, such as "9.0". */
  readonly formatNumber: (value: number, digits: number) => string;
}

/**
 * Build the formats of one language.
 *
 * @param language - The language.
 * @returns Its formats.
 */
function buildFormats(language: Language): Formats {
  const locale = LOCALES[language];
  const day = new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long" });
  const dayWithYear = new Intl.DateTimeFormat(locale, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  const shortDay = new Intl.DateTimeFormat(locale, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
  const tenths = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  const wholes = new Intl.NumberFormat(locale, { maximumFractionDigits: 0, useGrouping: false });
  const counts = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 });
  const weekdayDate = new Intl.DateTimeFormat(locale, { weekday: "short", day: "numeric" });
  const dayMonth = new Intl.DateTimeFormat(locale, { day: "numeric", month: "short" });
  const axisValue = new Intl.NumberFormat(locale, { maximumFractionDigits: 1, useGrouping: false });
  const weekdayName = new Intl.DateTimeFormat(locale, { weekday: "long" });
  const list = new Intl.ListFormat(locale, { type: "conjunction" });
  const weekdayNames = Object.fromEntries(
    WEEKDAYS.map((weekday, offset) => [
      weekday,
      weekdayName.format(
        new Date(A_MONDAY.getFullYear(), A_MONDAY.getMonth(), A_MONDAY.getDate() + offset),
      ),
    ]),
  ) as Record<Weekday, string>;
  return {
    /**
     * @param isoDay - The day.
     * @param today - The athlete's today, now by default.
     * @returns The day in words.
     */
    formatDay: (isoDay, today = new Date()) => {
      const parsed = parseDay(isoDay);
      const isThisYear = parsed.getFullYear() === today.getFullYear();
      return (isThisYear ? day : dayWithYear).format(parsed);
    },
    /**
     * @param isoDay - The day.
     * @returns The day in short.
     */
    formatShortDay: (isoDay) => shortDay.format(parseDay(isoDay)),
    /**
     * @param minutes - The duration.
     * @returns The duration in words.
     */
    formatMinutes: (minutes) => `${wholes.format(Math.round(minutes))} min`,
    /**
     * @param kilometres - The distance.
     * @returns The distance in words.
     */
    formatKilometres: (kilometres) => `${tenths.format(kilometres)} km`,
    /**
     * @param weekdays - The weekdays.
     * @returns The weekdays in words.
     */
    formatWeekdays: (weekdays) => weekdays.map((weekday) => weekdayNames[weekday]).join(", "),
    /**
     * @param names - The names.
     * @returns The names as one list.
     */
    formatList: (names) => list.format(names),
    /**
     * @param date - The date.
     * @returns The date in words.
     */
    formatLongDate: (date) => day.format(date),
    /**
     * @param isoDay - The day.
     * @returns The weekday in short and the date.
     */
    formatWeekdayDate: (isoDay) => weekdayDate.format(parseDay(isoDay)),
    /**
     * @param isoDay - The day.
     * @returns The date and the month in short.
     */
    formatDayMonth: (isoDay) => dayMonth.format(parseDay(isoDay)),
    /**
     * @param value - The value.
     * @returns The value in figures.
     */
    formatAxisValue: (value) => axisValue.format(value),
    /**
     * @param count - The count.
     * @returns The count in figures, grouped.
     */
    formatCount: (count) => counts.format(count),
    /**
     * @param value - The number.
     * @param digits - Its decimals.
     * @returns The number in figures.
     */
    formatNumber: (value, digits) =>
      new Intl.NumberFormat(locale, {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
        useGrouping: false,
      }).format(value),
  };
}

/** The formats of each language, built once. */
const FORMATS: Readonly<Record<Language, Formats>> = {
  fr: buildFormats("fr"),
  en: buildFormats("en"),
};

/**
 * Give the formats of a language, for code outside a component.
 *
 * @param language - The language.
 * @returns Its formats.
 */
export function formatsOf(language: Language): Formats {
  return FORMATS[language];
}

/**
 * Give the formats of the app's language.
 *
 * @returns The formats.
 */
export function useFormat(): Formats {
  return FORMATS[useLanguage().language];
}
