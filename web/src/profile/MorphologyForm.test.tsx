/**
 * Tests of editing the Morphology section against a simulated API answering with the
 * contract's records: the weight saved and read again, and a weight refused.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { problem } from "../test/problems";
import { App } from "../App";
import { athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";

/** The weight the athlete saves. */
const NEW_WEIGHT_KG = 71;

/**
 * Open the profile page, then the form of the Morphology section.
 *
 * @returns The form.
 */
async function openMorphologyForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Morphology" }));
  return screen.getByRole("form", { name: "Morphology" });
}

describe("MorphologyForm", () => {
  it("saves the weight and shows it read again, with the day it was set", async () => {
    let saved: unknown = null;
    let profile = athleteProfile();
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(profile)),
      http.put("/api/v1/profile/morphology", async ({ request }) => {
        saved = await request.json();
        profile = athleteProfile({
          morphology: {
            ...profile.morphology,
            weight_kg: NEW_WEIGHT_KG,
            weight_set_on: "2026-12-04",
          },
        });
        return HttpResponse.json(profile);
      }),
    );
    const form = await openMorphologyForm();

    fireEvent.change(within(form).getByLabelText("Weight (kg)"), {
      target: { value: String(NEW_WEIGHT_KG) },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    const morphology = await screen.findByRole("region", { name: "Morphology" });
    expect(await within(morphology).findByText("71.0 kg")).toBeVisible();
    expect(within(morphology).getByText("Friday 4 December")).toBeVisible();
    expect(saved).toEqual({ weight_kg: NEW_WEIGHT_KG });
    expect(screen.queryByRole("form", { name: "Morphology" })).toBeNull();
  });

  it("keeps the form open and says why a weight is refused", async () => {
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/morphology", () =>
        HttpResponse.json(
          problem(
            "invalid",
            "request_invalid",
            {},
            "body.weight_kg: Input should be greater than or equal to 30",
          ),
          { status: 422 },
        ),
      ),
    );
    const form = await openMorphologyForm();

    fireEvent.change(within(form).getByLabelText("Weight (kg)"), { target: { value: "0" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await within(form).findByRole("alert")).toHaveTextContent("weight_kg");
    expect(screen.getByRole("form", { name: "Morphology" })).toBeVisible();
  });

  it("closes without saving on Cancel", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    const form = await openMorphologyForm();

    fireEvent.click(within(form).getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("form", { name: "Morphology" })).toBeNull();
    expect(screen.getByRole("button", { name: "Edit Morphology" })).toBeVisible();
  });
});
