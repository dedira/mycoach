/**
 * Tests of the check-ins on painful body areas at the top of today, against a simulated
 * API answering with the contract's records.
 */
import { render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { apiServer } from "../test/setup";
import { dueToday } from "../test/records";

/**
 * Open the app on the daily view, with the check-ins the API gives.
 *
 * @param painCheckIns - The painful areas due today.
 */
function openDailyWith(painCheckIns: Parameters<typeof dueToday>[2]): void {
  apiServer.use(
    http.get("/api/v1/today", () => HttpResponse.json(dueToday({}, null, painCheckIns))),
  );
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("PainCheckIns", () => {
  it("asks how each painful area feels, since its last episode, and where to say it eased", async () => {
    openDailyWith([{ area: "achilles_tendon", since: "2026-11-25" }]);

    const checkIns = await screen.findByRole("region", { name: "Pain check-ins" });
    const line = within(checkIns).getByRole("status");
    expect(line).toHaveTextContent(
      "Check-in on your Achilles tendon, said painful, last episode Wednesday 25 November: how does it feel today?",
    );
    expect(line).toHaveTextContent(
      "Pain at rest, at night or getting worse calls for a health professional",
    );
    expect(within(line).getByRole("link", { name: "Health section" })).toHaveAttribute(
      "href",
      "/profile",
    );
  });

  it("says when the last episode was not given", async () => {
    openDailyWith([{ area: "knee", since: null }]);

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Check-in on your Knee, said painful, its last episode not given:",
    );
  });

  it("shows nothing when no check-in is due", async () => {
    openDailyWith([]);

    await screen.findByText(/This week has no plan yet/);
    expect(screen.queryByRole("region", { name: "Pain check-ins" })).not.toBeInTheDocument();
  });
});
