/**
 * Tests of the version line of the week strip and the button restoring the previous
 * version, against a simulated API answering with the contract's records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { problem, wordsOf } from "../test/problems";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { apiServer } from "../test/setup";
import { plannedSession, plannedWeek, restoredWeek, weekAtVersion } from "../test/records";

/** The button restoring the previous version. */
const RESTORE = "Restore previous version";

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("RestorePrevious", () => {
  it("says which version is the plan and who made it, without a restore for the first", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => HttpResponse.json(plannedWeek([plannedSession()]))),
    );

    openDaily();

    expect(await screen.findByText("Version 1, by the coach")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: RESTORE })).toBeNull();
  });

  it("restores the previous version and reads the week again, the athlete its author", async () => {
    let restored = false;
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(restored ? weekAtVersion(3, "athlete") : weekAtVersion(2, "coach")),
      ),
      http.post("/api/v1/weeks/current/restore", async ({ request }) => {
        restored = true;
        expect(await request.json()).toEqual({ replaces: 2 });
        return HttpResponse.json(restoredWeek());
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: RESTORE }));

    expect(await screen.findByText("Version 1 is the plan again.")).toBeInTheDocument();
    expect(await screen.findByText("Version 3, by you")).toBeInTheDocument();
  });

  it("keeps the button disabled after a restore until the new version is shown", async () => {
    let restored = false;
    let release: () => void = () => undefined;
    const isReleased = new Promise<void>((resolve) => {
      release = resolve;
    });
    apiServer.use(
      http.get("/api/v1/weeks/:week", async () => {
        if (!restored) {
          return HttpResponse.json(weekAtVersion(2, "coach"));
        }
        await isReleased;
        return HttpResponse.json(weekAtVersion(3, "athlete"));
      }),
      http.post("/api/v1/weeks/current/restore", () => {
        restored = true;
        return HttpResponse.json(restoredWeek());
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: RESTORE }));

    try {
      expect(await screen.findByText("Version 1 is the plan again.")).toBeInTheDocument();
      expect(screen.getByText("Version 2, by the coach")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: RESTORE })).toBeDisabled();
    } finally {
      release();
    }
    expect(await screen.findByText("Version 3, by you")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: RESTORE })).toBeEnabled();
  });

  it("says why the previous version stays aside when it breaks a rule now", async () => {
    const subject = "<b>Long run</b>";
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => HttpResponse.json(weekAtVersion(2, "coach"))),
      http.post("/api/v1/weeks/current/restore", () => HttpResponse.json(restoredWeek([subject]))),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: RESTORE }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(
      `the time you have to train for ${subject} on Thursday 26 November`,
    );
    expect(alert).not.toHaveTextContent("60 min");
    expect(alert.querySelector("b")).toBeNull();
    await waitFor(() => {
      expect(screen.getByText("Version 2, by the coach")).toBeInTheDocument();
    });
  });

  it("says why a restore is refused when the plan changed meanwhile", async () => {
    const changed = problem("conflict", "version_changed");
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => HttpResponse.json(weekAtVersion(2, "coach"))),
      http.post("/api/v1/weeks/current/restore", () => HttpResponse.json(changed, { status: 409 })),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: RESTORE }));

    expect(await screen.findByText(wordsOf(changed))).toBeInTheDocument();
  });
});
