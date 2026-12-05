/**
 * Tests of the button asking the coach for next week, against a simulated API answering
 * with the contract's records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { problem, wordsOf } from "../test/problems";
import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { AFTER_ONE_POLL, STILL_TRYING } from "../test/waits";
import { storedWeekProposalJob, weekProposalJob } from "../test/records";

/** What the strip says while the coach plans. */
const PLANNING = "The coach is planning next week.";

/** What the strip says once next week is stored. */
const PLANNED = "Next week is planned.";

/** Reads failing before the query gives up: a first attempt and its two retries. */
const ATTEMPTS_OF_ONE_READ = 3;

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Find the button asking for next week.
 *
 * @returns The button.
 */
function planButton(): Promise<HTMLElement> {
  return screen.findByRole("button", { name: "Plan next week" });
}

describe("PlanNextWeek", () => {
  it("still says the coach plans while its job cannot be read for a passing reason", async () => {
    const away: Problem = problem("unavailable", "model_unavailable");
    let reads = 0;
    apiServer.use(
      http.post("/api/v1/week-proposals", () =>
        HttpResponse.json(weekProposalJob(), { status: 202 }),
      ),
      http.get("/api/v1/week-proposals/w-1", () => {
        reads += 1;
        const isAway = reads <= ATTEMPTS_OF_ONE_READ;
        return isAway
          ? HttpResponse.json(away, { status: 503 })
          : HttpResponse.json(weekProposalJob({ status: "running" }));
      }),
    );

    openDaily();
    fireEvent.click(await planButton());

    expect(await screen.findByText(PLANNING)).toBeInTheDocument();
    await waitFor(() => {
      expect(reads).toBe(ATTEMPTS_OF_ONE_READ);
    });
    expect(screen.getByText(PLANNING)).toBeInTheDocument();
    expect(screen.queryByText(wordsOf(away))).toBeNull();
    expect(screen.queryByText(STILL_TRYING)).toBeNull();
    expect(await planButton()).toBeDisabled();
  });

  it("says the coach cannot be reached once its job keeps failing for a passing reason", async () => {
    const away: Problem = problem("unavailable", "model_unavailable");
    apiServer.use(
      http.post("/api/v1/week-proposals", () =>
        HttpResponse.json(weekProposalJob(), { status: 202 }),
      ),
      http.get("/api/v1/week-proposals/w-1", () => HttpResponse.json(away, { status: 503 })),
    );

    openDaily();
    fireEvent.click(await planButton());

    expect(await screen.findByText(STILL_TRYING, {}, AFTER_ONE_POLL)).toBeInTheDocument();
    expect(screen.getByText(PLANNING)).toBeInTheDocument();
    expect(await planButton()).toBeDisabled();
  });

  it("says why its job cannot be read when it will not pass by itself, and stops planning", async () => {
    const gone: Problem = problem("not_found", "job_unknown");
    apiServer.use(
      http.post("/api/v1/week-proposals", () =>
        HttpResponse.json(weekProposalJob(), { status: 202 }),
      ),
      http.get("/api/v1/week-proposals/w-1", () => HttpResponse.json(gone, { status: 404 })),
    );

    openDaily();
    fireEvent.click(await planButton());

    expect(await screen.findByText(wordsOf(gone))).toBeInTheDocument();
    expect(screen.queryByText(PLANNING)).toBeNull();
    expect(await planButton()).toBeEnabled();
  });

  it("shows only why a new proposal could not start once its job could not be read", async () => {
    const gone: Problem = problem("not_found", "job_unknown");
    const busy: Problem = problem("busy", "busy");
    let asked = 0;
    apiServer.use(
      http.post("/api/v1/week-proposals", () => {
        asked += 1;
        const isFirst = asked === 1;
        return isFirst
          ? HttpResponse.json(weekProposalJob(), { status: 202 })
          : HttpResponse.json(busy, { status: 503 });
      }),
      http.get("/api/v1/week-proposals/w-1", () => HttpResponse.json(gone, { status: 404 })),
    );

    openDaily();
    fireEvent.click(await planButton());
    expect(await screen.findByText(wordsOf(gone))).toBeInTheDocument();
    fireEvent.click(await planButton());

    expect(await screen.findByText(wordsOf(busy))).toBeInTheDocument();
    expect(screen.queryByText(wordsOf(gone))).toBeNull();
  });

  it("shows only why a new proposal could not start, not that the last week was planned", async () => {
    const busy: Problem = problem("busy", "busy");
    let asked = 0;
    apiServer.use(
      http.post("/api/v1/week-proposals", () => {
        asked += 1;
        const isFirst = asked === 1;
        return isFirst
          ? HttpResponse.json(weekProposalJob(), { status: 202 })
          : HttpResponse.json(busy, { status: 503 });
      }),
      http.get("/api/v1/week-proposals/w-1", () => HttpResponse.json(storedWeekProposalJob())),
    );

    openDaily();
    fireEvent.click(await planButton());
    expect(await screen.findByText(PLANNED)).toBeInTheDocument();
    fireEvent.click(await planButton());

    expect(await screen.findByText(wordsOf(busy))).toBeInTheDocument();
    expect(asked).toBe(2);
    expect(screen.queryByText(PLANNED)).toBeNull();
  });
});
