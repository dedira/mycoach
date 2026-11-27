/**
 * Tests of which failed reads the app tries again.
 */
import { describe, expect, it } from "vitest";

import type { Problem } from "./client";
import { shouldRetry } from "./queryClient";

/**
 * Build a problem the API answers.
 *
 * @param kind - What went wrong.
 * @returns The problem.
 */
function problem(kind: Problem["kind"]): Problem {
  return { kind, detail: "detail" };
}

describe("shouldRetry", () => {
  it("tries again an error that passes by itself, twice at most", () => {
    expect(shouldRetry(1, problem("busy"))).toBe(true);
    expect(shouldRetry(2, problem("unavailable"))).toBe(true);
    expect(shouldRetry(3, problem("busy"))).toBe(false);
  });

  it("tries again when the server could not be reached", () => {
    expect(shouldRetry(1, new TypeError("Failed to fetch"))).toBe(true);
  });

  it("never tries again an error the athlete must act on", () => {
    for (const kind of ["not_found", "conflict", "invalid", "configuration", "internal"] as const) {
      expect(shouldRetry(1, problem(kind))).toBe(false);
    }
  });
});
