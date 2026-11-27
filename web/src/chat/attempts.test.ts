/**
 * Tests of the attempts kept for the session.
 */
import { describe, expect, it, vi } from "vitest";

import { readAttempt, writeAttempt } from "./attempts";

/** Where these tests keep an attempt. */
const KEY = "test.attempt";

describe("readAttempt and writeAttempt", () => {
  it("read back an attempt kept, and nothing once it is forgotten", () => {
    const attempt = {
      messageId: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      words: "Hi",
      isReusable: true,
    };

    writeAttempt(KEY, attempt);
    expect(readAttempt(KEY)).toEqual(attempt);
    writeAttempt(KEY, null);
    expect(readAttempt(KEY)).toBeNull();
  });

  it("drop a kept value that is not an attempt, and say so", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    sessionStorage.setItem(KEY, JSON.stringify({ words: 3 }));

    expect(readAttempt(KEY)).toBeNull();
    expect(sessionStorage.getItem(KEY)).toBeNull();
    expect(spy).toHaveBeenCalled();
    spy.mockRestore();
  });
});
