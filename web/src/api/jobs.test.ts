/**
 * Tests of how the app tells which failure of a read to show and when to read again.
 */
import { describe, expect, it } from "vitest";

import { problem } from "../test/problems";
import { ServerFailure, Unreachable, type Problem } from "./errors";
import { lastingError, retryWhilePassing } from "./jobs";

/** A failure that passes by itself. */
const BUSY: Problem = problem("busy", "busy");

/** A failure that will not pass by itself. */
const GONE: Problem = problem("not_found", "job_unknown");

/** Wait given to the retry policy under test. */
const INTERVAL_MS = 2_000;

describe("lastingError", () => {
  it("gives the error of a read that failed for good", () => {
    expect(lastingError({ isError: true, error: GONE })).toBe(GONE);
  });

  it("hides a failure that passes by itself or an unreachable server", () => {
    expect(lastingError({ isError: true, error: BUSY })).toBeNull();
    expect(lastingError({ isError: true, error: new Unreachable(new TypeError()) })).toBeNull();
  });

  it("gives nothing for a read that did not fail", () => {
    expect(lastingError({ isError: false, error: null })).toBeNull();
  });
});

describe("retryWhilePassing", () => {
  const wait = retryWhilePassing(INTERVAL_MS);

  it("reads again after a failure that passes by itself", () => {
    expect(wait({ state: { error: BUSY } })).toBe(INTERVAL_MS);
  });

  it("reads again when no answer came or the answer held no problem", () => {
    expect(wait({ state: { error: new Unreachable(new TypeError()) } })).toBe(INTERVAL_MS);
    expect(wait({ state: { error: new ServerFailure(502) } })).toBe(INTERVAL_MS);
  });

  it("stops after a success or a failure for good", () => {
    expect(wait({ state: { error: null } })).toBe(false);
    expect(wait({ state: { error: GONE } })).toBe(false);
  });
});
