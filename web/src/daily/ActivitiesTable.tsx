/**
 * Every recorded activity, newest first, a page at a time, each with the effort the
 * coach counts and where it comes from. Tapping the effort of an activity a rating can
 * reach opens the scale from 1 to 10; a tap records the effort at once, without a model,
 * and replaces an earlier one. The activities, the facts and the week are then read
 * again. The water-polo sessions the athlete reported, played without a watch, are
 * listed among them, and added from the form above the table.
 */
import { keepPreviousData, useQueryClient } from "@tanstack/react-query";
import { Gauge, Heart, Pencil, Zap } from "lucide-react";
import type { ReactNode } from "react";
import { useCallback, useEffect, useState } from "react";

import {
  ACTIVITIES_PATH,
  api,
  EFFORTS_PATH,
  FACTS_PATH,
  TODAY_PATH,
  WEEK_REPLANS_LATEST_PATH,
  WEEK_PATH,
} from "@/api/client";
import { newClientId } from "@/api/clientId";
import { isConflict, isNotFound } from "@/api/errors";
import { isLasting } from "@/api/jobs";
import type { components } from "@/api/schema";
import { ReadProblem } from "@/components/ReadProblem";
import { OUTLINES, SOLIDS, TINTS, TONE_LABELS } from "@/components/EffortBadge";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { formatDay, formatKilometres, formatMinutes, formatShortDay } from "@/format";
import { cn } from "@/lib/utils";

import { type Removed, RemoveActivity, UndoRemoval, useIsUndoing } from "./ActivityRemoval";
import { tableRows } from "./tableRows";
import { AddWaterPolo, WaterPoloRow } from "./WaterPolo";
import { type RemovedWaterPolo, UndoWaterPoloRemoval } from "./WaterPoloRemoval";

type ListedActivity = components["schemas"]["ListedActivity"];
type EffortRange = components["schemas"]["EffortRange"];
type EffortSource = ListedActivity["effort_source"];
type Band = EffortRange["band"];
type RatedEffort = components["schemas"]["RatedEffort"];
type EffortTap = components["schemas"]["EffortTap"];

/** An effort saved, said once the table was read again. */
interface Saved {
  /** The activity, as the table names it. */
  readonly activity: string;
  /** The effort saved. */
  readonly effort: number;
}

/**
 * A tap whose answer may have been lost, with the activity's effort as listed when it
 * failed: once another rating changed it, the tap is no longer sent again.
 */
interface UnansweredTap extends Tap {
  /** The effort the activity was listed with when the tap failed. */
  readonly seenEffort: number | null;
  /** Where that effort came from. */
  readonly seenSource: EffortSource;
}

/** Source of an effort the athlete tapped. */
const RATED: EffortSource = "rated";

/** An effort tapped, with the identifier it is sent under. */
interface Tap {
  /** Identifier drawn for the tap, kept to send the same tap again. */
  readonly tapId: string;
  /** The effort tapped. */
  readonly effort: number;
}

/** How each source of an effort is named, after "effort". */
const SOURCE_NAMES: Readonly<Record<EffortSource, string>> = {
  rated: "rated by you",
  level: "told by you",
  heart_rate: "estimated from heart rate",
  power: "estimated from power",
  pace: "estimated from pace",
  unknown: "unknown",
};

/** The icon of each source of a known effort. */
const SOURCE_ICONS: Readonly<Partial<Record<EffortSource, ReactNode>>> = {
  heart_rate: <Heart aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  power: <Zap aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  pace: <Gauge aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  rated: <Pencil aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  level: <Pencil aria-hidden="true" className="size-3" strokeWidth={2.2} />,
};

/** The legend of the sources, in the order the coach prefers them. */
const SOURCE_LEGEND: readonly { readonly name: string; readonly icon: ReactNode }[] = [
  { name: "Heart rate", icon: SOURCE_ICONS.heart_rate },
  { name: "Power", icon: SOURCE_ICONS.power },
  { name: "Pace or speed", icon: SOURCE_ICONS.pace },
  { name: "Rated by you", icon: SOURCE_ICONS.rated },
];

