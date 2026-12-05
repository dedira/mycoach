/**
 * Tests of the chat's messages that take values, in each language.
 */
import { describe, expect, it } from "vitest";

import { CHAT_MESSAGES, FACT_MESSAGES } from "./messages";

/** A change the coach describes. */
const CHANGE = "rest on Mondays";

/** A day, as the app writes it. */
const DAY = "Thursday 26 November";

/** Details of a fact, as the app writes them. */
const DETAILS = "45 min";

describe("CHAT_MESSAGES", () => {
  it("says a change was not proposed, and why", () => {
    expect(CHAT_MESSAGES.en.notProposed(CHANGE, "already known")).toBe(
      "Not proposed for memory, rest on Mondays: already known",
    );
    expect(CHAT_MESSAGES.fr.notProposed(CHANGE, "already known")).toBe(
      "Non proposé pour la mémoire, rest on Mondays : already known",
    );
  });

  it("says a change waits to be accepted", () => {
    expect(CHAT_MESSAGES.en.toRemember(CHANGE)).toBe(
      "To remember, once you accept it: rest on Mondays",
    );
    expect(CHAT_MESSAGES.fr.toRemember(CHANGE)).toBe(
      "À mémoriser, une fois accepté : rest on Mondays",
    );
  });
});

describe("FACT_MESSAGES", () => {
  it("writes an intensity", () => {
    expect(FACT_MESSAGES.en.intensity("moderate")).toBe("moderate intensity");
    expect(FACT_MESSAGES.fr.intensity("moderate")).toBe("intensité modérée");
  });

  it("writes an effort", () => {
    expect(FACT_MESSAGES.en.effort(6)).toBe("6/10 effort");
    expect(FACT_MESSAGES.fr.effort(6)).toBe("effort 6/10");
  });

  it("writes whether a session was in a group", () => {
    expect(FACT_MESSAGES.en.group(true)).toBe("group: yes");
    expect(FACT_MESSAGES.fr.group(false)).toBe("en groupe : non");
  });

  it("writes how the athlete slept", () => {
    expect(FACT_MESSAGES.en.sleep("poor")).toBe("poor sleep");
    expect(FACT_MESSAGES.fr.sleep("poor")).toBe("mauvais sommeil");
  });

  it("writes whether the legs feel heavy", () => {
    expect(FACT_MESSAGES.en.heavyLegs(false)).toBe("heavy legs: no");
    expect(FACT_MESSAGES.fr.heavyLegs(true)).toBe("jambes lourdes : oui");
  });

  it("writes a session, with its label", () => {
    expect(FACT_MESSAGES.en.session("reported", "group ride", DAY, DETAILS)).toBe(
      "reported session (group ride), Thursday 26 November: 45 min",
    );
    expect(FACT_MESSAGES.fr.session("announced", null, "jeudi 26 novembre", DETAILS)).toBe(
      "séance annoncée, jeudi 26 novembre : 45 min",
    );
  });

  it("writes a check-in", () => {
    expect(FACT_MESSAGES.en.checkIn(DAY, DETAILS)).toBe("check-in, Thursday 26 November: 45 min");
    expect(FACT_MESSAGES.fr.checkIn("jeudi 26 novembre", "bon sommeil")).toBe(
      "ressenti, jeudi 26 novembre : bon sommeil",
    );
  });

  it("writes a day off", () => {
    expect(FACT_MESSAGES.en.unavailable(DAY)).toBe("unavailable, Thursday 26 November");
    expect(FACT_MESSAGES.fr.unavailable("jeudi 26 novembre")).toBe(
      "indisponible, jeudi 26 novembre",
    );
  });

  it("writes a skipped session", () => {
    expect(FACT_MESSAGES.en.skippedSession(DAY, "running")).toBe(
      "skipped session, Thursday 26 November: running",
    );
    expect(FACT_MESSAGES.fr.skippedSession("jeudi 26 novembre", "running")).toBe(
      "séance sautée, jeudi 26 novembre : running",
    );
  });
});
