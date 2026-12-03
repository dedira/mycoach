/**
 * The weekly load chart, on top of the daily view: for each of the recent calendar weeks,
 * one chart with two axes, the systemic load done on the main (left) axis and the
 * distance on foot done on the second (right) axis, each a line of its own colour, its
 * target the dashed line of the same colour. A target line breaks over the weeks without
 * plan. Each series has its own point shape too, so the two read apart without colour.
 * Each target line has its series' dash pattern. Each axis reaches a round value, 1 at
 * least, at or above the highest of its done and target values,
 * so no target is cut off. The current week's points are hollow, as in progress. The same
 * values are kept in a table inside the figure, for screen readers. The chart draws no
 * threshold: none is sourced yet.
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

/** Radius of a week's point on a line, half the side of a square point. */
const POINT_RADIUS = 3;

/** Width of the outline of a point. */
const POINT_STROKE = 1.5;

/** Width of a line of values done. */
const DONE_STROKE = 2;

/** Width of a dashed target line. */
const TARGET_STROKE = 1.5;

/** Space between an axis and its values. */
const LABEL_GAP = 4;

/** Shift down of a value's text, so it stands centred on its height. */
const LABEL_BASELINE_SHIFT = 3;

/** Space between a point and the "?" above it. */
const MARK_GAP = 3;

/**
 * Shift left of the "?" from the centre of its point: the mark ends at the point's left
 * edge, so it never covers the other series' point of the same week.
 */
const MARK_SHIFT = POINT_RADIUS;

/** Distance from the bottom axis down to the baseline of the week labels. */
const WEEK_LABEL_DROP = 11;

/** Width of a swatch of the legend. */
const SWATCH_WIDTH = 24;

/** Height of a swatch of the legend. */
const SWATCH_HEIGHT = 8;

/** Top of an axis whose series has no value above zero. */
const EMPTY_AXIS_TOP = 1;

/** Round values an axis may stop at, times a power of ten: each halves into a round value. */
const ROUND_TOPS = [1, 2, 3, 4, 5, 6, 8, 10];

/** Fractions of the top of an axis that carry a value. */
const TICK_FRACTIONS = [0, 0.5, 1];

/** Half the width of the dash drawn for a target with no planned week beside it. */
const LONE_TARGET_HALF_WIDTH = 8;

/** Height kept above the highest value of an axis, so its top point is never cut off. */
const HEADROOM = 1.1;

/** Marks a week whose load is short of sessions of unknown effort. */
const UNKNOWN_MARK = "?";

/** How a value of an axis is written, such as "1000" or "2.5". */
const AXIS_VALUE = new Intl.NumberFormat(DISPLAY_LOCALE, {
  maximumFractionDigits: 1,
  useGrouping: false,
});

/** How a week is named under its point, such as "24 Nov". */
const WEEK_LABEL = new Intl.DateTimeFormat(DISPLAY_LOCALE, { day: "numeric", month: "short" });

/** Which side of the chart an axis stands on. */
type AxisSide = "left" | "right";

/** The shape of a series' points. */
type PointShape = "circle" | "square";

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
  /** The shape of its points. */
  readonly shape: PointShape;
  /** Dash pattern of its target line, dash length then gap, its own so targets read apart without colour. */
  readonly dash: string;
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
    shape: "circle",
    dash: "6 3",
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
    shape: "square",
    dash: "2 2",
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
  const middle = SWATCH_HEIGHT / 2;
  return (
    <p className="m-0 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
      {SERIES.map((series) => (
        <span key={series.title} className="inline-flex items-center gap-1">
          <svg
            aria-hidden
            viewBox={`0 0 ${String(SWATCH_WIDTH)} ${String(SWATCH_HEIGHT)}`}
            className="h-2 w-6"
          >
            <line
              x1={0}
              x2={SWATCH_WIDTH}
              y1={middle}
              y2={middle}
              strokeWidth={DONE_STROKE}
              className={series.stroke}
            />
            <Point series={series} cx={SWATCH_WIDTH / 2} cy={middle} isHollow={false} />
          </svg>
          {series.title} done, {series.side} axis,
          <svg
            aria-hidden
            viewBox={`0 0 ${String(SWATCH_WIDTH)} ${String(SWATCH_HEIGHT)}`}
            className="h-2 w-6"
          >
            <line
              x1={0}
              x2={SWATCH_WIDTH}
              y1={middle}
              y2={middle}
              strokeWidth={TARGET_STROKE}
              strokeDasharray={series.dash}
              className={series.stroke}
            />
          </svg>
          and its target
        </span>
      ))}
      <span className="inline-flex items-center gap-1">
        <svg
          aria-hidden
          viewBox={`0 0 ${String(SWATCH_HEIGHT)} ${String(SWATCH_HEIGHT)}`}
          className="size-2"
        >
          <circle
            cx={SWATCH_HEIGHT / 2}
            cy={SWATCH_HEIGHT / 2}
            r={POINT_RADIUS}
            strokeWidth={POINT_STROKE}
            className="fill-card stroke-foreground"
          />
        </svg>
        This week, in progress
      </span>
    </p>
  );
}