/** The look of the badge of an unknown effort. */
const UNKNOWN_LOOK = "border border-dashed border-zinc-400 bg-muted text-muted-foreground";

/** Said of an activity the platform gave no name. */
const NO_NAME = "no name";

/** The word for an unknown effort. */
const UNKNOWN = "Unknown";

/** What the legend shows in an outlined badge, the look of the effort that counts. */
const OUTLINED = "Outlined";

/** The source of an effort estimated from heart rate, whose badge then stands alone. */
const HEART_RATE_SOURCE: EffortSource = "heart_rate";

/** The columns of the table, shared by its header and its rows. */
const COLUMNS = "grid grid-cols-[110px_minmax(0,1fr)_80px_80px_230px_40px] items-center gap-3";

/**
 * Show the panel of the activities: its title, the fetch, and the list.
 *
 * @param props - What the panel holds.
 * @param props.fetch - The fetch of activities, shown in the header; kept apart from
 * the list, so it still works when the list cannot show its data.
 * @param props.children - The list of activities.
 * @returns The panel.
 */
export function ActivitiesPanel({
  fetch,
  children,
}: {
  readonly fetch: ReactNode;
  readonly children: ReactNode;
}) {
  return (
    <Card aria-labelledby="activities-title" className="gap-3.5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <CardTitle id="activities-title">Activities</CardTitle>
          <span className="text-xs text-muted-foreground">
            Tap an effort to rate or correct it.
          </span>
        </div>
        {fetch}
      </div>
      {children}
    </Card>
  );
}

/**
 * Show the activities and their efforts, a page at a time.
 *
 * @returns The list.
 */
