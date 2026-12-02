/**
 * The weekly load chart, on top of the daily view: for each of the recent calendar weeks,
 * one chart with two axes, the systemic load done on the main (left) axis and the
 * distance on foot done on the second (right) axis, each a line of its own colour, its
 * target the dashed line of the same colour. A target line breaks over the weeks without
 * plan. Each axis reaches the highest of its done and target values, so no target is cut
 * off. The current week's points are hollow, as in progress. The same values are kept in
 * a table for screen readers. The chart draws no threshold: none is sourced yet.
 */
import { api, WEEKLY_LOAD_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ReadProblem } from "@/components/ReadProblem";
import { Card } from "@/components/ui/card";
import { DISPLAY_LOCALE, parseDay } from "@/format";
import { cn } from "@/lib/utils";

type WeekLoad = components["schemas"]["WeekLoad"];

/** Height of the plotting area, in the drawing's units. */
const PLOT_HEIGHT = 140;

/** Space above the plotting area, for the "?" mark over the highest point. */
const TOP_SPACE = 12;

/** Space under the plotting area, for the week labels. */
const BOTTOM_SPACE = 16;

/** Width of each axis with its values, left and right of the plotting area. */
const AXIS_WIDTH = 36;

/** Width given to one week in the drawing. */
const WEEK_WIDTH = 40;

/** Radius of a week's point on a line. */
const POINT_RADIUS = 3;

/** Half the width of the dash drawn for a target with no planned week beside it. */
const LONE_TARGET_HALF_WIDTH = 8;

/** Dash pattern of a target line: dash length, then gap. */
const TARGET_DASH = "5 3";

/** Height kept above the highest value of an axis, so its top point is never cut off. */
const HEADROOM = 1.1;

/** Marks a week whose load is short of sessions of unknown effort. */
const UNKNOWN_MARK = "?";

/** How a week is named under its point, such as "24 Nov". */
const WEEK_LABEL = new Intl.DateTimeFormat(DISPLAY_LOCALE, { day: "numeric", month: "short" });

/** Which side of the chart an axis stands on. */
type AxisSide = "left" | "right";

/** One series of the chart: what it shows of a week, and how it is drawn. */
interface Series {
  /** Its title. */
  readonly title: string;
  /** Its unit, after a value. */
  readonly unit: string;
  /** The value done in a week. */
  readonly done: (week: WeekLoad) => number;
  /** The value its plan targeted, `null` without plan. */
  readonly target: (week: WeekLoad) => number | null;
  /** Whether a week's sessions of unknown load leave this series short, marked "?". */
  readonly marksUnknown: boolean;
  /** The side of its axis. */
  readonly side: AxisSide;
  /** Class colouring its lines and its axis values. */
  readonly stroke: string;
  /** Class filling its points and its axis values. */
  readonly fill: string;
}

/**
 * Read the systemic load done in a week.
 *
 * @param week - The week.
 * @returns Its load.
 */
function systemicDone(week: WeekLoad): number {
  return week.systemic_load;
}

/**
 * Read the systemic load a week's plan targeted.
 *
 * @param week - The week.
 * @returns Its target, `null` without plan.
 */
function systemicTarget(week: WeekLoad): number | null {
  return week.target === null ? null : week.target.systemic_load;
}

/**
 * Read the distance done on foot in a week.
 *
 * @param week - The week.
 * @returns Its distance.
 */
function onFootDone(week: WeekLoad): number {
  return week.on_foot_km;
}

/**
 * Read the distance on foot a week's plan targeted.
 *
 * @param week - The week.
 * @returns Its target, `null` without plan.
 */
function onFootTarget(week: WeekLoad): number | null {
  return week.target === null ? null : week.target.on_foot_km;
}

/** The two series: the load of every sport on the main axis, the distance on foot on the second. */
const SERIES: readonly Series[] = [
  {
    title: "Systemic load (duration x effort)",
    unit: "",
    done: systemicDone,
    target: systemicTarget,
    marksUnknown: true,
    side: "left",
    stroke: "stroke-load-series",
    fill: "fill-load-series",
  },
  {
    title: "Distance on foot",
    unit: " km",
    done: onFootDone,
    target: onFootTarget,
    marksUnknown: false,
    side: "right",
    stroke: "stroke-distance-series",
    fill: "fill-distance-series",
  },
];

