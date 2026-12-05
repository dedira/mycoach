/**
 * Tests of the season line of the daily view's header, against a simulated API answering
 * with the contract's records.
 */
import { render, screen } from "@testing-library/react";
import { problem, wordsOf } from "../test/problems";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { seasonOutline } from "../test/records";
import { apiServer } from "../test/setup";

/** The taper before the spring race. */
const TAPER = {
  kind: "taper" as const,
  start: "2027-03-22",
  end: "2027-04-04",
  race: "Spring trail",
};

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("SeasonHeader", () => {
  it("says the weeks before the next race and the phase today is in, until when", async () => {
    openDaily();

    expect(await screen.findByText("18 weeks before Spring trail")).toBeInTheDocument();
    expect(screen.getByText("Base until Sun 24 Jan")).toBeInTheDocument();
  });

  it.each([
    [7, 1, "1 week before Spring trail"],
    [3, 0, "3 days before Spring trail"],
    [1, 0, "1 day before Spring trail"],
  ])("says %i days before the race in words", async (days, weeks, words) => {
    apiServer.use(
      http.get("/api/v1/season", () =>
        HttpResponse.json(
          seasonOutline({
            next_race: {
              name: "Spring trail",
              date: "2027-04-04",
              weeks_until: weeks,
              days_until: days,
            },
            current: TAPER,
            phases: [TAPER],
          }),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByText(words)).toBeInTheDocument();
    expect(screen.getByText("Taper until Sun 4 Apr")).toBeInTheDocument();
  });

  it("says it is race day, without a week count or the taper's last day", async () => {
    apiServer.use(
      http.get("/api/v1/season", () =>
        HttpResponse.json(
          seasonOutline({
            next_race: { name: "Spring trail", date: "2027-04-04", weeks_until: 0, days_until: 0 },
            current: TAPER,
            phases: [TAPER],
          }),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByText("Race day: Spring trail")).toBeInTheDocument();
    expect(screen.queryByText(/ before /)).toBeNull();
    expect(screen.queryByText(/ until /)).toBeNull();
  });

  it("says no A race is ahead once the season is over", async () => {
    apiServer.use(
      http.get("/api/v1/season", () =>
        HttpResponse.json(seasonOutline({ next_race: null, current: null, phases: [] })),
      ),
    );

    openDaily();

    expect(await screen.findByText("No A race ahead")).toBeInTheDocument();
    expect(screen.queryByText(/ until /)).toBeNull();
  });

  it("shows a race name from the athlete as text, never as markup", async () => {
    apiServer.use(
      http.get("/api/v1/season", () =>
        HttpResponse.json(
          seasonOutline({
            next_race: { name: "<b>Trail</b>", date: "2027-04-04", weeks_until: 3, days_until: 21 },
          }),
        ),
      ),
    );

    openDaily();

    const line = await screen.findByText("3 weeks before <b>Trail</b>");
    expect(line.querySelector("b")).toBeNull();
  });

  it("says why the season cannot be read", async () => {
    const broken: Problem = problem("configuration", "configuration");
    apiServer.use(http.get("/api/v1/season", () => HttpResponse.json(broken, { status: 500 })));

    openDaily();

    expect(await screen.findByText(wordsOf(broken))).toBeInTheDocument();
  });
});
