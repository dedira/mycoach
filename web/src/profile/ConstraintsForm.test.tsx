/**
 * Tests of the Constraints and availability section against a simulated API answering
 * with the contract's records: the section saved whole after a practice is moved and a
 * day shortened, a skipped date added, a dated commitment added, a commitment refused, and
 * the section's contradictions said before saving.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { problem } from "../test/problems";
import { App } from "../App";
import { athleteConstraints, athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";
import { CONSTRAINTS_FORM_MESSAGES } from "./messages";

/** How the form says each disagreement, in English. */
const { longRunAndRest, skippedOffItsDays, timeWithoutParts } = CONSTRAINTS_FORM_MESSAGES.en;

/**
 * Open the profile page, then the form of the Constraints and availability section.
 *
 * @returns The form.
 */
async function openConstraintsForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Constraints and availability" }));
  return screen.getByRole("form", { name: "Constraints and availability" });
}

/**
 * Answer the profile, and keep the section saved.
 *
 * @returns Holder of the last section saved.
 */
function savedSection(): { body: unknown } {
  const saved: { body: unknown } = { body: null };
  apiServer.use(
    http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
    http.put("/api/v1/profile/constraints", async ({ request }) => {
      saved.body = await request.json();
      return HttpResponse.json(athleteProfile());
    }),
  );
  return saved;
}

describe("ConstraintsForm", () => {
  it("saves the whole section, a practice moved and a day shortened", async () => {
    const saved = savedSection();
    const form = await openConstraintsForm();

    const practice = within(form).getByRole("group", { name: "Weekly commitment 1" });
    const days = within(practice).getByRole("group", { name: "Days" });
    fireEvent.click(within(days).getByLabelText("Thursday"));
    fireEvent.click(within(days).getByLabelText("Friday"));
    fireEvent.change(within(form).getByLabelText("Wednesday (min)"), {
      target: { value: "45" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(
      await screen.findByRole("button", { name: "Edit Constraints and availability" }),
    ).toBeVisible();
    const recorded = athleteConstraints();
    expect(saved.body).toEqual({
      weekly_commitments: [{ ...recorded.weekly_commitments[0], weekdays: ["tuesday", "friday"] }],
      dated_commitments: [],
      availability: {
        ...recorded.availability,
        wednesday: { ...recorded.availability.wednesday, minutes: 45 },
      },
      facilities: recorded.facilities,
      preferences: recorded.preferences,
    });
  });

  it("adds a skipped date and a dated commitment", async () => {
    const saved = savedSection();
    const form = await openConstraintsForm();

    const practice = within(form).getByRole("group", { name: "Weekly commitment 1" });
    fireEvent.click(within(practice).getByRole("button", { name: "Add a skipped date" }));
    fireEvent.change(within(practice).getByLabelText("Skipped date 1"), {
      target: { value: "2027-02-16" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Add a dated commitment" }));
    const match = within(form).getByRole("group", { name: "Dated commitment 1" });
    fireEvent.change(within(match).getByLabelText("Name"), { target: { value: "Cup match" } });
    fireEvent.change(within(match).getByLabelText("Kind"), { target: { value: "match" } });
    fireEvent.change(within(match).getByLabelText("Date"), { target: { value: "2027-02-20" } });
    fireEvent.change(within(match).getByLabelText("Duration (min)"), {
      target: { value: "60" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(
      await screen.findByRole("button", { name: "Edit Constraints and availability" }),
    ).toBeVisible();
    expect(saved.body).toMatchObject({
      weekly_commitments: [{ skipped_dates: ["2027-02-16"] }],
      dated_commitments: [
        {
          name: "Cup match",
          kind: "match",
          sport: "water_polo",
          date: "2027-02-20",
          start: null,
          duration_minutes: 60,
          intensity: null,
        },
      ],
    });
  });

  it("cannot save a commitment that lasts no time, and says what it needs", async () => {
    savedSection();
    const form = await openConstraintsForm();

    fireEvent.change(
      within(within(form).getByRole("group", { name: "Weekly commitment 1" })).getByLabelText(
        "Duration (min)",
      ),
      { target: { value: "0" } },
    );

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(/a duration above zero/)).toBeVisible();
  });

  it("cannot save a day with zero minutes and a part of the day, and says why", async () => {
    savedSection();
    const form = await openConstraintsForm();

    fireEvent.change(within(form).getByLabelText("Sunday (min)"), { target: { value: "0" } });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(timeWithoutParts)).toBeVisible();
  });

  it("cannot save a day with minutes and no part of the day, and says why", async () => {
    savedSection();
    const form = await openConstraintsForm();

    fireEvent.change(within(form).getByLabelText("Saturday (min)"), { target: { value: "30" } });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(timeWithoutParts)).toBeVisible();
  });

  it("cannot save a skipped date off the commitment's weekdays, and says why", async () => {
    savedSection();
    const form = await openConstraintsForm();

    const practice = within(form).getByRole("group", { name: "Weekly commitment 1" });
    fireEvent.click(within(practice).getByRole("button", { name: "Add a skipped date" }));
    fireEvent.change(within(practice).getByLabelText("Skipped date 1"), {
      target: { value: "2027-02-17" },
    });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(skippedOffItsDays)).toBeVisible();
  });

  it("cannot save a day both for the long run and for rest, and says why", async () => {
    savedSection();
    const form = await openConstraintsForm();

    const rest = within(form).getByRole("group", { name: "Rest on" });
    fireEvent.click(within(rest).getByLabelText("Sunday"));

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText(longRunAndRest)).toBeVisible();
  });

  it("keeps the form open and says why the section is refused", async () => {
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/constraints", () =>
        HttpResponse.json(
          problem("invalid", "request_invalid", {}, "body.preferences: a day cannot be both"),
          { status: 422 },
        ),
      ),
    );
    const form = await openConstraintsForm();

    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await within(form).findByRole("alert")).toHaveTextContent("preferences");
  });
});
