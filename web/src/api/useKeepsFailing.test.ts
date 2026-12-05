/**
 * Tests of when a read counts as failing again and again for a reason that may pass.
 */
import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { problem } from "../test/problems";
import type { Problem } from "./errors";
import { FAILURES_BEFORE_HINT, useKeepsFailing } from "./useKeepsFailing";

/** A failure that passes by itself. */
const BUSY: Problem = problem("busy", "busy");

/** A failure that will not pass by itself. */
const GONE: Problem = problem("not_found", "job_unknown");

/** A read as the hook takes it. */
type Read = Parameters<typeof useKeepsFailing>[0];

/** When the read first succeeded. */
const FIRST_SUCCESS = 1_000;

/** When it succeeded again. */
const SECOND_SUCCESS = 2_000;

describe("useKeepsFailing", () => {
  it("tells once the read failed enough times in a row since its last success", () => {
    const { result, rerender } = renderHook<boolean, Read>(useKeepsFailing, {
      initialProps: { error: null, dataUpdatedAt: FIRST_SUCCESS, errorUpdateCount: 0 },
    });
    expect(result.current).toBe(false);

    rerender({ error: BUSY, dataUpdatedAt: FIRST_SUCCESS, errorUpdateCount: 1 });
    expect(result.current).toBe(false);

    rerender({
      error: BUSY,
      dataUpdatedAt: FIRST_SUCCESS,
      errorUpdateCount: FAILURES_BEFORE_HINT,
    });
    expect(result.current).toBe(true);
  });

  it("starts counting again after a success", () => {
    const { result, rerender } = renderHook<boolean, Read>(useKeepsFailing, {
      initialProps: {
        error: BUSY,
        dataUpdatedAt: FIRST_SUCCESS,
        errorUpdateCount: FAILURES_BEFORE_HINT,
      },
    });
    rerender({
      error: null,
      dataUpdatedAt: SECOND_SUCCESS,
      errorUpdateCount: FAILURES_BEFORE_HINT,
    });
    expect(result.current).toBe(false);

    rerender({
      error: BUSY,
      dataUpdatedAt: SECOND_SUCCESS,
      errorUpdateCount: FAILURES_BEFORE_HINT + 1,
    });
    expect(result.current).toBe(false);
  });

  it("keeps telling while a read with no answer yet is asked again", () => {
    const { result, rerender } = renderHook<boolean, Read>(useKeepsFailing, {
      initialProps: { error: null, dataUpdatedAt: 0, errorUpdateCount: 0 },
    });
    rerender({ error: null, dataUpdatedAt: 0, errorUpdateCount: FAILURES_BEFORE_HINT });

    expect(result.current).toBe(true);
  });

  it("leaves a failure for good to the read's own message", () => {
    const { result } = renderHook<boolean, Read>(useKeepsFailing, {
      initialProps: { error: GONE, dataUpdatedAt: 0, errorUpdateCount: FAILURES_BEFORE_HINT },
    });

    expect(result.current).toBe(false);
  });
});
