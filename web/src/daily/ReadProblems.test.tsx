/**
 * Tests that the daily view tells a failed read once, against a simulated API answering
 * with the contract's problems.
 */
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";

/** What a read that fails for good answers. */
const BROKEN: Problem = { kind: "internal", detail: "The server failed." };

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("The daily view's failed reads", () => {
  it("tells a failed read of the memory once, for both of its cards", async () => {
    apiServer.use(http.get("/api/v1/memory", () => HttpResponse.json(BROKEN, { status: 500 })));

    openDaily();

    expect(await screen.findByText(BROKEN.detail)).toBeInTheDocument();
    expect(screen.getAllByText(BROKEN.detail)).toHaveLength(1);
  });

  it("tells a failed read of the week once, for the brief and the strip", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => HttpResponse.json(BROKEN, { status: 500 })),
    );

    openDaily();

    expect(await screen.findByText(BROKEN.detail)).toBeInTheDocument();
    expect(screen.getAllByText(BROKEN.detail)).toHaveLength(1);
  });
});
