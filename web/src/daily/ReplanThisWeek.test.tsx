/**
 * Tests of the button asking the coach to replan the rest of this week, against a
 * simulated API answering with the contract's records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import {
  plannedSession,
  plannedWeek,
  storedWeekReplanJob,
  weekAtVersion,
  weekReplanJob,
} from "../test/records";

/** What the strip says while the coach replans. */
const REPLANNING = "The coach is replanning this week.";

/** What the strip says while the coach replans after a change of the athlete's. */
const BY_ITSELF = "Your change departs from the plan: the coach is replanning this week.";

/** Longest wait for a job polled at the slow pace to end: two polls and a margin. */
const SLOW_JOB_WAIT_MS = 6_000;

/** The version the recorded replanning stores. */
const REPLANNED_VERSION = 2;

/** What the strip says once the new version is the plan. */
const REPLANNED = "This week is replanned.";

/** The coach's reason in the recorded new version. */
const REASON = "Thursday becomes an indoor ride, as you announced.";

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Find the button asking to replan this week.
 *
 * @returns The button.
 */
function replanButton(): Promise<HTMLElement> {
  return screen.findByRole("button", { name: "Replan this week" });
}

describe("ReplanThisWeek", () => {
  it("shows the new version at once, with the days changed and the coach's reason", async () => {
    let weekReads = 0;
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => {
        weekReads += 1;
        const isReplanned = weekReads > 1;
        const title = isReplanned ? "Indoor ride" : "Easy run";
        const week = plannedWeek([plannedSession({ title })]);
        const version = isReplanned ? REPLANNED_VERSION : 1;
        return HttpResponse.json(
          week.checked === null
            ? week
            : {
                ...week,
                checked: { ...week.checked, stored: { ...week.checked.stored, version } },
              },
        );
      }),
      http.post("/api/v1/week-replans", () => HttpResponse.json(weekReplanJob(), { status: 202 })),
      http.get("/api/v1/week-replans/r-1", () => HttpResponse.json(storedWeekReplanJob(REASON))),
    );

    openDaily();
    expect(await screen.findByText("Easy run")).toBeInTheDocument();
    fireEvent.click(await replanButton());

    expect(await screen.findByText(REPLANNED)).toBeInTheDocument();
    expect(await screen.findByText("Indoor ride")).toBeInTheDocument();
    expect(screen.getByText(/Changed: Thu 26\./)).toBeInTheDocument();
    expect(screen.getByText(REASON)).toBeInTheDocument();
    expect(screen.getByText("Changed")).toBeInTheDocument();
  });

  it("says the week stays as it was when no new version was stored", async () => {
    const refused = storedWeekReplanJob(REASON);
    apiServer.use(
      http.post("/api/v1/week-replans", () => HttpResponse.json(weekReplanJob(), { status: 202 })),
      http.get("/api/v1/week-replans/r-1", () =>
        HttpResponse.json({
          ...refused,
          result:
            refused.result === null
              ? null
              : { ...refused.result, checked: null, changed_days: [], changed_inputs: ["facts"] },
        }),
      ),
    );

    openDaily();
    fireEvent.click(await replanButton());

    expect(await screen.findByRole("alert")).toHaveTextContent("the week stays as it was");
    expect(screen.queryByText(REASON)).toBeNull();
  });

  it("hides the changes of an earlier replanning once the athlete asks again", async () => {
    let asked = 0;
    const busy: Problem = { kind: "busy", detail: "The coach is already replanning." };
    apiServer.use(
      http.post("/api/v1/week-replans", () => {
        asked += 1;
        return asked === 1
          ? HttpResponse.json(weekReplanJob(), { status: 202 })
          : HttpResponse.json(busy, { status: 503 });
      }),
      http.get("/api/v1/week-replans/r-1", () => HttpResponse.json(storedWeekReplanJob(REASON))),
    );

    openDaily();
    fireEvent.click(await replanButton());
    expect(await screen.findByText(REASON)).toBeInTheDocument();
    fireEvent.click(await replanButton());

    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    expect(screen.queryByText(REASON)).toBeNull();
  });

  it("says why the coach could not replan, and lets the athlete ask again", async () => {
    const over: Problem = { kind: "conflict", detail: "No day of this week is left to plan." };
    apiServer.use(
      http.post("/api/v1/week-replans", () => HttpResponse.json(weekReplanJob(), { status: 202 })),
      http.get("/api/v1/week-replans/r-1", () =>
        HttpResponse.json(weekReplanJob({ status: "failed", failure: over })),
      ),
    );

    openDaily();
    fireEvent.click(await replanButton());

    expect(await screen.findByText(over.detail)).toBeInTheDocument();
    await waitFor(async () => {
      expect(await replanButton()).toBeEnabled();
    });
    expect(screen.queryByText(REPLANNING)).toBeNull();
  });

  it("follows a replanning the coach asked for by itself, and shows what it changed", async () => {
    let jobReads = 0;
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(weekAtVersion(jobReads > 1 ? REPLANNED_VERSION : 1, "coach")),
      ),
      http.get("/api/v1/week-replans/latest", () =>
        HttpResponse.json(weekReplanJob({ status: "running" })),
      ),
      http.get("/api/v1/week-replans/r-1", () => {
        jobReads += 1;
        const isDone = jobReads > 1;
        return HttpResponse.json(
          isDone ? storedWeekReplanJob(REASON) : weekReplanJob({ status: "running" }),
        );
      }),
    );

    openDaily();

    expect(await screen.findByText(BY_ITSELF)).toBeInTheDocument();
    expect(
      await screen.findByText(REPLANNED, {}, { timeout: SLOW_JOB_WAIT_MS }),
    ).toBeInTheDocument();
    expect(screen.getByText(REASON)).toBeInTheDocument();
  });

  it("shows nothing of a replanning that ended before the view opened", async () => {
    let latestReads = 0;
    apiServer.use(
      http.get("/api/v1/week-replans/latest", () => {
        latestReads += 1;
        return HttpResponse.json(storedWeekReplanJob(REASON));
      }),
    );

    openDaily();

    expect(await replanButton()).toBeEnabled();
    await waitFor(() => {
      expect(latestReads).toBeGreaterThan(0);
    });
    expect(screen.queryByText(REPLANNED)).toBeNull();
    expect(screen.queryByText(REASON)).toBeNull();
  });

  it("follows the athlete's own job even while an older one still reads as pending", async () => {
    const gone: Problem = { kind: "not_found", detail: "No week replan job has this identifier." };
    const polled: string[] = [];
    apiServer.use(
      http.get("/api/v1/week-replans/latest", () =>
        HttpResponse.json(weekReplanJob({ status: "running" })),
      ),
      http.get("/api/v1/week-replans/r-1", () => {
        polled.push("r-1");
        return HttpResponse.json(gone, { status: 404 });
      }),
      http.post("/api/v1/week-replans", () =>
        HttpResponse.json(weekReplanJob({ job_id: "r-2" }), { status: 202 }),
      ),
      http.get("/api/v1/week-replans/r-2", () => {
        polled.push("r-2");
        return HttpResponse.json(weekReplanJob({ job_id: "r-2", status: "running" }));
      }),
    );

    openDaily();
    expect(await screen.findByText(gone.detail)).toBeInTheDocument();
    fireEvent.click(await replanButton());

    expect(await screen.findByText(REPLANNING)).toBeInTheDocument();
    await waitFor(() => {
      expect(polled.at(-1)).toBe("r-2");
    });
  });
});