/**
 * Draw a week's point in its series' shape.
 *
 * @param props - Where and how.
 * @param props.series - The series.
 * @param props.cx - Its horizontal centre.
 * @param props.cy - Its vertical centre.
 * @param props.isHollow - Whether it is drawn hollow, as in progress.
 * @returns The point.
 */
function Point({
  series,
  cx,
  cy,
  isHollow,
}: {
  readonly series: Series;
  readonly cx: number;
  readonly cy: number;
  readonly isHollow: boolean;
}) {
  const className = cn(series.stroke, isHollow ? "fill-card" : series.fill);
  if (series.shape === "circle") {
    return (
      <circle cx={cx} cy={cy} r={POINT_RADIUS} strokeWidth={POINT_STROKE} className={className} />
    );
  }
  return (
    <rect
      x={cx - POINT_RADIUS}
      y={cy - POINT_RADIUS}
      width={POINT_RADIUS * 2}
      height={POINT_RADIUS * 2}
      strokeWidth={POINT_STROKE}
      className={className}
    />
  );
}

/**
 * Find the top of an axis: the first round value at or above the highest value done or
 * targeted.
 *
 * @param series - The series on that axis.
 * @param weeks - The weeks.
 * @returns The value at the top of the axis.
 */
function axisTop(series: Series, weeks: readonly WeekLoad[]): number {
  const highest = Math.max(
    ...weeks.flatMap((week) => {
      const target = series.target(week);
      return target === null ? [series.done(week)] : [series.done(week), target];
    }),
  );
  if (highest <= 0) {
    return EMPTY_AXIS_TOP;
  }
  const power = Math.max(10 ** Math.floor(Math.log10(highest)), 1);
  const round = ROUND_TOPS.map((step) => step * power).find((top) => top >= highest);
  if (round === undefined) {
    throw new RangeError(`No round top found above ${String(highest)}`);
  }
  return round;
}

/** One axis of the chart: its series and the value at its top. */
interface Axis {
  /** The series read on it. */
  readonly series: Series;
  /** The value at its top. */
  readonly top: number;
}

/** A planned week's target, at its place in the chart. */
interface TargetPoint {
  /** The week's place, 0 for the oldest. */
  readonly place: number;
  /** Its target. */
  readonly value: number;
}

/** Consecutive planned weeks, drawn as one target line. */
interface TargetRun {
  /** Place of its first week, which names it. */
  readonly start: number;
  /** Its weeks' targets, in order. */
  readonly points: readonly TargetPoint[];
}

/**
 * Split the targets of a series into runs of consecutive planned weeks.
 *
 * @param series - The series.
 * @param weeks - The weeks, oldest first.
 * @returns Each run, as the places of its weeks and their targets.
 */
