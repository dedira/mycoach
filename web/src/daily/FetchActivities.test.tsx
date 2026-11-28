/**
 * Tests of the button fetching the latest activities, against a simulated API answering
 * with the contract's records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { dueToday, fetchedActivity, fetchJob } from "../test/records";

/** What a fetch of the last 28 days brought: two activities, one set aside. */
const FETCHED = {
  since: "2026-10-31",
  until: "2026-11-27",
  activities: [fetchedActivity(), fetchedActivity({ source_id: "2" })],
  issues: { "1": [], "2": ["elevation_gain_too_steep" as const] },
  missing: {},
};

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Find the button fetching the latest activities.
 *
 * @returns The button.
 */
function fetchButton(): Promise<HTMLElement> {
  return screen.findByRole("button", { name: "Fetch latest activities" });
}

describe("FetchActivities", () => {
  it("fetches the latest activities, says what came, and reads today again", async () => {
    let todayReads = 0;
    let started = 0;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
      http.post("/api/v1/fetches", () => {
        started += 1;
        return HttpResponse.json(fetchJob(), { status: 202 });
      }),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();
    const button = await fetchButton();
    await waitFor(() => {
      expect(todayReads).toBe(1);
    });
    fireEvent.click(button);

    expect(
      await screen.findByText(
        "Fetched 2 activities from Saturday 31 October to Friday 27 November, 1 set aside for impossible measurements.",
      ),
    ).toBeInTheDocument();
    expect(started).toBe(1);
    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(1);
    });
  });

  it("follows a fetch still running when the view opens, the button disabled meanwhile", async () => {
    let reads = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(fetchJob({ status: "running" }))),
      http.get("/api/v1/fetches/f-1", () => {
        reads += 1;
        const isDone = reads > 1;
        return HttpResponse.json(
          isDone
            ? fetchJob({ status: "succeeded", result: FETCHED })
            : fetchJob({ status: "running" }),
        );
      }),
    );

    openDaily();

    expect(await screen.findByText("Fetching the latest activities.")).toBeInTheDocument();
    expect(await fetchButton()).toBeDisabled();
    expect(
      await screen.findByText(/Fetched 2 activities/, {}, { timeout: 4_000 }),
    ).toBeInTheDocument();
    expect(await fetchButton()).toBeEnabled();
  });

  it("says why a fetch failed, in the API's words", async () => {
    const failure: Problem = {
      kind: "upstream",
      detail: "The activity platform refused the personal key while listing activities.",
    };
    apiServer.use(
      http.post("/api/v1/fetches", () => HttpResponse.json(fetchJob(), { status: 202 })),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "failed", failure })),
      ),
    );

    openDaily();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(failure.detail)).toBeInTheDocument();
    expect(await fetchButton()).toBeEnabled();
  });

  it("shows the last fetch that ended without saying it runs or reading today again", async () => {
    let todayReads = 0;
    let saidRunning = false;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
      http.get("/api/v1/fetches/latest", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
      http.get("/api/v1/fetches/f-1", () => {
        saidRunning ||= screen.queryByText("Fetching the latest activities.") !== null;
        return HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED }));
      }),
    );

    openDaily();

    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    expect(saidRunning).toBe(false);
    expect(todayReads).toBe(1);
  });

  it("reads today again when a fetch found running ends before its first read", async () => {
    let todayReads = 0;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(fetchJob({ status: "running" }))),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();

    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(1);
    });
  });

  it("drops the failed read of the last fetch once a new fetch is asked for", async () => {
    const busy: Problem = { kind: "busy", detail: "The server is busy." };
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(busy, { status: 503 })),
      http.post("/api/v1/fetches", () => HttpResponse.json(fetchJob(), { status: 202 })),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    expect(screen.queryByText(busy.detail)).toBeNull();
  });

  it("still says the fetch runs while its job cannot be read for a passing reason", async () => {
    const away: Problem = { kind: "unavailable", detail: "A service is away." };
    apiServer.use(
      http.post("/api/v1/fetches", () => HttpResponse.json(fetchJob(), { status: 202 })),
      http.get("/api/v1/fetches/f-1", () => HttpResponse.json(away, { status: 503 })),
    );

    openDaily();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText("Fetching the latest activities.")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 300));
    expect(screen.getByText("Fetching the latest activities.")).toBeInTheDocument();
    expect(await fetchButton()).toBeDisabled();
  });

  it("says nothing when no fetch was ever asked for", async () => {
    openDaily();

    expect(await fetchButton()).toBeEnabled();
    expect(screen.queryByText(/Fetched/)).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
