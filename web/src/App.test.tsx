/**
 * Tests of the web app's root component: its name, and the screen chosen from the
 * address.
 */
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "./App";
import { apiServer } from "./test/setup";
import { dueToday } from "./test/records";

describe("App", () => {
  it("opens on the daily view", async () => {
    apiServer.use(http.get("/api/v1/today", () => HttpResponse.json(dueToday())));
    window.history.pushState({}, "", "/");

    render(<App retryDelayMs={0} />);

    expect(screen.getByRole("heading", { name: "MyCoach" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Today's brief" })).toBeInTheDocument();
  });

  it("says an unknown address leads to no screen, with the way back", () => {
    window.history.pushState({}, "", "/no-such-screen");

    render(<App retryDelayMs={0} />);

    expect(screen.getByRole("heading", { name: "Nothing here" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to today" })).toHaveAttribute("href", "/");
  });
});