/**
 * Show the load of the recent weeks against their plans.
 *
 * @returns The chart.
 */
export function WeeklyLoadChart() {
  const history = api.useQuery("get", WEEKLY_LOAD_PATH);
  const weeks = history.data?.weeks ?? [];
  return (
    <Card aria-labelledby="weekly-load-title">
      <h2 id="weekly-load-title" className="m-0 text-[15px] font-semibold">
        Weekly load
      </h2>
      {history.isPending && <p className="m-0 text-sm text-muted-foreground">Loading the load.</p>}
      <ReadProblem read={history} />
      {history.data !== undefined && weeks.length === 0 && (
        <p className="m-0 text-sm text-muted-foreground">No week yet.</p>
      )}
      {weeks.length > 0 && (
        <>
          <TwoAxesChart weeks={weeks} />
          <Legend />
          <Gaps weeks={weeks} />
          <WeeksTable weeks={weeks} />
        </>
      )}
    </Card>
  );
}

/**
 * Name what each line, dash and point of the chart is.
 *
 * @returns The legend.
 */
function Legend() {
  return (
    <p className="m-0 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
      {SERIES.map((series) => (
        <span key={series.title} className="inline-flex items-center gap-1">
          <svg aria-hidden viewBox="0 0 24 6" className="h-1.5 w-6">
            <line x1={0} x2={24} y1={3} y2={3} strokeWidth={2} className={series.stroke} />
          </svg>
          {series.title} done, {series.side} axis
          <svg aria-hidden viewBox="0 0 24 6" className="ml-1 h-1.5 w-6">
            <line
              x1={0}
              x2={24}
              y1={3}
              y2={3}
              strokeWidth={2}
              strokeDasharray={TARGET_DASH}
              className={series.stroke}
            />
          </svg>
          its target
        </span>
      ))}
      <span className="inline-flex items-center gap-1">
        <svg aria-hidden viewBox="0 0 8 8" className="size-2">
          <circle
            cx={4}
            cy={4}
            r={POINT_RADIUS}
            strokeWidth={1.5}
            className="fill-card stroke-foreground"
          />
        </svg>
        This week, in progress
      </span>
    </p>
  );
}

/**
 * Find the top of an axis: the highest value done or targeted, with some headroom.
 *
 * @param series - The series on that axis.
 * @param weeks - The weeks.
 * @returns The value at the top of the plotting area.
 */
function axisTop(series: Series, weeks: readonly WeekLoad[]): number {
  const values = weeks.flatMap((week) => [series.done(week), series.target(week) ?? 0]);
  return Math.max(...values, 1) * HEADROOM;
}

/**
 * Split the targets of a series into runs of consecutive planned weeks.
 *
 * @param series - The series.
 * @param weeks - The weeks, oldest first.
 * @returns Each run, as the places of its weeks and their targets.
 */
function targetRuns(
  series: Series,
  weeks: readonly WeekLoad[],
): { readonly place: number; readonly value: number }[][] {
  const runs: { readonly place: number; readonly value: number }[][] = [];
  let run: { readonly place: number; readonly value: number }[] = [];
  weeks.forEach((week, place) => {
    const value = series.target(week);
    if (value === null) {
      if (run.length > 0) {
        runs.push(run);
      }
      run = [];
      return;
    }
    run.push({ place, value });
  });
  if (run.length > 0) {
    runs.push(run);
  }
  return runs;
}

/**
 * Draw both series on one chart with two axes.
 *
 * @param props - The weeks.
 * @param props.weeks - The weeks, oldest first.
 * @returns The drawing, named by its caption; screen readers read the table.
 */
