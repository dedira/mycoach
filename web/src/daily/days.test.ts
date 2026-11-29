/**
 * Tests of the days of a week the app shows.
 */
import { describe, expect, it } from "vitest";

import { UnreadableRecord } from "@/api/errors";

import { weekDays } from "./days";

describe("weekDays", () => {
  it("gives the seven days of a week from its Monday, across a month", () => {
    expect(weekDays("2026-11-30")).toEqual([
      "2026-11-30",
      "2026-12-01",
      "2026-12-02",
      "2026-12-03",
      "2026-12-04",
      "2026-12-05",
      "2026-12-06",
    ]);
  });

  it("keeps the days of a week across a change of daylight saving time", () => {
    expect(weekDays("2026-03-23")).toEqual([
      "2026-03-23",
      "2026-03-24",
      "2026-03-25",
      "2026-03-26",
      "2026-03-27",
      "2026-03-28",
      "2026-03-29",
    ]);
  });

  it("writes an early year on four digits, as the API does", () => {
    expect(weekDays("0050-01-04")[1]).toBe("0050-01-05");
  });

  it("refuses a day that is not in the calendar instead of shifting the week", () => {
    for (const impossible of ["2026-02-30", "2026-13-01", "2026-04-31", "2026-11-3"]) {
      expect(() => weekDays(impossible)).toThrow(UnreadableRecord);
    }
  });
});
