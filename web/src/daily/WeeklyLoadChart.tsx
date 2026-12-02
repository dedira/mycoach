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
  },
  { title: "Distance on foot", unit: " km", done: onFootDone, target: onFootTarget },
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
              <span className="inline-block h-0.5 w-3 bg-maximal-solid" /> Target of the plan
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="inline-block size-3 rounded-sm bg-primary/40" /> This week, in
              progress
            </span>
          </p>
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
                  className="stroke-maximal-solid"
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
          </tr>
        ))}
      </tbody>
    </table>
  );
}
