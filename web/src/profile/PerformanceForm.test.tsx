/**
 * Tests of the Performance section against a simulated API answering with the contract's
 * records: each reference shown with its date, the section saved and read again, a
 * reference removed, and references refused.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { problem } from "../test/problems";
import { App } from "../App";
import { athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";

/** The threshold power the athlete saves. */
const NEW_THRESHOLD_POWER_W = 250;

/** The day the athlete tested it. */
const TESTED_ON = "2026-12-03";

/**
 * Open the profile page, then the form of the Performance section.
 *
 * @returns The form.
 */
async function openPerformanceForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Performance" }));
  return screen.getByRole("form", { name: "Performance" });
}

describe("PerformanceForm", () => {
  it("shows each reference with the day it was tested, and the coefficient set", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    window.history.pushState({}, "", "/profile");
    render(<App retryDelayMs={0} />);

    const performance = await screen.findByRole("region", { name: "Performance" });

    expect(await within(performance).findByText("190 bpm")).toBeVisible();
    expect(within(performance).getAllByText(", tested Monday 12 October")).toHaveLength(2);
    expect(within(performance).getByText(", tested Sunday 1 November")).toBeVisible();
    expect(within(performance).getByText(", tested Monday 2 November")).toBeVisible();
    expect(within(performance).getByText(", tested Sunday 20 September")).toBeVisible();
    expect(within(performance).getByText("male set")).toBeVisible();
  });

  it("saves every reference with its day and shows the profile read again", async () => {
    let saved: unknown = null;
    let profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(profile)),
      http.put("/api/v1/profile/performance", async ({ request }) => {
        saved = await request.json();
        profile = athleteProfile({
          performance: {
            ...profile.performance,
            threshold_power_w: NEW_THRESHOLD_POWER_W,
            threshold_power_tested_on: TESTED_ON,
          },
        });
        return HttpResponse.json(profile);
      }),
    );
    const form = await openPerformanceForm();

    fireEvent.change(within(form).getByLabelText("Threshold power (W)"), {
      target: { value: String(NEW_THRESHOLD_POWER_W) },
    });
    fireEvent.change(within(form).getByLabelText("Threshold power tested on"), {
      target: { value: TESTED_ON },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    const performance = await screen.findByRole("region", { name: "Performance" });
    expect(await within(performance).findByText("250 W")).toBeVisible();
    expect(within(performance).getByText(", tested Thursday 3 December")).toBeVisible();
    expect(saved).toEqual({
      max_heart_rate: { bpm: 190, tested_on: "2026-10-12" },
      resting_heart_rate: { bpm: 50, tested_on: "2026-11-01" },
      lactate_threshold_heart_rate: { bpm: 170, tested_on: "2026-10-12" },
      coefficient_set: "male",
      threshold_power: { watts: NEW_THRESHOLD_POWER_W, tested_on: TESTED_ON },
      maximal_aerobic_speed: { kmh: 16, tested_on: "2026-09-20" },
    });
  });

  it("removes a reference left empty", async () => {
    let saved: Record<string, unknown> = {};
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/performance", async ({ request }) => {
        saved = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json(athleteProfile());
      }),
    );
    const form = await openPerformanceForm();

    fireEvent.change(within(form).getByLabelText("Lactate threshold heart rate (bpm)"), {
      target: { value: "" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("button", { name: "Edit Performance" })).toBeVisible();
    expect(saved.lactate_threshold_heart_rate).toBeNull();
  });

  it("keeps the form open and says why the heart rates are refused", async () => {
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/performance", () =>
        HttpResponse.json(
          problem(
            "invalid",
            "request_invalid",
            {},
            "body: Value error, resting_heart_rate must be below max_heart_rate",
          ),
          { status: 422 },
        ),
      ),
    );
    const form = await openPerformanceForm();

    fireEvent.change(within(form).getByLabelText("Resting heart rate (bpm)"), {
      target: { value: "195" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await within(form).findByRole("alert")).toHaveTextContent("resting_heart_rate");
    expect(screen.getByRole("form", { name: "Performance" })).toBeVisible();
  });

  it("cannot save a reference without its day", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    const form = await openPerformanceForm();

    fireEvent.change(within(form).getByLabelText("Threshold power tested on"), {
      target: { value: "" },
    });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("keeps the recorded day of a reference instead of today, and asks for a missing one", async () => {
    const profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json(
          athleteProfile({
            performance: {
              ...profile.performance,
              max_heart_rate_tested_on: null,
              threshold_power_tested_on: "2026-11-02",
            },
          }),
        ),
      ),
    );
    const form = await openPerformanceForm();

    expect(within(form).getByLabelText("Threshold power tested on")).toHaveValue("2026-11-02");
    expect(within(form).getByLabelText("Maximal heart rate tested on")).toHaveValue("");
    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("cannot save heart rates without their coefficient set", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    const form = await openPerformanceForm();

    fireEvent.change(within(form).getByLabelText("Heart rate impulse coefficients"), {
      target: { value: "" },
    });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(/saved together/)).toBeVisible();
  });
});
