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

  it("refuses a day that is not in the calendar instead of shifting the week", () => {
    for (const impossible of ["2026-02-30", "2026-13-01", "2026-04-31", "2026-11-3"]) {
      expect(() => weekDays(impossible)).toThrow(UnreadableRecord);
    }
  });
});