export function ActivitiesTable() {
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<string | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [isSending, setSending] = useState(false);
  const [unanswered, setUnanswered] = useState<Readonly<Record<string, UnansweredTap>>>({});
  const [removed, setRemoved] = useState<Removed | null>(null);
  const [waterPoloSaved, setWaterPoloSaved] = useState<string | null>(null);
  const [removedWaterPolo, setRemovedWaterPolo] = useState<RemovedWaterPolo | null>(null);
  const forgetRemovedWaterPolo = useCallback(() => {
    setRemovedWaterPolo(null);
  }, []);
  const forgetRemoved = useCallback((activityId: string) => {
    setRemoved((shown) => (shown?.activityId === activityId ? null : shown));
  }, []);
  const listed = api.useQuery(
    "get",
    ACTIVITIES_PATH,
    { params: { query: { page } } },
    { placeholderData: keepPreviousData },
  );
  const { data } = listed;
  const isFirst = page <= 1 || isSending;

  /**
   * Show another page, its scales closed and nothing said saved.
   *
   * @param next - The page to show.
   */
  function turnTo(next: number): void {
    setOpenId(null);
    setSaved(null);
    setPage(next);
  }
  const isLast = data === undefined || page >= data.page_count || isSending;

  /**
   * Keep the last tap of an activity whose answer may have been lost, so tapping the same
   * effort again sends it under the same identifier even after its scale was closed or
   * the page turned; forget it once answered.
   *
   * @param activityId - The activity tapped.
   * @param tap - The tap left unanswered, or `null` once one was answered.
   */
  function keepUnanswered(activityId: string, tap: UnansweredTap | null): void {
    setUnanswered((kept) => {
      const others = Object.fromEntries(
        Object.entries(kept).filter(([keptId]) => keptId !== activityId),
      );
      return tap === null ? others : { ...others, [activityId]: tap };
    });
  }
  return (
    <>
      {saved !== null && (
        <span role="status" className="text-xs font-medium text-zinc-700">
          Saved for {saved.activity}: {saved.effort}/10.
        </span>
      )}
      {removed !== null && (
        <UndoRemoval key={removed.activityId} removed={removed} onDone={forgetRemoved} />
      )}
      {waterPoloSaved !== null && (
        <span role="status" className="text-xs font-medium text-zinc-700">
          {waterPoloSaved}
        </span>
      )}
      {removedWaterPolo !== null && (
        <UndoWaterPoloRemoval removed={removedWaterPolo} onDone={forgetRemovedWaterPolo} />
      )}
      {data !== undefined && (
        <AddWaterPolo
          minutes={data.water_polo_minutes}
          ranges={data.effort_bands}
          onSaved={(said) => {
            setSaved(null);
            setWaterPoloSaved(said);
          }}
        />
      )}
      {data !== undefined && <Legend ranges={data.effort_bands} />}
      {listed.isPending && <p className="m-0 text-sm text-muted-foreground">Loading activities.</p>}
      <ReadProblem read={listed} />
      {data?.total === 0 && data.water_polo.length === 0 && (
        <p className="m-0 text-sm">No activity recorded yet: fetch them from the platform.</p>
      )}
      {data !== undefined && (data.activities.length > 0 || data.water_polo.length > 0) && (
        <div className="overflow-x-auto rounded-lg border border-border">
          <div role="table" aria-label="Activities" className="flex min-w-[600px] flex-col">
            <div
              role="row"
              className={cn(
                COLUMNS,
                "border-b border-border bg-muted/50 px-3 py-2 text-xs font-semibold text-muted-foreground",
              )}
            >
              <span role="columnheader">Date</span>
              <span role="columnheader">Activity</span>
              <span role="columnheader">Duration</span>
              <span role="columnheader">Distance</span>
              <span role="columnheader">Effort</span>
              <span role="columnheader" className="sr-only">
                Remove
              </span>
            </div>
            {tableRows(data.activities, data.water_polo).map(
              ({ key, activity, waterPolo }, position) =>
                waterPolo !== undefined ? (
                  <WaterPoloRow
                    key={key}
                    session={waterPolo}
                    ranges={data.effort_bands}
                    columns={COLUMNS}
                    isFirstRow={position === 0}
                    disabled={isSending}
                    onRemoved={(gone) => {
                      setSaved(null);
                      setWaterPoloSaved(null);
                      setRemovedWaterPolo(gone);
                    }}
                    onSaved={(said) => {
                      setSaved(null);
                      setWaterPoloSaved(said);
                    }}
                  />
                ) : (
                  <ActivityRow
                    key={key}
                    activity={activity}
                    ranges={data.effort_bands}
                    isFirstRow={position === 0}
                    isOpen={openId === activity.activity_id}
                    isSending={isSending}
                    unanswered={unanswered[activity.activity_id] ?? null}
                    onUnanswered={(tap) => {
                      keepUnanswered(activity.activity_id, tap);
                    }}
                    onToggle={() => {
                      setSaved(null);
                      setOpenId(openId === activity.activity_id ? null : activity.activity_id);
                    }}
                    onSending={setSending}
                    onRemoved={(gone) => {
                      setSaved(null);
                      setOpenId(null);
                      keepUnanswered(gone.activityId, null);
                      setRemoved(gone);
                    }}
                    onSaved={(effort) => {
                      setOpenId((open) => (open === activity.activity_id ? null : open));
                      setSaved({ activity: describe(activity), effort });
                    }}
                  />
                ),
            )}
          </div>
        </div>
      )}
      {data !== undefined && data.total > 0 && (
        <nav
          aria-label="Pages of activities"
          className="flex flex-wrap items-center justify-between gap-2"
        >
          <span className="text-xs text-muted-foreground">
            {data.total} {data.total === 1 ? "activity" : "activities"}
            {data.first_day !== null && `, since ${formatDay(data.first_day)}`}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={isFirst}
              onClick={() => {
                turnTo(page - 1);
              }}
            >
              Previous
            </Button>
            <span className="text-xs text-zinc-700">
              Page {page} of {data.page_count}
            </span>
            <Button
              variant="outline"
              size="sm"
              disabled={isLast}
              onClick={() => {
                turnTo(page + 1);
              }}
            >
              Next
            </Button>
          </div>
        </nav>
      )}
    </>
  );
}

/**
 * Show the bands and the sources of an effort, above the table.
 *
 * @param props - The bands.
 * @param props.ranges - The efforts each band covers, from the API.
 * @returns The legend.
 */
