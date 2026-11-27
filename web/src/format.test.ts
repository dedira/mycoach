/**
 * Tests of how the app writes the values the API returns.
 */
import { describe, expect, it } from "vitest";

import { formatDay, formatKilometres, formatMinutes } from "./format";

describe("formatDay", () => {
  it("writes the weekday and the date, in the athlete's calendar", () => {
    expect(formatDay("2026-11-26")).toBe("Thursday 26 November");
  });

  it("refuses what is not a day", () => {
    expect(() => formatDay("soon")).toThrow("Not a day: soon");
    expect(() => formatDay("2026-ab-01")).toThrow("Not a day: 2026-ab-01");
    expect(() => formatDay("2026-11-26T00:00:00")).toThrow("Not a day");
  });
});

describe("formatMinutes and formatKilometres", () => {
  it("round to the minute and to the tenth of a kilometre", () => {
    expect(formatMinutes(44.6)).toBe("45 min");
    expect(formatKilometres(10.24)).toBe("10.2 km");
  });
});