function TwoAxesChart({ weeks }: { readonly weeks: readonly WeekLoad[] }) {
  const width = AXIS_WIDTH * 2 + weeks.length * WEEK_WIDTH;
  const tops = new Map(SERIES.map((series) => [series, axisTop(series, weeks)]));

  /**
   * Find where a week stands across the chart.
   *
   * @param place - The week's place, 0 for the oldest.
   * @returns Its horizontal position.
   */
  function x(place: number): number {
    return AXIS_WIDTH + place * WEEK_WIDTH + WEEK_WIDTH / 2;
  }

  /**
   * Find the height of a value on its series' axis.
   *
   * @param series - The series.
   * @param value - The value.
   * @returns Its vertical position.
   */
  function y(series: Series, value: number): number {
    return TOP_SPACE + PLOT_HEIGHT - (value / (tops.get(series) ?? 1)) * PLOT_HEIGHT;
  }
  const bottom = TOP_SPACE + PLOT_HEIGHT;
  return (
    <figure aria-labelledby="weekly-load-caption" className="m-0 flex min-w-0 flex-col gap-1">
      <figcaption id="weekly-load-caption" className="text-xs font-semibold text-zinc-700">
        Systemic load and distance on foot, each against its target
      </figcaption>
      <svg
        aria-hidden
        viewBox={`0 0 ${String(width)} ${String(bottom + BOTTOM_SPACE)}`}
        className="h-48 w-full max-w-[720px]"
      >
        <line
          x1={AXIS_WIDTH}
          x2={width - AXIS_WIDTH}
          y1={bottom}
          y2={bottom}
          className="stroke-border"
        />
        {SERIES.map((series) => {
          const top = (tops.get(series) ?? 1) / HEADROOM;
          const isLeft = series.side === "left";
          const axisX = isLeft ? AXIS_WIDTH : width - AXIS_WIDTH;
          return (
            <g key={series.title}>
              <line x1={axisX} x2={axisX} y1={TOP_SPACE} y2={bottom} className="stroke-border" />
              {[0, top / 2, top].map((value) => (
                <text
                  key={value}
                  x={isLeft ? axisX - 4 : axisX + 4}
                  y={y(series, value) + 3}
                  textAnchor={isLeft ? "end" : "start"}
                  className={cn("text-[8px]", series.fill)}
                >
                  {`${String(Math.round(value))}${series.unit}`}
                </text>
              ))}
              {targetRuns(series, weeks).map((run) => {
                const [first] = run;
                const isLone = run.length === 1 && first !== undefined;
                const path = isLone
                  ? `M ${String(x(first.place) - LONE_TARGET_HALF_WIDTH)} ${String(y(series, first.value))} L ${String(x(first.place) + LONE_TARGET_HALF_WIDTH)} ${String(y(series, first.value))}`
                  : run
                      .map(
                        (point, index) =>
                          `${index === 0 ? "M" : "L"} ${String(x(point.place))} ${String(y(series, point.value))}`,
                      )
                      .join(" ");
                return (
                  <path
                    key={run[0]?.place ?? 0}
                    d={path}
                    fill="none"
                    strokeWidth={1.5}
                    strokeDasharray={TARGET_DASH}
                    className={series.stroke}
                  />
                );
              })}
              <path
                d={weeks
                  .map(
                    (week, place) =>
                      `${place === 0 ? "M" : "L"} ${String(x(place))} ${String(y(series, series.done(week)))}`,
                  )
                  .join(" ")}
                fill="none"
                strokeWidth={2}
                className={series.stroke}
              />
              {weeks.map((week, place) => (
                <g key={week.week_start}>
                  <title>{describeWeek(week, series)}</title>
                  <circle
                    cx={x(place)}
                    cy={y(series, series.done(week))}
                    r={POINT_RADIUS}
                    strokeWidth={1.5}
                    className={cn(series.stroke, week.is_current ? "fill-card" : series.fill)}
                  />
                  {series.marksUnknown && week.unknown_sessions > 0 && (
                    <text
                      x={x(place)}
                      y={y(series, series.done(week)) - POINT_RADIUS - 3}
                      textAnchor="middle"
                      className="fill-maximal-ink text-[9px] font-semibold"
                    >
                      {UNKNOWN_MARK}
                    </text>
                  )}
                </g>
              ))}
            </g>
          );
        })}
        {weeks.map((week, place) => (
          <text
            key={week.week_start}
            x={x(place)}
            y={bottom + 11}
            textAnchor="middle"
            className="fill-muted-foreground text-[8px]"
          >
            {WEEK_LABEL.format(parseDay(week.week_start))}
          </text>
        ))}
      </svg>
    </figure>
  );
}

