/**
 * Tests of removing an activity from the activities table and undoing it, against a
 * simulated API answering with the contract's records.
 */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { problem, wordsOf } from "../test/problems";
import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { UNDO_MS } from "./ActivityRemoval";
import { activityPage, listedActivity, ratedEffort } from "../test/records";

/** The trash button of the indoor ride. */
const REMOVE = /^Remove Indoor ride, /;

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Serve the ride until it is removed, and again once it is brought back.
 *
 * @returns What the simulated API was asked.
 */
function serveRemovableRide(): { removals: number; restores: number } {
  const asked = { removals: 0, restores: 0 };
  let isListed = true;
  apiServer.use(
    http.get("/api/v1/activities", () =>
      HttpResponse.json(activityPage(isListed ? [listedActivity()] : [])),
    ),
    http.post("/api/v1/activities/1/removal", () => {
      asked.removals += 1;
      isListed = false;
      return HttpResponse.json({
        activity_id: "1",
        removed_facts: [ratedEffort(5).fact],
        removed_now: true,
      });
    }),
    http.post("/api/v1/activities/1/restore", () => {
      asked.restores += 1;
      isListed = true;
      return HttpResponse.json({ activity_id: "1", restored_facts: [ratedEffort(5).fact] });
    }),
  );
  return asked;
}

describe("ActivityRemoval", () => {
  it("removes an activity from the table and says so, with Undo", async () => {
    const asked = serveRemovableRide();

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: REMOVE }));

    const status = await screen.findByRole("status");
    expect(status).toHaveTextContent(/Removed Indoor ride, .*, with the effort given to it\./);
    expect(within(status).getByRole("button", { name: "Undo" })).toBeEnabled();
    await waitFor(() => {
      expect(screen.queryByRole("table", { name: "Activities" })).toBeNull();
    });
    expect(asked.removals).toBe(1);
  });

  it("brings the activity back on Undo, and stops offering it", async () => {
    const asked = serveRemovableRide();

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: REMOVE }));
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: REMOVE })).toBeNull();
    });
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));

    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
    });
    expect(await screen.findByRole("button", { name: REMOVE })).toBeInTheDocument();
    expect(asked.restores).toBe(1);
  });

  it("says why an activity could not be removed, and keeps it listed", async () => {
    const gone: Problem = problem("not_found", "activity_unknown");
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/activities/1/removal", () => HttpResponse.json(gone, { status: 404 })),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: REMOVE }));

    expect(await screen.findByText(wordsOf(gone))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: REMOVE })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  });

  it("says only the activity left when no effort was given to it", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/activities/1/removal", () =>
        HttpResponse.json({ activity_id: "1", removed_facts: [], removed_now: true }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: REMOVE }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      /^Removed Indoor ride, [^,]*\.Undo$/,
    );
  });

  it("stops offering Undo once its time has passed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      serveRemovableRide();

      openDaily();
      fireEvent.click(await screen.findByRole("button", { name: REMOVE }));
      expect(await screen.findByRole("button", { name: "Undo" })).toBeInTheDocument();
      act(() => {
        vi.advanceTimersByTime(UNDO_MS);
      });

      expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps the other activities from being removed while an Undo is on its way", async () => {
    let release: () => void = () => undefined;
    const answered = new Promise<void>((resolve) => {
      release = resolve;
    });
    let isRideListed = true;
    const run = listedActivity({ activity_id: "2", name: "Easy run", sport: "running" });
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage(isRideListed ? [listedActivity(), run] : [run])),
      ),
      http.post("/api/v1/activities/1/removal", () => {
        isRideListed = false;
        return HttpResponse.json({ activity_id: "1", removed_facts: [], removed_now: true });
      }),
      http.post("/api/v1/activities/1/restore", async () => {
        await answered;
        return HttpResponse.json({ activity_id: "1", restored_facts: [] });
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: REMOVE }));
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: REMOVE })).toBeNull();
    });
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Remove Easy run, / })).toBeDisabled();
    });
    release();
  });
});