function targetRuns(series: Series, weeks: readonly WeekLoad[]): TargetRun[] {
  const runs: TargetRun[] = [];
  let points: TargetPoint[] = [];
  weeks.forEach((week, place) => {
    const value = series.target(week);
    if (value === null) {
      if (points.length > 0) {
        runs.push({ start: place - points.length, points });
      }
      points = [];
      return;
    }
    points.push({ place, value });
  });
  if (points.length > 0) {
    runs.push({ start: weeks.length - points.length, points });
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
  const axes: readonly Axis[] = SERIES.map((series) => ({ series, top: axisTop(series, weeks) }));
  const bottom = TOP_SPACE + PLOT_HEIGHT;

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
   * Find the height of a value on an axis, with headroom above its top.
   *
   * @param axis - The axis.
   * @param value - The value.
   * @returns Its vertical position.
   */
  function y(axis: Axis, value: number): number {
    return bottom - (value / (axis.top * HEADROOM)) * PLOT_HEIGHT;
  }

  /**
   * Trace a target run: a line through its weeks, or a short dash for a lone week.
   *
   * @param axis - The axis of its series.
   * @param run - The run.
   * @returns The path's drawing.
   */
  function targetPath(axis: Axis, run: TargetRun): string {
    if (run.points.length === 1) {
      return run.points
        .map(
          (point) =>
            `M ${String(x(point.place) - LONE_TARGET_HALF_WIDTH)} ${String(y(axis, point.value))} L ${String(x(point.place) + LONE_TARGET_HALF_WIDTH)} ${String(y(axis, point.value))}`,
        )
        .join(" ");
    }
    return run.points
      .map(
        (point, index) =>
          `${index === 0 ? "M" : "L"} ${String(x(point.place))} ${String(y(axis, point.value))}`,
      )
      .join(" ");
  }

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
        {axes.map((axis) => {
          const { series } = axis;
          const isLeft = series.side === "left";
          const axisX = isLeft ? AXIS_WIDTH : width - AXIS_WIDTH;
          return (
            <g key={series.title}>
              <line
                x1={axisX}
                x2={axisX}
                y1={y(axis, axis.top)}
                y2={bottom}
                className="stroke-border"
              />
              {TICK_FRACTIONS.map((fraction) => (
                <text
                  key={fraction}
                  x={isLeft ? axisX - LABEL_GAP : axisX + LABEL_GAP}
                  y={y(axis, axis.top * fraction) + LABEL_BASELINE_SHIFT}
                  textAnchor={isLeft ? "end" : "start"}
                  className={cn("text-[8px]", series.fill)}
                >
                  {`${AXIS_VALUE.format(axis.top * fraction)}${series.unit}`}
                </text>
              ))}
              {targetRuns(series, weeks).map((run) => (
                <path
                  key={run.start}
                  d={targetPath(axis, run)}
                  fill="none"
                  strokeWidth={TARGET_STROKE}
                  strokeDasharray={series.dash}
                  className={series.stroke}
                />
              ))}
              <path
                d={weeks
                  .map(
                    (week, place) =>
                      `${place === 0 ? "M" : "L"} ${String(x(place))} ${String(y(axis, series.done(week)))}`,
                  )
                  .join(" ")}
                fill="none"
                strokeWidth={DONE_STROKE}
                className={series.stroke}
              />
              {weeks.map((week, place) => (
                <g key={week.week_start}>
                  <title>{describeWeek(week, series)}</title>
                  <Point
                    series={series}
                    cx={x(place)}
                    cy={y(axis, series.done(week))}
                    isHollow={week.is_current}
                  />
                  {series.marksUnknown && week.unknown_sessions > 0 && (
                    <text
                      x={x(place) - MARK_SHIFT}
                      y={y(axis, series.done(week)) - POINT_RADIUS - MARK_GAP}
                      textAnchor="end"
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
            y={bottom + WEEK_LABEL_DROP}
            textAnchor="middle"
            className="fill-muted-foreground text-[8px]"
          >
            {WEEK_LABEL.format(parseDay(week.week_start))}
          </text>
        ))}
      </svg>
      <WeeksTable weeks={weeks} />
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
            {SERIES.map((series) => (
              <td key={series.title}>{doneAgainstTarget(week, series)}</td>
            ))}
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
  return `Week of ${WEEK_LABEL.format(parseDay(week.week_start))}: ${doneAgainstTarget(week, series)}`;
}

/**
 * Say what one week did in one series against its target.
 *
 * @param week - The week.
 * @param series - The series.
 * @returns The words, such as "410 done, target 600" or "12 km done, no plan".
 */
function doneAgainstTarget(week: WeekLoad, series: Series): string {
  const target = series.target(week);
  const done = `${String(Math.round(series.done(week)))}${series.unit} done`;
  const aim = target === null ? "no plan" : `target ${String(Math.round(target))}${series.unit}`;
  return `${done}, ${aim}`;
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
