/**
 * Tests of which failed reads the app tries again.
 */
import { describe, expect, it } from "vitest";

import { ServerFailure, Unreachable, type Problem } from "./errors";
import { createAppQueryClient, shouldRetry } from "./queryClient";

/**
 * Build a problem the API answers.
 *
 * @param kind - What went wrong.
 * @returns The problem.
 */
function problem(kind: Problem["kind"]): Problem {
  return { kind, code: "busy", detail: "detail", values: { names: [] } };
}

describe("shouldRetry", () => {
  it("tries again an error that passes by itself, twice at most", () => {
    expect(shouldRetry(0, problem("busy"))).toBe(true);
    expect(shouldRetry(1, problem("unavailable"))).toBe(true);
    expect(shouldRetry(2, problem("busy"))).toBe(false);
  });

  it("tries again when the server could not be reached", () => {
    expect(shouldRetry(0, new Unreachable(new TypeError("Failed to fetch")))).toBe(true);
  });

  it("never tries again a failure of the server that answered without a problem", () => {
    expect(shouldRetry(0, new ServerFailure(502))).toBe(false);
  });

  it("never tries again an answer that cannot be read, or a bug", () => {
    expect(shouldRetry(0, new SyntaxError("Unexpected end of JSON input"))).toBe(false);
    expect(shouldRetry(0, new Error("Query data cannot be undefined"))).toBe(false);
    expect(shouldRetry(0, new TypeError("Cannot read properties of undefined"))).toBe(false);
  });

  it("never tries again an error the athlete must act on", () => {
    for (const kind of ["not_found", "conflict", "invalid", "configuration", "internal"] as const) {
      expect(shouldRetry(0, problem(kind))).toBe(false);
    }
  });
});

describe("createAppQueryClient", () => {
  it("sends requests even when the device says it is offline: the server is on it", () => {
    const options = createAppQueryClient().getDefaultOptions();

    expect(options.queries?.networkMode).toBe("always");
    expect(options.mutations?.networkMode).toBe("always");
  });
});