function Legend({ ranges }: { readonly ranges: readonly EffortRange[] }) {
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border bg-muted/50 px-3 py-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-xs font-semibold text-zinc-700">Effort</span>
        {ranges.map((range) => (
          <Badge key={range.band} className={TINTS[range.band]}>
            {TONE_LABELS[range.band]} {range.lowest}-{range.highest}
          </Badge>
        ))}
        <Badge className={UNKNOWN_LOOK}>{UNKNOWN}</Badge>
        <span className="inline-flex items-center gap-1 text-xs text-zinc-700">
          <Badge className={cn(TINTS.moderate, OUTLINES.moderate)}>{OUTLINED}</Badge>
          the effort that counts
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5">
        <span className="text-xs font-semibold text-zinc-700">Source</span>
        {SOURCE_LEGEND.map((source) => (
          <span key={source.name} className="inline-flex items-center gap-1 text-xs text-zinc-700">
            {source.icon}
            {source.name}
          </span>
        ))}
      </div>
    </div>
  );
}

/**
 * Show one activity, its effort, and the scale to rate it when open.
 *
 * @param props - The activity.
 * @param props.activity - The activity, as listed.
 * @param props.ranges - The efforts each band covers.
 * @param props.isFirstRow - True for the first row, drawn without a top border.
 * @param props.isOpen - True while its scale is shown.
 * @param props.isSending - True while a tap of any row is sent: no scale opens or
 * closes meanwhile, so the tap's answer is always shown where it was tapped.
 * @param props.unanswered - Its last tap whose answer may have been lost, or `null`.
 * @param props.onUnanswered - Told the tap left unanswered, or `null` once one was
 * answered.
 * @param props.onToggle - Opens or closes its scale.
 * @param props.onSending - Told when a tap starts or stops being sent.
 * @param props.onRemoved - Told the activity was removed, so Undo is offered.
 * @param props.onSaved - Told the effort saved.
 * @returns The row.
 */
