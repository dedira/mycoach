/**
 * Tests of the Goals section against a simulated API answering with the contract's records:
 * a race added and saved with the others, a race removed, a race refused, and the season
 * left without an A race.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { problem } from "../test/problems";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";

/** The race the athlete adds. */
const ADDED = {
  name: "Invented test trail",
  sport: "trail_running",
  date: "2027-03-14",
  start: null,
  distance_km: 25,
  climb_m: 800,
  priority: "B",
} as const;

/**
 * Open the profile page, then the form of the Goals section.
 *
 * @returns The form.
 */
async function openGoalsForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Goals" }));
  return screen.getByRole("form", { name: "Goals" });
}

/**
 * Type a field of a race.
 *
 * @param race - The race's fields.
 * @param label - The field's label.
 * @param value - What is typed.
 */
function type(race: HTMLElement, label: string, value: string): void {
  fireEvent.change(within(race).getByLabelText(label), { target: { value } });
}

describe("GoalsForm", () => {
  it("adds a race, saves every race and shows the profile read again", async () => {
    let saved: unknown = null;
    let profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(profile)),
      http.put("/api/v1/profile/goals", async ({ request }) => {
        saved = await request.json();
        profile = athleteProfile({
          goals: { ...profile.goals, races: [ADDED, ...profile.goals.races] },
        });
        return HttpResponse.json(profile);
      }),
    );
    const form = await openGoalsForm();

    fireEvent.click(within(form).getByRole("button", { name: "Add a race" }));
    const race = within(form).getByRole("group", { name: "Race 2" });
    type(race, "Name", ADDED.name);
    type(race, "Date", ADDED.date);
    type(race, "Distance (km)", String(ADDED.distance_km));
    type(race, "Climb (m)", String(ADDED.climb_m));
    type(race, "Priority", ADDED.priority);
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    const goals = await screen.findByRole("region", { name: "Goals" });
    expect(await within(goals).findByText(ADDED.name)).toBeVisible();
    expect(saved).toEqual({ races: [profile.goals.races[1], ADDED] });
  });

  it("removes a race, the last A race included, and says the season has none", async () => {
    let saved: unknown = null;
    let profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(profile)),
      http.put("/api/v1/profile/goals", async ({ request }) => {
        saved = await request.json();
        profile = athleteProfile({ goals: { ...profile.goals, races: [], has_a_race: false } });
        return HttpResponse.json(profile);
      }),
    );
    const form = await openGoalsForm();

    fireEvent.click(within(form).getByRole("button", { name: "Remove Race 1" }));
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    const goals = await screen.findByRole("region", { name: "Goals" });
    expect(await within(goals).findByText(/No A race/)).toBeVisible();
    expect(saved).toEqual({ races: [] });
  });

  it("says the season has no A race when the API says so, whatever the priorities", async () => {
    const profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json(athleteProfile({ goals: { ...profile.goals, has_a_race: false } })),
      ),
    );
    window.history.pushState({}, "", "/profile");
    render(<App retryDelayMs={0} />);

    const goals = await screen.findByRole("region", { name: "Goals" });
    expect(await within(goals).findByText(/No A race/)).toBeVisible();
  });

  it("says nothing of the A race when the API says the season has one", async () => {
    const profile = athleteProfile();
    const races = profile.goals.races.map((race) => ({ ...race, priority: "B" as const }));
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json(athleteProfile({ goals: { ...profile.goals, races, has_a_race: true } })),
      ),
    );
    window.history.pushState({}, "", "/profile");
    render(<App retryDelayMs={0} />);

    const goals = await screen.findByRole("region", { name: "Goals" });
    expect(await within(goals).findByText(races[0]?.name ?? "")).toBeVisible();
    expect(within(goals).queryByText(/No A race/)).toBeNull();
  });

  it("cannot save a race without its distance, and says what it needs", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    const form = await openGoalsForm();

    type(within(form).getByRole("group", { name: "Race 1" }), "Distance (km)", "");

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(/a distance above zero/)).toBeVisible();
  });

  it("keeps the form open and names the race refused", async () => {
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/goals", () =>
        HttpResponse.json(
          problem(
            "invalid",
            "request_invalid",
            {},
            "races.0.date: a new race cannot be before today",
          ),
          { status: 422 },
        ),
      ),
    );
    const form = await openGoalsForm();

    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await within(form).findByRole("alert")).toHaveTextContent("races.0.date");
    expect(screen.getByRole("form", { name: "Goals" })).toBeVisible();
  });
});
