/**
 * Tests of what the Constraints and availability form says before saving, on dates the
 * browser's date field may hold but the app cannot read.
 */
import { describe, expect, it } from "vitest";

import { athleteConstraints } from "../test/records";
import { disagreementsOf, draftOf, SKIPPED_OFF_ITS_DAYS } from "./constraintsDraft";

describe("disagreementsOf", () => {
  it("leaves a skipped date it cannot read to the API, without throwing", () => {
    const draft = draftOf(athleteConstraints());
    const [practice] = draft.weekly;
    if (practice === undefined) {
      throw new Error("the record holds a weekly commitment");
    }

    const typed = { ...draft, weekly: [{ ...practice, skippedDates: ["20277-02-16"] }] };

    expect(disagreementsOf(typed)).toEqual([]);
  });

  it("says a skipped date listed twice", () => {
    const draft = draftOf(athleteConstraints());
    const [practice] = draft.weekly;
    if (practice === undefined) {
      throw new Error("the record holds a weekly commitment");
    }

    const typed = {
      ...draft,
      weekly: [{ ...practice, skippedDates: ["2027-02-16", "2027-02-16"] }],
    };

    expect(disagreementsOf(typed)).toEqual([SKIPPED_OFF_ITS_DAYS]);
  });
});