/**
 * Give the values of the chart as a table, for screen readers.
 *
 * @param props - The weeks.
 * @param props.weeks - The weeks, oldest first.
 * @returns The table.
 */
function WeeksTable({ weeks }: { readonly weeks: readonly WeekLoad[] }) {
  return (
    <table aria-label="Weekly load, done and targeted" className="sr-only">
      <thead>
        <tr>
          <th>Week</th>
          {SERIES.map((series) => (
            <th key={series.title}>{series.title}</th>
          ))}
          <th>Sessions of unknown load</th>
          <th>Commitments missing from the target</th>
        </tr>
      </thead>
      <tbody>
        {weeks.map((week) => (
          <tr key={week.week_start}>
            <th>
              {`Week of ${WEEK_LABEL.format(parseDay(week.week_start))}`}
              {week.is_current ? ", in progress" : ""}
            </th>
            {SERIES.map((series) => {
              const target = series.target(week);
              return (
                <td key={series.title}>
                  {`${String(Math.round(series.done(week)))}${series.unit} done, `}
                  {target === null
                    ? "no plan"
                    : `target ${String(Math.round(target))}${series.unit}`}
                </td>
              );
            })}
            <td>{week.unknown_sessions}</td>
            <td>{week.target === null ? "no plan" : week.target.untargeted_commitments}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * Say in a few words what one week shows in one series, for the tooltip of its point.
 *
 * @param week - The week.
 * @param series - The series.
 * @returns The words, such as "Week of 24 Nov: 410 done, target 600".
 */
function describeWeek(week: WeekLoad, series: Series): string {
  const target = series.target(week);
  const done = `${String(Math.round(series.done(week)))}${series.unit} done`;
  const aim = target === null ? "no plan" : `target ${String(Math.round(target))}${series.unit}`;
  return `Week of ${WEEK_LABEL.format(parseDay(week.week_start))}: ${done}, ${aim}`;
}

/**
 * Say what the lines and the targets leave out: sessions of unknown load, commitments
 * without duration or intensity, which the target cannot count, and sessions on foot
 * without a distance, done or planned.
 *
 * @param props - The weeks.
 * @param props.weeks - The weeks, oldest first.
 * @returns The note, or nothing when nothing is left out.
 */
function Gaps({ weeks }: { readonly weeks: readonly WeekLoad[] }) {
  const unknown = weeks.reduce((count, week) => count + week.unknown_sessions, 0);
  const untargeted = weeks.reduce(
    (count, week) => count + (week.target === null ? 0 : week.target.untargeted_commitments),
    0,
  );
  const doneWithoutDistance = weeks.reduce(
    (count, week) => count + week.on_foot_without_distance,
    0,
  );
  const plannedWithoutDistance = weeks.reduce(
    (count, week) => count + (week.target === null ? 0 : week.target.on_foot_without_distance),
    0,
  );
  const isComplete =
    unknown === 0 && untargeted === 0 && doneWithoutDistance === 0 && plannedWithoutDistance === 0;
  const gaps = [
    unknown > 0 &&
      `${UNKNOWN_MARK} ${String(unknown)} session${unknown === 1 ? "" : "s"} of unknown effort: their load is missing from the load line.`,
    untargeted > 0 &&
      `${String(untargeted)} commitment${untargeted === 1 ? "" : "s"} without duration or intensity: missing from the targets.`,
    doneWithoutDistance > 0 &&
      `${String(doneWithoutDistance)} session${doneWithoutDistance === 1 ? "" : "s"} on foot done without a distance: missing from the distances done.`,
    plannedWithoutDistance > 0 &&
      `${String(plannedWithoutDistance)} session${plannedWithoutDistance === 1 ? "" : "s"} on foot planned without a distance: missing from the target distances.`,
  ].filter((gap) => gap !== false);
  if (isComplete) {
    return null;
  }
  return <p className="m-0 text-xs text-maximal-ink">{gaps.join(" ")}</p>;
}
