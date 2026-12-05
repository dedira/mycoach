/**
 * Tests of how the app writes the values the API returns.
 */
import { describe, expect, it } from "vitest";

import { UnreadableRecord } from "./api/errors";
import { formatsOf, parseDay } from "./format";

/** The formats of English, in which these cases are written. */
const { formatDay, formatKilometres, formatMinutes, formatShortDay } = formatsOf("en");

/** The formats of French. */
const FRENCH = formatsOf("fr");

describe("parseDay", () => {
  it("reads a day at midnight in the athlete's calendar", () => {
    const day = parseDay("2026-11-26");
    expect([day.getFullYear(), day.getMonth(), day.getDate(), day.getHours()]).toEqual([
      2026, 10, 26, 0,
    ]);
  });

  it("refuses a day that is not in the calendar", () => {
    expect(() => parseDay("2026-02-30")).toThrow(UnreadableRecord);
  });
});

describe("formatShortDay", () => {
  it("writes the short weekday, the day and the short month", () => {
    expect(formatShortDay("2026-11-26")).toBe("Thu 26 Nov");
  });
});

describe("formatDay", () => {
  it("writes the weekday and the date, in the athlete's calendar", () => {
    expect(formatDay("2026-11-26", new Date(2026, 11, 4))).toBe("Thursday 26 November");
  });

  it("writes the year of a day of another year", () => {
    expect(formatDay("2025-11-26", new Date(2026, 0, 2))).toBe("Wednesday, 26 November 2025");
    expect(formatDay("0050-01-01")).toContain("1 January 50");
  });

  it("refuses what is not a day", () => {
    for (const notADay of [
      "soon",
      "2026-ab-01",
      "2026-11-26T00:00:00",
      "2026-02-30",
      "2026-13-01",
    ]) {
      expect(() => formatDay(notADay)).toThrow(UnreadableRecord);
    }
  });
});

describe("formatMinutes and formatKilometres", () => {
  it("round to the minute and to the tenth of a kilometre", () => {
    expect(formatMinutes(44.6)).toBe("45 min");
    expect(formatKilometres(10.24)).toBe("10.2 km");
  });
});

describe("French formats", () => {
  it("write days, distances, weekdays and numbers in French", () => {
    expect(FRENCH.formatDay("2026-11-26", new Date(2026, 11, 4))).toBe("jeudi 26 novembre");
    expect(FRENCH.formatKilometres(10.25)).toBe("10,3 km");
    expect(FRENCH.formatWeekdays(["tuesday", "thursday"])).toBe("mardi, jeudi");
    expect(FRENCH.formatNumber(9, 1)).toBe("9,0");
    expect(FRENCH.formatList(["genou", "cheville"])).toBe("genou et cheville");
    expect(FRENCH.formatCount(1200000)).toBe("1\u202f200\u202f000");
    expect(FRENCH.formatNumber(1500, 0)).toBe("1500");
  });
});
