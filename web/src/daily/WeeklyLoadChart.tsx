/**
 * The weekly load chart, on top of the daily view: for each of the recent calendar weeks,
 * the systemic load done against the target of its plan, then the distance on foot done
 * against its target, the current week marked as in progress. The same values are kept
 * in a table for screen readers. The chart draws no threshold: none is sourced yet.
 */
import { api, WEEKLY_LOAD_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ReadProblem } from "@/components/ReadProblem";
import { Card } from "@/components/ui/card";
import { DISPLAY_LOCALE, parseDay } from "@/format";
import { cn } from "@/lib/utils";

type WeekLoad = components["schemas"]["WeekLoad"];

/** Height of the drawing of one series, in its own units. */
const CHART_HEIGHT = 120;

/** Width given to one week in the drawing, bar and gap. */
const WEEK_WIDTH = 24;

/** Width of a bar within its week. */
const BAR_WIDTH = 14;

/** Height kept above the tallest value, so a target mark is never cut off. */
const HEADROOM = 1.1;

/** Marks a week whose load is short of sessions of unknown effort. */
const UNKNOWN_MARK = "?";

/** How a week is named under its bar, such as "24 Nov". */
const WEEK_LABEL = new Intl.DateTimeFormat(DISPLAY_LOCALE, { day: "numeric", month: "short" });

/** One series of the chart: what it shows of a week. */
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

/** The two series: the load of every sport, then the distance on foot. */
const SERIES: readonly Series[] = [
  {
    title: "Systemic load (duration x effort)",
    unit: "",
    done: systemicDone,
    target: systemicTarget,
    marksUnknown: true,
  },
  {
    title: "Distance on foot",
    unit: " km",
    done: onFootDone,
    target: onFootTarget,
    marksUnknown: false,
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
          <div className="flex flex-wrap gap-6">
            {SERIES.map((series) => (
              <SeriesChart key={series.title} series={series} weeks={weeks} />
            ))}
          </div>
          <p className="m-0 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1">
              <span className="inline-block size-3 rounded-sm bg-primary" /> Done
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="inline-block h-0.5 w-3 bg-foreground" /> Target of the plan
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="inline-block size-3 rounded-sm bg-primary/40" /> This week, in
              progress
            </span>
          </p>
          <Gaps weeks={weeks} />
          <WeeksTable weeks={weeks} />
        </>
      )}
    </Card>
  );
}

/**
 * Draw one series: a bar per week for what was done, a mark for its target.
 *
 * @param props - The series.
 * @param props.series - What it shows.
 * @param props.weeks - The weeks, oldest first.
 * @returns The drawing, hidden from screen readers, who read the table.
 */
function SeriesChart({
  series,
  weeks,
}: {
  readonly series: Series;
  readonly weeks: readonly WeekLoad[];
}) {
  const values = weeks.flatMap((week) => [series.done(week), series.target(week) ?? 0]);
  const top = Math.max(...values, 1) * HEADROOM;

  /**
   * Scale a value to the height of the drawing.
   *
   * @param value - The value.
   * @returns Its height.
   */
  function height(value: number): number {
    return (value / top) * CHART_HEIGHT;
  }
  const width = weeks.length * WEEK_WIDTH;
  return (
    <figure className="m-0 flex min-w-0 flex-col gap-1">
      <figcaption className="text-xs font-semibold text-zinc-700">{series.title}</figcaption>
      <svg
        aria-hidden
        viewBox={`0 0 ${String(width)} ${String(CHART_HEIGHT + 14)}`}
        className="h-36 w-full max-w-[420px]"
      >
        {weeks.map((week, place) => {
          const x = place * WEEK_WIDTH + (WEEK_WIDTH - BAR_WIDTH) / 2;
          const done = height(series.done(week));
          const target = series.target(week);
          return (
            <g key={week.week_start}>
              <title>{describeWeek(week, series)}</title>
              {series.marksUnknown && week.unknown_sessions > 0 && (
                <text
                  x={x + BAR_WIDTH / 2}
                  y={CHART_HEIGHT - done - 3}
                  textAnchor="middle"
                  className="fill-maximal-ink text-[9px] font-semibold"
                >
                  {UNKNOWN_MARK}
                </text>
              )}
              <rect
                x={x}
                y={CHART_HEIGHT - done}
                width={BAR_WIDTH}
                height={done}
                rx={2}
                className={cn(week.is_current ? "fill-primary/40" : "fill-primary")}
              />
              {target !== null && (
                <line
                  x1={x - 2}
                  x2={x + BAR_WIDTH + 2}
                  y1={CHART_HEIGHT - height(target)}
                  y2={CHART_HEIGHT - height(target)}
                  strokeWidth={2}
                  className="stroke-foreground"
                />
              )}
              <text
                x={x + BAR_WIDTH / 2}
                y={CHART_HEIGHT + 11}
                textAnchor="middle"
                className="fill-muted-foreground text-[7px]"
              >
                {WEEK_LABEL.format(parseDay(week.week_start))}
              </text>
            </g>
          );
        })}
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
 * Say in a few words what one week shows in one series, for the tooltip of its bar.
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
 * Say what the bars and the targets leave out: sessions of unknown load, commitments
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
      `${UNKNOWN_MARK} ${String(unknown)} session${unknown === 1 ? "" : "s"} of unknown effort: their load is missing from the bars.`,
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
