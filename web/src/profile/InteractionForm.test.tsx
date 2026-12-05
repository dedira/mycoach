/**
 * Tests of the Interaction preferences section against a simulated API answering with the
 * contract's records: the preferences shown, a change saved, and a preference left unsaid
 * refused.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";

/** Name of the section on the page. */
const SECTION = "Interaction preferences";

/**
 * Open the profile page, then the form of the section.
 *
 * @returns The form.
 */
async function openInteractionForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: `Edit ${SECTION}` }));
  return screen.getByRole("form", { name: SECTION });
}

describe("InteractionForm", () => {
  it("shows the answer length and when the reasons are given", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    window.history.pushState({}, "", "/profile");
    render(<App retryDelayMs={0} />);

    const section = await screen.findByRole("region", { name: SECTION });

    expect(await within(section).findByText("short")).toBeVisible();
    expect(within(section).getByText("always given")).toBeVisible();
  });

  it("saves the preferences chosen", async () => {
    let saved: unknown = null;
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/interaction", async ({ request }) => {
        saved = await request.json();
        return HttpResponse.json(athleteProfile());
      }),
    );
    const form = await openInteractionForm();

    fireEvent.change(within(form).getByLabelText("Answer length"), {
      target: { value: "detailed" },
    });
    fireEvent.change(within(form).getByLabelText("Reasons"), { target: { value: "on_demand" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("button", { name: `Edit ${SECTION}` })).toBeVisible();
    expect(saved).toEqual({ answer_length: "detailed", rationale: "on_demand" });
  });

  it("cannot save a preference left unsaid", async () => {
    const profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () =>
        HttpResponse.json({
          ...profile,
          interaction: { ...profile.interaction, preferences: null },
        }),
      ),
    );
    const form = await openInteractionForm();

    fireEvent.change(within(form).getByLabelText("Answer length"), { target: { value: "short" } });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(
      within(form).getByText("Choose an answer length and when the reasons are given."),
    ).toBeVisible();
  });
});