function ActivityRow({
  activity,
  ranges,
  isFirstRow,
  isOpen,
  isSending,
  unanswered,
  onUnanswered,
  onToggle,
  onSending,
  onRemoved,
  onSaved,
}: {
  readonly activity: ListedActivity;
  readonly ranges: readonly EffortRange[];
  readonly isFirstRow: boolean;
  readonly isOpen: boolean;
  readonly isSending: boolean;
  readonly unanswered: UnansweredTap | null;
  readonly onUnanswered: (tap: UnansweredTap | null) => void;
  readonly onToggle: () => void;
  readonly onSending: (isSending: boolean) => void;
  readonly onRemoved: (removed: Removed) => void;
  readonly onSaved: (effort: number) => void;
}) {
  const isUndoing = useIsUndoing();
  const day = activity.start_local.slice(0, 10);
  const { effort } = activity;
  const band = effort === null ? undefined : bandOf(effort, ranges);
  const isKnown = band !== undefined && effort !== null;
  const badge = (
    <Badge className={cn("gap-1", isKnown ? cn(TINTS[band], OUTLINES[band]) : UNKNOWN_LOOK)}>
      {isKnown && SOURCE_ICONS[activity.effort_source]}
      {isKnown ? `${TONE_LABELS[band]} ${String(effort)}` : UNKNOWN}
    </Badge>
  );
  const said = isKnown
    ? `${TONE_LABELS[band]} ${String(effort)} of 10, ${SOURCE_NAMES[activity.effort_source]}, counts`
    : "effort unknown";
  const heartRate = activity.heart_rate_effort;
  const isHeartRateApart = heartRate !== null && activity.effort_source !== HEART_RATE_SOURCE;
  return (
    <div
      className={cn(!isFirstRow && "border-t border-border", isOpen ? "bg-muted/50" : "bg-card")}
    >
      <div role="row" className={cn(COLUMNS, "px-3 py-2 text-[13px]")}>
        <span role="cell" className="text-zinc-700">
          {formatShortDay(day)}
        </span>
        <span role="cell" className="truncate font-medium">
          {nameOf(activity)}
        </span>
        <span role="cell" className="text-zinc-700">
          {formatMinutes(activity.duration_minutes)}
        </span>
        <span role="cell" className="text-zinc-700">
          {activity.distance_km === null ? "-" : formatKilometres(activity.distance_km)}
        </span>
        <span role="cell" className="flex flex-wrap items-center gap-1.5">
          {activity.rateable ? (
            <button
              type="button"
              aria-label={`${describe(activity)}: ${said}. ${isKnown ? "Change it" : "Rate it"}`}
              aria-expanded={isOpen}
              disabled={isSending}
              onClick={onToggle}
              className="flex min-h-8 cursor-pointer items-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {badge}
            </button>
          ) : (
            <span
              title="Another activity of this sport that day, or a mixed sport: it cannot be rated yet"
              className="flex min-h-8 items-center"
            >
              <span className="sr-only">{`${said}:`}</span>
              {badge}
            </span>
          )}
          {isHeartRateApart && (
            <Badge
              title={`Heart rate: ${TONE_LABELS[heartRate.band]} ${String(heartRate.effort)} of 10, does not count`}
              className={cn("gap-1", TINTS[heartRate.band])}
            >
              <span className="sr-only">Heart rate, does not count:</span>
              {SOURCE_ICONS[HEART_RATE_SOURCE]}
              {`${TONE_LABELS[heartRate.band]} ${String(heartRate.effort)}`}
            </Badge>
          )}
        </span>
        <span role="cell">
          <RemoveActivity
            activityId={activity.activity_id}
            label={describe(activity)}
            disabled={isSending || isUndoing}
            onRemoved={onRemoved}
          />
        </span>
      </div>
      {isOpen && activity.rateable && (
        <div role="row">
          <div role="cell">
            <EffortScale
              activity={activity}
              current={isKnown ? effort : null}
              ranges={ranges}
              unanswered={unanswered}
              onUnanswered={onUnanswered}
              onSending={onSending}
              onSaved={onSaved}
            />
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * Show the ten efforts of the scale for one activity, and record the one tapped.
 *
 * @param props - The activity.
 * @param props.activity - The activity, as listed.
 * @param props.current - The effort it counts now, highlighted; `null` when unknown.
 * @param props.ranges - The efforts each band covers.
 * @param props.unanswered - The activity's last tap whose answer may have been lost, kept
 * by the table, or `null`.
 * @param props.onUnanswered - Told the tap left unanswered, or `null` once one was
 * answered.
 * @param props.onSending - Told when a tap starts or stops being sent.
 * @param props.onSaved - Told the effort saved.
 * @returns The scale.
 */
function EffortScale({
  activity,
  current,
  ranges,
  unanswered,
  onUnanswered,
  onSending,
  onSaved,
}: {
  readonly activity: ListedActivity;
  readonly current: number | null;
  readonly ranges: readonly EffortRange[];
  readonly unanswered: UnansweredTap | null;
  readonly onUnanswered: (tap: UnansweredTap | null) => void;
  readonly onSending: (isSending: boolean) => void;
  readonly onSaved: (effort: number) => void;
}) {
  const queryClient = useQueryClient();
  const [tap, setTap] = useState<Tap | null>(null);
  const rate = api.useMutation("post", EFFORTS_PATH, {
    onSuccess: readAgain,
    onError: notRated,
  });

  /**
   * Say what was saved, then read again what the recorded effort changes: the
   * activities, which show the effort that counts now, the facts and the week, whose
   * checks read the facts, and the debrief question, which no longer asks about it.
   *
   * @param answer - The fact recorded, holding the effort saved.
   */
  function readAgain(answer: RatedEffort): void {
    onUnanswered(null);
    if (answer.fact.effort !== null) {
      onSaved(answer.fact.effort);
    }
    for (const path of [
      ACTIVITIES_PATH,
      FACTS_PATH,
      WEEK_PATH,
      TODAY_PATH,
      WEEK_REPLANS_LATEST_PATH,
    ]) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  }

  /**
   * Keep a tap whose failure may pass, so the same effort tapped again goes under its
   * identifier; forget it after a refusal. Read the activities again when the tap no
   * longer fits them: the activity is out of reach of a rating, or the tap's effort was
   * removed.
   *
   * @param error - Why the tap was not rated.
   * @param sent - What was sent.
   * @param sent.body - The tap.
   */
  function notRated(error: unknown, sent: { body: EffortTap }): void {
    onUnanswered(
      isLasting(error)
        ? null
        : {
            tapId: sent.body.tap_id,
            effort: sent.body.effort,
            seenEffort: activity.effort,
            seenSource: activity.effort_source,
          },
    );
    const isOutdated = isNotFound(error) || isConflict(error);
    if (isOutdated) {
      void queryClient.invalidateQueries({ queryKey: ["get", ACTIVITIES_PATH] });
    }
  }

  /**
   * Record an effort tapped. The same effort tapped again after a failure that may pass
   * is sent under the same identifier, even once the scale was closed and opened again,
   * so a first send whose answer was lost is not recorded twice; after a refusal, or
   * once the activity is listed with an effort neither seen when the tap failed nor its
   * own, a new tap is drawn.
   *
   * @param value - The effort tapped.
   */
  function send(value: number): void {
    const isListedUnchanged =
      unanswered !== null &&
      activity.effort === unanswered.seenEffort &&
      activity.effort_source === unanswered.seenSource;
    const isListedAsTapped =
      unanswered !== null &&
      activity.effort === unanswered.effort &&
      activity.effort_source === RATED;
    const isRetry =
      unanswered !== null && unanswered.effort === value && (isListedUnchanged || isListedAsTapped);
    const sent: Tap = isRetry ? unanswered : { tapId: newClientId(), effort: value };
    setTap(sent);
    rate.mutate({
      body: { tap_id: sent.tapId, activity_id: activity.activity_id, effort: sent.effort },
    });
  }
  const isPending = rate.isPending;
  useEffect(() => {
    onSending(isPending);
  }, [isPending, onSending]);
  useEffect(
    () => () => {
      onSending(false);
    },
    [onSending],
  );
  const picked = rate.isError ? current : (tap?.effort ?? current);
  const efforts = ranges.flatMap((range) =>
    Array.from({ length: range.highest - range.lowest + 1 }, (_, offset) => ({
      value: range.lowest + offset,
      band: range.band,
    })),
  );
  return (
    <div className="flex flex-col gap-1.5 px-3 pt-1 pb-3">
      <span className="text-xs text-zinc-700">How hard did it feel, from 1 to 10?</span>
      <div
        className="grid max-w-[460px] gap-1"
        style={{ gridTemplateColumns: `repeat(${String(efforts.length)}, minmax(0, 1fr))` }}
      >
        {efforts.map((item) => {
          const isPicked = item.value === picked;
          return (
            <button
              key={item.value}
              type="button"
              aria-pressed={isPicked}
              aria-label={`Effort ${String(item.value)} of 10, ${TONE_LABELS[item.band]}`}
              disabled={rate.isPending}
              onClick={() => {
                send(item.value);
              }}
              className={cn(
                "h-8 rounded-md text-[13px] font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring",
                isPicked ? cn(SOLIDS[item.band], "font-bold") : TINTS[item.band],
              )}
            >
              {item.value}
            </button>
          );
        })}
      </div>
      {rate.isError && <ProblemMessage error={rate.error} />}
    </div>
  );
}

/**
 * Find the band an effort falls in, as the coach counts it.
 *
 * @param effort - The effort.
 * @param ranges - The efforts each band covers, from the API.
 * @returns The band, or `undefined` when no band covers it.
 */
function bandOf(effort: number, ranges: readonly EffortRange[]): Band | undefined {
  return ranges.find((range) => range.lowest <= effort && effort <= range.highest)?.band;
}

/**
 * Describe an activity in a few words: its name and its day.
 *
 * @param activity - The activity.
 * @returns The description, such as "Indoor ride, Thursday 26 November".
 */
function describe(activity: ListedActivity): string {
  return `${nameOf(activity)}, ${formatDay(activity.start_local.slice(0, 10))}`;
}

/**
 * Name an activity by its name on the platform; one the platform gave no name is named
 * by its sport key, said to have no name.
 *
 * @param activity - The activity.
 * @returns The name.
 */
function nameOf(activity: ListedActivity): string {
  return activity.name ?? `${activity.sport} (${NO_NAME})`;
}
