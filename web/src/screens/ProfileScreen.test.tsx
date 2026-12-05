/**
 * Tests of the profile page against a simulated API answering with the contract's
 * records: every section in order, a missing value, and a file that cannot be read.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { apiServer } from "../test/setup";
import { athleteProfile } from "../test/records";

/** The sections of the page, in the order it shows them. */
const SECTIONS = [
  "Profile",
  "Morphology",
  "Performance",
  "Training zones",
  "Goals",
  "Constraints and availability",
  "Health",
  "Interaction preferences",
];

/**
 * Open the app on the profile page.
 */
function openProfile(): void {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
}

describe("ProfileScreen", () => {
  it("opens from the header and shows every section in order", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    window.history.pushState({}, "", "/missing-page");
    render(<App retryDelayMs={0} />);

    fireEvent.click(screen.getByRole("link", { name: "Profile" }));

    expect(await screen.findByRole("region", { name: "Performance" })).toBeVisible();
    expect(
      screen.getAllByRole("region").map((region) => region.getAttribute("aria-labelledby")),
    ).toEqual(SECTIONS.map((title) => `profile-${title.toLowerCase().replaceAll(" ", "-")}`));
    const performance = screen.getByRole("region", { name: "Performance" });
    expect(within(performance).getByText("50 bpm")).toBeVisible();
    expect(within(performance).getByText("230 W")).toBeVisible();
    expect(within(performance).getByText("16.0 km/h")).toBeVisible();
    expect(
      within(screen.getByRole("region", { name: "Goals" })).getByText("Invented spring trail"),
    ).toBeVisible();
    expect(
      within(screen.getByRole("region", { name: "Constraints and availability" })).getByText(
        /^Club practice: Water-polo practice, every Tuesday, Thursday at 20:00, 90 min$/,
      ),
    ).toBeVisible();
    expect(
      within(screen.getByRole("region", { name: "Interaction preferences" })).getByText(
        "Nothing the coach reads is recorded here yet.",
      ),
    ).toBeVisible();
  });

  it("says a missing value is missing and what it is used for, with no value in its place", async () => {
    const profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json({
          ...profile,
          performance: {
            ...profile.performance,
            resting_heart_rate_bpm: null,
            missing: [{ value: "resting_heart_rate", used_for: "Places a heart rate." }],
          },
        }),
      ),
    );

    openProfile();

    const performance = await screen.findByRole("region", { name: "Performance" });
    expect(within(performance).getByText("Resting heart rate: missing.")).toBeVisible();
    expect(within(performance).getByText("Places a heart rate.")).toBeVisible();
    expect(within(performance).queryByText("50 bpm")).toBeNull();
    expect(within(performance).getByText("190 bpm")).toBeVisible();
  });

  it("names a file that cannot be read in its section, and the others still show", async () => {
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json(
          athleteProfile({
            goals: {
              races: [],
              missing: [],
              unreadable_values: [],
              unreadable_files: ["races.json"],
            },
          }),
        ),
      ),
    );

    openProfile();

    const goals = await screen.findByRole("region", { name: "Goals" });
    expect(within(goals).getByText("Could not read races.json: check the file.")).toBeVisible();
    expect(
      within(screen.getByRole("region", { name: "Performance" })).getByText("230 W"),
    ).toBeVisible();
  });

  it("says a value written in a form the coach cannot use is not readable, alone", async () => {
    const profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json({
          ...profile,
          morphology: { ...profile.morphology, weight_kg: null, unreadable_values: ["weight"] },
        }),
      ),
    );

    openProfile();

    const morphology = await screen.findByRole("region", { name: "Morphology" });
    expect(
      within(morphology).getByText("Weight: not readable, check how it is written."),
    ).toBeVisible();
    expect(within(morphology).queryByText("70 kg")).toBeNull();
  });

  it("lists each zone with its name and its ranges in bpm, km/h, pace and watts", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));

    openProfile();

    const zones = await screen.findByRole("table", { name: "Training zones" });
    const threshold = within(zones).getByRole("row", { name: /^4 Threshold/ });
    for (const range of [
      "168 to 180 bpm",
      "12.6 to 14.9 km/h",
      "4:02 to 4:45 /km",
      "207 to 242 W",
    ]) {
      expect(within(threshold).getByText(range)).toBeVisible();
    }
    const recovery = within(zones).getByRole("row", { name: /^1 Recovery/ });
    expect(within(recovery).getByText("up to 9.0 km/h")).toBeVisible();
    expect(within(recovery).getByText("slower than 6:42 /km")).toBeVisible();
    const anaerobic = within(zones).getByRole("row", { name: /^6 Anaerobic/ });
    expect(within(anaerobic).getByText("above 276 W")).toBeVisible();
    expect(within(anaerobic).getByText("faster than 3:34 /km")).toBeVisible();
  });

  it("says what a system without its reference needs, and shows the other ranges", async () => {
    const profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json({
          ...profile,
          training_zones: {
            zones: profile.training_zones.zones.map((zone) => ({
              ...zone,
              speed_kmh: null,
              pace: null,
            })),
            missing: [{ ranges: "speed", needs: ["maximal_aerobic_speed"] }],
          },
        }),
      ),
    );

    openProfile();

    const section = await screen.findByRole("region", { name: "Training zones" });
    expect(
      within(section).getByText("Maximal aerobic speed (VMA).", { exact: false }),
    ).toBeVisible();
    expect(
      within(section).getByText("Speed and pace ranges need:", { exact: false }),
    ).toBeVisible();
    const threshold = within(section).getByRole("row", { name: /^4 Threshold/ });
    expect(within(threshold).getAllByText("missing")).toHaveLength(2);
    expect(within(threshold).getByText("207 to 242 W")).toBeVisible();
  });
});
