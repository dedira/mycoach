/**
 * Tests of the Profile section against a simulated API answering with the contract's
 * records: each sport shown with its role, the running volume shown, the roles saved, and a
 * goal sport without a level refused.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";

/**
 * Open the profile page, then the form of the Profile section.
 *
 * @returns The form.
 */
async function openSportsForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Profile" }));
  return screen.getByRole("form", { name: "Profile" });
}

describe("SportsForm", () => {
  it("shows each sport with its role, and the usual running volume", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    window.history.pushState({}, "", "/profile");
    render(<App retryDelayMs={0} />);

    const section = await screen.findByRole("region", { name: "Profile" });

    expect(await within(section).findByText(": goal sport, intermediate")).toBeVisible();
    expect(within(section).getByText(": cross-training")).toBeVisible();
    expect(within(section).getByText(/24\.5 km a week/)).toBeVisible();
  });

  it("saves each sport said, a sport left unsaid out", async () => {
    let saved: unknown = null;
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/sports", async ({ request }) => {
        saved = await request.json();
        return HttpResponse.json(athleteProfile());
      }),
    );
    const form = await openSportsForm();

    fireEvent.change(within(form).getByLabelText("Role of Road cycling"), {
      target: { value: "" },
    });
    fireEvent.change(within(form).getByLabelText("Role of Strength"), {
      target: { value: "cross_training" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("button", { name: "Edit Profile" })).toBeVisible();
    expect(saved).toEqual({
      sports: [
        { sport: "trail_running", role: "goal", level: "intermediate" },
        { sport: "water_polo", role: "fixed_commitment", level: null },
        { sport: "strength", role: "cross_training", level: null },
      ],
    });
  });

  it("cannot save a goal sport without its level", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    const form = await openSportsForm();

    fireEvent.change(within(form).getByLabelText("Role of Running"), {
      target: { value: "goal" },
    });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText("Each goal sport needs a level.")).toBeVisible();
  });
});
