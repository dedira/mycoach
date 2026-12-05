/**
 * Tests of the Health section against a simulated API answering with the contract's
 * records: each area shown with its history and status, an area added and saved, and an
 * area without its history refused.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { problem } from "../test/problems";
import { App } from "../App";
import { athleteProfile } from "../test/records";
import { apiServer } from "../test/setup";

/**
 * Open the profile page, then the form of the Health section.
 *
 * @returns The form.
 */
async function openHealthForm(): Promise<HTMLElement> {
  window.history.pushState({}, "", "/profile");
  render(<App retryDelayMs={0} />);
  fireEvent.click(await screen.findByRole("button", { name: "Edit Health" }));
  return screen.getByRole("form", { name: "Health" });
}

describe("HealthForm", () => {
  it("shows each area with its history, status and last episode", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    window.history.pushState({}, "", "/profile");
    render(<App retryDelayMs={0} />);

    const section = await screen.findByRole("region", { name: "Health" });

    expect(
      await within(section).findByText(/^: recurrent sprains, now fine, last episode/),
    ).toBeVisible();
    expect(within(section).getByText("Ankle")).toBeVisible();
  });

  it("saves an area added, with its last episode left unsaid", async () => {
    let saved: unknown = null;
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/health", async ({ request }) => {
        saved = await request.json();
        return HttpResponse.json(athleteProfile());
      }),
    );
    const form = await openHealthForm();

    fireEvent.click(within(form).getByRole("button", { name: "Add a body area" }));
    const added = within(form).getByRole("group", { name: "Body area 2" });
    fireEvent.change(within(added).getByLabelText("Area"), { target: { value: "knee" } });
    fireEvent.change(within(added).getByLabelText("History"), {
      target: { value: "tendinitis in 2025" },
    });
    fireEvent.change(within(added).getByLabelText("Status"), { target: { value: "to_watch" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("button", { name: "Edit Health" })).toBeVisible();
    expect(saved).toEqual({
      areas: [
        { area: "ankle", history: "recurrent sprains", status: "fine", last_episode: "2026-09-14" },
        { area: "knee", history: "tendinitis in 2025", status: "to_watch", last_episode: null },
      ],
    });
  });

  it("cannot save an area without its history, nor an area twice", async () => {
    apiServer.use(http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())));
    const form = await openHealthForm();

    fireEvent.click(within(form).getByRole("button", { name: "Add a body area" }));

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText("Each body area needs its history.")).toBeVisible();

    const added = within(form).getByRole("group", { name: "Body area 2" });
    fireEvent.change(within(added).getByLabelText("History"), { target: { value: "sprain" } });
    fireEvent.change(within(added).getByLabelText("Area"), { target: { value: "ankle" } });

    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    expect(within(form).getByText("Each body area is listed once.")).toBeVisible();
  });

  it("keeps the form open and names the area refused", async () => {
    apiServer.use(
      http.get("/api/v1/profile", () => HttpResponse.json(athleteProfile())),
      http.put("/api/v1/profile/health", () =>
        HttpResponse.json(
          problem(
            "invalid",
            "request_invalid",
            {},
            "areas.0.last_episode: a last episode cannot be after today",
          ),
          { status: 422 },
        ),
      ),
    );
    const form = await openHealthForm();

    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(await within(form).findByRole("alert")).toHaveTextContent("areas.0.last_episode");
    expect(screen.getByRole("form", { name: "Health" })).toBeVisible();
  });
});
