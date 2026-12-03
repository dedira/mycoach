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
 * Build a week's target.
 *
 * @param systemic - The systemic load targeted.
 * @param km - The distance on foot targeted.
 * @returns The target.
 */
function target(systemic: number, km: number): NonNullable<WeekLoad["target"]> {
  return {
    systemic_load: systemic,
    on_foot_km: km,
    on_foot_without_distance: 0,
    untargeted_commitments: 0,
    plan_version: 1,
  };
}

/** Four weeks: planned, without plan, then two planned, the last one current. */
const FOUR_WEEKS: WeekLoad[] = [
  weekLoad({ week_start: "2026-11-02", target: target(500, 25) }),
  weekLoad({ week_start: "2026-11-09" }),
  weekLoad({ week_start: "2026-11-16", unknown_sessions: 2, target: target(900, 60) }),
  weekLoad({ week_start: "2026-11-23", is_current: true, target: target(450, 22) }),
];

/**
 * Open the app on the daily view with these weeks, and find the drawing of the chart.
 *
 * @param weeks - The weeks the API answers.
 * @returns The drawing.
 */
async function drawing(weeks: WeekLoad[]): Promise<SVGSVGElement> {
  apiServer.use(http.get("/api/v1/load/weeks", () => HttpResponse.json({ weeks })));
  openDaily();
  const figure = await screen.findByRole("figure", {
    name: "Systemic load and distance on foot, each against its target",
  });
  const svg = figure.querySelector("svg");
  if (svg === null) {
    throw new Error("The chart has no drawing");
  }
  return svg;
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
      screen.getByText(/1 session of unknown effort: their load is missing from the load line/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/1 commitment without duration or intensity: missing from the targets/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/1 session on foot planned without a distance: missing from the target/),
    ).toBeInTheDocument();
  });

  it("draws one chart, the load on the left axis and the distance on the right, each axis reaching its target", async () => {
    const svg = await drawing(FOUR_WEEKS);

    expect(screen.getAllByRole("figure")).toHaveLength(1);
    const values = [...svg.querySelectorAll("text")].map((text) => text.textContent);
    expect(values).toEqual(expect.arrayContaining(["0", "500", "1000", "0 km", "30 km", "60 km"]));
    const load = [...svg.querySelectorAll("text")].find((text) => text.textContent === "1000");
    expect(load?.getAttribute("text-anchor")).toBe("end");
    const distance = [...svg.querySelectorAll("text")].find((text) => text.textContent === "60 km");
    expect(distance?.getAttribute("text-anchor")).toBe("start");
  });

  it("breaks each target line over a week without plan, dashed in its series' colour", async () => {
    const svg = await drawing(FOUR_WEEKS);

    const dashed = [...svg.querySelectorAll("path[stroke-dasharray]")];
    const runs = (series: string) =>
      dashed.filter((path) => path.getAttribute("class")?.includes(series)).length;
    expect(runs("stroke-load-series")).toBe(2);
    expect(runs("stroke-distance-series")).toBe(2);
    const solid = [...svg.querySelectorAll("path:not([stroke-dasharray])")];
    expect(solid.map((path) => path.getAttribute("class"))).toEqual([
      "stroke-load-series",
      "stroke-distance-series",
    ]);
  });

  it("marks the current week's points hollow and a load short of unknown efforts with a question mark", async () => {
    const svg = await drawing(FOUR_WEEKS);

    const hollow = [...svg.querySelectorAll("circle, rect")].filter((point) =>
      point.getAttribute("class")?.includes("fill-card"),
    );
    expect(hollow.map((point) => point.tagName)).toEqual(["circle", "rect"]);
    const marks = [...svg.querySelectorAll("text")].filter((text) => text.textContent === "?");
    expect(marks).toHaveLength(1);
  });

  it("tells the series apart by the shape of their points, without colour", async () => {
    const svg = await drawing(FOUR_WEEKS);

    expect(svg.querySelectorAll("circle")).toHaveLength(FOUR_WEEKS.length);
    expect(svg.querySelectorAll("rect")).toHaveLength(FOUR_WEEKS.length);
  });

  it("draws a lone planned week's target as a short level dash", async () => {
    const svg = await drawing(FOUR_WEEKS);

    const [lone] = [...svg.querySelectorAll("path[stroke-dasharray]")];
    const numbers = lone
      ?.getAttribute("d")
      ?.match(/[\d.]+/g)
      ?.map(Number);
    if (numbers === undefined) {
      throw new Error("The lone target has no drawing");
    }
    expect(numbers).toHaveLength(4);
    const [x1, y1, x2, y2] = numbers;
    if (x1 === undefined || x2 === undefined) {
      throw new Error("The lone target has no ends");
    }
    expect(x2 - x1).toBe(16);
    expect(y2).toBe(y1);
  });

  it("draws a single week with a zero target as points, and its target on the bottom axis", async () => {
    const svg = await drawing([
      weekLoad({ week_start: "2026-11-23", is_current: true, target: target(0, 0) }),
    ]);

    expect(svg.querySelectorAll("circle, rect")).toHaveLength(2);
    const bottom = svg.querySelector("line")?.getAttribute("y1");
    const dashes = [...svg.querySelectorAll("path[stroke-dasharray]")];
    expect(dashes).toHaveLength(2);
    for (const dash of dashes) {
      expect(dash.getAttribute("d")?.endsWith(` ${String(bottom)}`)).toBe(true);
    }
  });

  it("dashes each series' target in its own pattern", async () => {
    const svg = await drawing(FOUR_WEEKS);

    const patterns = new Set(
      [...svg.querySelectorAll("path[stroke-dasharray]")].map((path) =>
        path.getAttribute("stroke-dasharray"),
      ),
    );
    expect(patterns.size).toBe(2);
  });

  it("stops the distance axis at 1 km when every distance is under one km", async () => {
    const svg = await drawing([weekLoad({ on_foot_km: 0.3, target: target(400, 0.2) })]);

    const values = [...svg.querySelectorAll("text")].map((text) => text.textContent);
    expect(values).toEqual(expect.arrayContaining(["0 km", "0.5 km", "1 km"]));
  });

  it("says there is no week yet when the history holds none", async () => {
    openDaily();

    expect(await screen.findByText("No week yet.")).toBeInTheDocument();
    expect(screen.queryByRole("table", { name: "Weekly load, done and targeted" })).toBeNull();
  });
});
