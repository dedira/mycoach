/**
 * Tests of the weekly load chart, against a simulated API answering with the contract's
 * records.
 */
import { render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { components } from "../api/schema";
import { apiServer } from "../test/setup";

type WeekLoad = components["schemas"]["WeekLoad"];

/**
 * Build a week's load.
 *
 * @param changes - Fields that differ from a past week of 400 done, without plan.
 * @returns The week.
 */
function weekLoad(changes: Partial<WeekLoad> = {}): WeekLoad {
  return {
    week_start: "2026-11-16",
    is_current: false,
    systemic_load: 400,
    unknown_sessions: 0,
    on_foot_km: 20,
    on_foot_without_distance: 0,
    target: null,
    ...changes,
  };
}

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("WeeklyLoadChart", () => {
  it("sets each week's load against its plan, the current week in progress", async () => {
    apiServer.use(
      http.get("/api/v1/load/weeks", () =>
        HttpResponse.json({
          weeks: [
            weekLoad(),
            weekLoad({
              week_start: "2026-11-23",
              is_current: true,
              systemic_load: 250.4,
              unknown_sessions: 1,
              on_foot_km: 12,
              target: {
                systemic_load: 600,
                on_foot_km: 30,
                on_foot_without_distance: 1,
                untargeted_commitments: 1,
                plan_version: 2,
              },
            }),
          ],
        }),
      ),
    );

    openDaily();
    const table = await screen.findByRole("table", { name: "Weekly load, done and targeted" });
    const rows = within(table).getAllByRole("row");

    expect(rows[1]).toHaveTextContent("Week of 16 Nov");
    expect(rows[1]).toHaveTextContent("400 done, no plan");
    expect(rows[2]).toHaveTextContent("Week of 23 Nov, in progress");
    expect(rows[2]).toHaveTextContent("250 done, target 600");
    expect(rows[2]).toHaveTextContent("12 km done, target 30 km");
    const [, , current] = rows;
    if (current === undefined) {
      throw new Error("The table has no row for the current week");
    }
    const cells = within(current).getAllByRole("cell");
    expect(cells.slice(-2).map((cell) => cell.textContent)).toEqual(["1", "1"]);
    expect(
      screen.getByText(/1 session of unknown effort: their load is missing from the bars/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/1 commitment without duration or intensity: missing from the targets/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/1 session on foot planned without a distance: missing from the target/),
    ).toBeInTheDocument();
  });

  it("says there is no week yet when the history holds none", async () => {
    openDaily();

    expect(await screen.findByText("No week yet.")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Weekly load, done and targeted" })).toBeNull();
  });
});
