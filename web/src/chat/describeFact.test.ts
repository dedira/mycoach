/**
 * Tests of how the chat shows a recorded fact.
 */
import { describe, expect, it } from "vitest";

import { formatsOf } from "../format";
import { describeFact, type FactWords } from "./describeFact";
import { ANSWER_NAMES, INTENSITY_NAMES } from "../names";
import { SPORT_NAMES } from "../sports";
import { FACT_MESSAGES, SESSION_STATUS_NAMES, SLEEP_QUALITY_NAMES } from "./messages";

/** The formats of English, in which these cases are written. */
const ENGLISH = formatsOf("en");

/** How a fact is written in English, in which these cases are written. */
const ENGLISH_FACTS: FactWords = {
  messages: FACT_MESSAGES.en,
  sports: SPORT_NAMES.en,
  intensities: INTENSITY_NAMES.en,
  answers: ANSWER_NAMES.en,
  sessions: SESSION_STATUS_NAMES.en,
  sleeps: SLEEP_QUALITY_NAMES.en,
};

/** Message every fact of these tests comes from. */
const MESSAGE_ID = "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e";

describe("describeFact", () => {
  it("writes a session with each detail, and names the unknown ones", () => {
    expect(
      describeFact(
        {
          kind: "session",
          message_id: MESSAGE_ID,
          status: "reported",
          day: "2026-11-26",
          sport: "road_cycling",
          label: "group ride",
          duration_minutes: 180,
          intensity: "moderate",
          effort: null,
          in_group: true,
        },
        ENGLISH,
        ENGLISH_FACTS,
      ),
    ).toBe(
      "reported session (group ride), Thursday 26 November: Road cycling, 180 min, moderate intensity, effort unknown, group: yes",
    );
    expect(
      describeFact(
        {
          kind: "session",
          message_id: MESSAGE_ID,
          status: "announced",
          day: null,
          sport: null,
          label: null,
          duration_minutes: null,
          intensity: null,
          effort: 6,
          in_group: null,
        },
        ENGLISH,
        ENGLISH_FACTS,
      ),
    ).toBe(
      "announced session, day unknown: sport unknown, duration unknown, intensity unknown, 6/10 effort, group unknown",
    );
  });

  it("writes a check-in and a day off, a missing day said unknown", () => {
    expect(
      describeFact(
        {
          kind: "check_in",
          message_id: MESSAGE_ID,
          day: "2026-11-27",
          sleep_quality: "poor",
          heavy_legs: null,
        },
        ENGLISH,
        ENGLISH_FACTS,
      ),
    ).toBe("check-in, Friday 27 November: poor sleep, heavy legs unknown");
    expect(
      describeFact(
        { kind: "unavailability", message_id: MESSAGE_ID, day: "2026-11-28" },
        ENGLISH,
        ENGLISH_FACTS,
      ),
    ).toBe("unavailable, Saturday 28 November");
  });
});
