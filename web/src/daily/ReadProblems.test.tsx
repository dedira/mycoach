/**
 * Tests that the daily view tells a failed read once, against a simulated API answering
 * with the contract's problems.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { plannedSession, plannedWeek, recordedFacts } from "../test/records";

/** What a read that fails for good answers. */
const BROKEN: Problem = { kind: "internal", detail: "The server failed." };

/** What a refresh that failed says. */
const STALE = "Could not refresh: this may be out of date.";

/**
 * Find a card of the daily view by its title.
 *
 * @param title - Its title.
 * @returns The card.
 */
function card(title: string): Promise<HTMLElement> {
  return screen.findByRole("region", { name: title });
}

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

    const waiting = await card("Waiting for you");
    expect(await within(waiting).findByText(BROKEN.detail)).toBeInTheDocument();
    const remembered = await card("Remembered");
    expect(
      within(remembered).getByText("Not available: the memory could not be read."),
    ).toBeInTheDocument();
    expect(within(remembered).queryByText(BROKEN.detail)).toBeNull();
  });

  it("tells a failed read of the week once, for the brief and the strip", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => HttpResponse.json(BROKEN, { status: 500 })),
    );

    openDaily();

    const brief = await card("Today's brief");
    expect(
      await within(brief).findByText("Not available: the week could not be read."),
    ).toBeInTheDocument();
    expect(within(brief).queryByText(BROKEN.detail)).toBeNull();
    expect(screen.getAllByText(BROKEN.detail)).toHaveLength(1);
  });

  it("says once that the week may be out of date when reading it again failed", async () => {
    let weekReads = 0;
    const fact = {
      kind: "check_in" as const,
      message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      day: "2026-11-26",
      sleep_quality: "poor" as const,
      heavy_legs: null,
    };
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => {
        weekReads += 1;
        const isFirst = weekReads === 1;
        return isFirst
          ? HttpResponse.json(plannedWeek([plannedSession()]))
          : HttpResponse.json(BROKEN, { status: 500 });
      }),
      http.get("/api/v1/facts", () =>
        HttpResponse.json(
          recordedFacts([{ reference: "8f14e45f/1", position: 1, index: 0, fact }]),
        ),
      ),
      http.post("/api/v1/facts/removals", () => HttpResponse.json({ facts: [fact] })),
    );

    openDaily();
    expect(await screen.findByText("This week, from 2026-11-23")).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: /Remove: check-in/ }));

    expect(await screen.findByText(STALE)).toBeInTheDocument();
    expect(screen.getAllByText(STALE)).toHaveLength(1);
    expect(screen.getByText("This week, from 2026-11-23")).toBeInTheDocument();
    expect(screen.queryByText(BROKEN.detail)).toBeNull();
  });
});
