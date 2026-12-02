/**
 * Tests of the button asking the coach to replan the rest of this week, against a
 * simulated API answering with the contract's records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer, NEVER_REPLANNED } from "../test/setup";
import { showTab } from "../test/tabs";
import {
  fetchJob,
  memoryView,
  plannedSession,
  plannedWeek,
  restoredWeek,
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

/** What a fetch that brought nothing answers. */
const FETCHED_NOTHING = {
  since: "2026-10-31",
  until: "2026-11-27",
  activities: [],
  issues: {},
  missing: {},
};

/** A change the coach proposes to remember: Monday becomes a rest day. */
const PROPOSAL = {
  proposal_id: "p-1",
  message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
  proposed_at: "2026-11-26T08:00:00+01:00",
  description: "Monday is a rest day",
  update: {
    kind: "preference" as const,
    long_run_weekdays: null,
    rest_weekdays: ["monday" as const],
  },
};

/**
 * Answer the latest replanning as never asked for until a change, then as one the coach
 * runs by itself, and its job as running, then as stored once read again.
 *
 * @returns A function that marks the change made.
 */
function replanningAfterAChange(): () => void {
  let isChanged = false;
  let jobReads = 0;
  apiServer.use(
    http.get("/api/v1/weeks/:week", () =>
      HttpResponse.json(weekAtVersion(jobReads > 1 ? REPLANNED_VERSION : 1, "coach")),
    ),
    http.get("/api/v1/week-replans/latest", () =>
      isChanged
        ? HttpResponse.json(weekReplanJob({ status: "running" }))
        : HttpResponse.json(NEVER_REPLANNED, { status: 404 }),
    ),
    http.get("/api/v1/week-replans/r-1", () => {
      jobReads += 1;
      const isDone = jobReads > 1;
      return HttpResponse.json(
        isDone ? storedWeekReplanJob(REASON) : weekReplanJob({ status: "running" }),
      );
    }),
  );
  return () => {
    isChanged = true;
  };
}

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

  it("follows a replanning pending when the view opens, without saying who asked for it", async () => {
    apiServer.use(
      http.get("/api/v1/week-replans/latest", () =>
        HttpResponse.json(weekReplanJob({ status: "running" })),
      ),
      http.get("/api/v1/week-replans/r-1", () =>
        HttpResponse.json(weekReplanJob({ status: "running" })),
      ),
    );

    openDaily();

    expect(await screen.findByText(REPLANNING)).toBeInTheDocument();
    expect(screen.queryByText(BY_ITSELF)).toBeNull();
  });

  it("follows a replanning the coach asked for by itself after a fetch, and shows what it changed", async () => {
    const markChanged = replanningAfterAChange();
    apiServer.use(
      http.post("/api/v1/fetches", () => {
        markChanged();
        return HttpResponse.json(fetchJob(), { status: 202 });
      }),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED_NOTHING })),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Fetch activities" }));

    expect(await screen.findByText(BY_ITSELF)).toBeInTheDocument();
    expect(
      await screen.findByText(REPLANNED, {}, { timeout: SLOW_JOB_WAIT_MS }),
    ).toBeInTheDocument();
    expect(screen.getByText(REASON)).toBeInTheDocument();
  });

  it("follows a replanning the coach asked for by itself after a memory change accepted", async () => {
    let isAccepted = false;
    const markChanged = replanningAfterAChange();
    apiServer.use(
      http.get("/api/v1/memory", () =>
        HttpResponse.json(memoryView({ pending: isAccepted ? [] : [PROPOSAL] })),
      ),
      http.post("/api/v1/memory/proposals/:id/accept", () => {
        isAccepted = true;
        markChanged();
        return HttpResponse.json(PROPOSAL);
      }),
    );

    openDaily();
    await showTab(/^Memory/);
    fireEvent.click(await screen.findByRole("button", { name: "Remember it" }));

    expect(await screen.findByText(BY_ITSELF)).toBeInTheDocument();
  });

  it("stops saying the week is replanned once another version is shown", async () => {
    let replanned = false;
    let restored = false;
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => {
        const version = restored ? 3 : replanned ? REPLANNED_VERSION : 1;
        return HttpResponse.json(weekAtVersion(version, restored ? "athlete" : "coach"));
      }),
      http.post("/api/v1/week-replans", () => HttpResponse.json(weekReplanJob(), { status: 202 })),
      http.get("/api/v1/week-replans/r-1", () => {
        replanned = true;
        return HttpResponse.json(storedWeekReplanJob(REASON));
      }),
      http.post("/api/v1/weeks/current/restore", () => {
        restored = true;
        return HttpResponse.json(restoredWeek());
      }),
    );

    openDaily();
    fireEvent.click(await replanButton());
    expect(await screen.findByText(REPLANNED)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Restore previous version" }));

    expect(await screen.findByText("Version 3, by you")).toBeInTheDocument();
    expect(screen.queryByText(REPLANNED)).toBeNull();
  });

  it("shows nothing of a replanning that ended before the view opened", async () => {
    let isFollowed = false;
    let tellAnswered: () => void = () => undefined;
    const isAnswered = new Promise<void>((resolve) => {
      tellAnswered = resolve;
    });
    apiServer.use(
      http.get("/api/v1/week-replans/latest", () => {
        tellAnswered();
        return HttpResponse.json(storedWeekReplanJob(REASON));
      }),
      http.get("/api/v1/weeks/:week", async () => {
        await isAnswered;
        return HttpResponse.json(weekAtVersion(REPLANNED_VERSION, "coach"));
      }),
      http.get("/api/v1/week-replans/r-1", () => {
        isFollowed = true;
        return HttpResponse.json(storedWeekReplanJob(REASON));
      }),
    );

    openDaily();

    expect(await screen.findByText("Version 2, by the coach")).toBeInTheDocument();
    expect(isFollowed).toBe(false);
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
