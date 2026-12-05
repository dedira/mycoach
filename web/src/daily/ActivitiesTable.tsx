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
import { useCallback, useState } from "react";

import { ACTIVITIES_PATH, api, EFFORTS_PATH } from "@/api/client";
import { newClientId } from "@/api/clientId";
import { isConflict, isNotFound } from "@/api/errors";
import { isLasting } from "@/api/jobs";
import type { components } from "@/api/schema";
import { ReadProblem } from "@/components/ReadProblem";
import { OUTLINES, SOLIDS, TINTS } from "@/components/EffortBadge";
import { useToneNames } from "@/components/messages";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { type Formats, useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";
import { cn } from "@/lib/utils";
import { sportName, useSportNames } from "@/sports";

import { type Removed, RemoveActivity, UndoRemoval } from "./ActivityRemoval";
import { bandOf, effortsOf, RATED, UNKNOWN_LOOK } from "./effortBands";
import { ACTIVITIES_MESSAGES, EFFORT_SOURCE_NAMES } from "./messages/activities";
import { EFFORT_MESSAGES } from "./messages/effort";
import { useReadAgain } from "./tableReads";
import { tableRows } from "./tableRows";
import { useIsTableWriting } from "./tableWrites";
import { AddWaterPolo, WaterPoloRow } from "./WaterPolo";
import { useWaterPoloLines } from "./WaterPoloLines";

type ListedActivity = components["schemas"]["ListedActivity"];
type EffortRange = components["schemas"]["EffortRange"];
type EffortSource = ListedActivity["effort_source"];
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

/** An effort tapped, with the identifier it is sent under. */
interface Tap {
  /** Identifier drawn for the tap, kept to send the same tap again. */
  readonly tapId: string;
  /** The effort tapped. */
  readonly effort: number;
}

/** The icon of each source of a known effort. */
const SOURCE_ICONS: Readonly<Partial<Record<EffortSource, ReactNode>>> = {
  heart_rate: <Heart aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  power: <Zap aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  pace: <Gauge aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  rated: <Pencil aria-hidden="true" className="size-3" strokeWidth={2.2} />,
  level: <Pencil aria-hidden="true" className="size-3" strokeWidth={2.2} />,
};

/** A source in the legend, as the texts of the activities table name it. */
type LegendName = "heartRate" | "power" | "pace" | "rated";

/** The legend of the sources, in the order the coach prefers them. */
const SOURCE_LEGEND: readonly { readonly name: LegendName; readonly icon: ReactNode }[] = [
  { name: "heartRate", icon: SOURCE_ICONS.heart_rate },
  { name: "power", icon: SOURCE_ICONS.power },
  { name: "pace", icon: SOURCE_ICONS.pace },
  { name: "rated", icon: SOURCE_ICONS.rated },
];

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
  const messages = useMessages(ACTIVITIES_MESSAGES);
  return (
    <Card aria-labelledby="activities-title" className="gap-3.5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <CardTitle id="activities-title">{messages.title}</CardTitle>
          <span className="text-xs text-muted-foreground">{messages.hint}</span>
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
  const { formatDay } = useFormat();
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const unnamed = useUnnamed();
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<string | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [unanswered, setUnanswered] = useState<Readonly<Record<string, UnansweredTap>>>({});
  const [removed, setRemoved] = useState<Removed | null>(null);
  const isWriting = useIsTableWriting();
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
  const lines = useWaterPoloLines({
    sessions: data?.water_polo,
    readAt: listed.dataUpdatedAt,
    isOtherPage: listed.isPlaceholderData,
  });
  const isFirst = page <= 1 || isWriting;

  /**
   * Show another page, its scales closed and nothing said saved.
   *
   * @param next - The page to show.
   */
  function turnTo(next: number): void {
    setOpenId(null);
    setSaved(null);
    lines.clear();
    setPage(next);
  }
  const isLast = data === undefined || page >= data.page_count || isWriting;

  /** Close an open effort scale and stop saying an effort was saved, once water-polo changed. */
  function afterWaterPolo(): void {
    setOpenId(null);
    setSaved(null);
  }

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
          {messages.savedFor(saved.activity, saved.effort)}
        </span>
      )}
      {removed !== null && (
        <UndoRemoval key={removed.activityId} removed={removed} onDone={forgetRemoved} />
      )}
      {lines.lines}
      {data !== undefined && (
        <AddWaterPolo
          disabled={isWriting}
          minutes={data.water_polo_minutes}
          ranges={data.effort_bands}
          onSaved={(said, sessionId) => {
            afterWaterPolo();
            lines.added(said, sessionId);
          }}
        />
      )}
      {data !== undefined && <Legend ranges={data.effort_bands} />}
      {listed.isPending && <p className="m-0 text-sm text-muted-foreground">{messages.loading}</p>}
      <ReadProblem read={listed} />
      {data?.total === 0 && data.water_polo.length === 0 && (
        <p className="m-0 text-sm">{messages.empty}</p>
      )}
      {data !== undefined && (data.activities.length > 0 || data.water_polo.length > 0) && (
        <div className="overflow-x-auto rounded-lg border border-border">
          <div role="table" aria-label={messages.table} className="flex min-w-[600px] flex-col">
            <div
              role="row"
              className={cn(
                COLUMNS,
                "border-b border-border bg-muted/50 px-3 py-2 text-xs font-semibold text-muted-foreground",
              )}
            >
              <span role="columnheader">{messages.date}</span>
              <span role="columnheader">{messages.activity}</span>
              <span role="columnheader">{messages.duration}</span>
              <span role="columnheader">{messages.distance}</span>
              <span role="columnheader">{messages.effort}</span>
              <span role="columnheader" className="sr-only">
                {messages.remove}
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
                    disabled={isWriting}
                    onRemoved={(gone) => {
                      afterWaterPolo();
                      lines.removed(gone);
                    }}
                    onAlreadyRemoved={(label) => {
                      afterWaterPolo();
                      lines.alreadyRemoved(label);
                    }}
                    onSaved={(said) => {
                      afterWaterPolo();
                      lines.saved(said);
                    }}
                  />
                ) : (
                  <ActivityRow
                    key={key}
                    activity={activity}
                    ranges={data.effort_bands}
                    isFirstRow={position === 0}
                    isOpen={openId === activity.activity_id}
                    isWriting={isWriting}
                    unanswered={unanswered[activity.activity_id] ?? null}
                    onUnanswered={(tap) => {
                      keepUnanswered(activity.activity_id, tap);
                    }}
                    onToggle={() => {
                      setSaved(null);
                      lines.clear();
                      setOpenId(openId === activity.activity_id ? null : activity.activity_id);
                    }}
                    onRemoved={(gone) => {
                      setSaved(null);
                      lines.clear();
                      setOpenId(null);
                      keepUnanswered(gone.activityId, null);
                      setRemoved(gone);
                    }}
                    onSaved={(effort) => {
                      setOpenId((open) => (open === activity.activity_id ? null : open));
                      lines.clear();
                      setSaved({
                        activity: describe(activity, formatDay, unnamed),
                        effort,
                      });
                    }}
                  />
                ),
            )}
          </div>
        </div>
      )}
      {data !== undefined && data.total > 0 && (
        <nav
          aria-label={messages.pages}
          className="flex flex-wrap items-center justify-between gap-2"
        >
          <span className="text-xs text-muted-foreground">
            {messages.count(data.total, data.first_day === null ? null : formatDay(data.first_day))}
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
              {messages.previous}
            </Button>
            <span className="text-xs text-zinc-700">{messages.page(page, data.page_count)}</span>
            <Button
              variant="outline"
              size="sm"
              disabled={isLast}
              onClick={() => {
                turnTo(page + 1);
              }}
            >
              {messages.next}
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
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const { unknown } = useMessages(EFFORT_MESSAGES);
  const toneNames = useToneNames();
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border bg-muted/50 px-3 py-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-xs font-semibold text-zinc-700">{messages.effort}</span>
        {ranges.map((range) => (
          <Badge key={range.band} className={TINTS[range.band]}>
            {toneNames[range.band]} {range.lowest}-{range.highest}
          </Badge>
        ))}
        <Badge className={UNKNOWN_LOOK}>{unknown}</Badge>
        <span className="inline-flex items-center gap-1 text-xs text-zinc-700">
          <Badge className={cn(TINTS.moderate, OUTLINES.moderate)}>{messages.outlined}</Badge>
          {messages.effortThatCounts}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5">
        <span className="text-xs font-semibold text-zinc-700">{messages.source}</span>
        {SOURCE_LEGEND.map((source) => (
          <span key={source.name} className="inline-flex items-center gap-1 text-xs text-zinc-700">
            {source.icon}
            {messages[source.name]}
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
 * @param props.isWriting - True while any write of the table is sent: no scale opens or
 * closes and nothing else is written meanwhile, so each answer is shown where it was
 * asked.
 * @param props.unanswered - Its last tap whose answer may have been lost, or `null`.
 * @param props.onUnanswered - Told the tap left unanswered, or `null` once one was
 * answered.
 * @param props.onToggle - Opens or closes its scale.
 * @param props.onRemoved - Told the activity was removed, so Undo is offered.
 * @param props.onSaved - Told the effort saved.
 * @returns The row.
 */
function ActivityRow({
  activity,
  ranges,
  isFirstRow,
  isOpen,
  isWriting,
  unanswered,
  onUnanswered,
  onToggle,
  onRemoved,
  onSaved,
}: {
  readonly activity: ListedActivity;
  readonly ranges: readonly EffortRange[];
  readonly isFirstRow: boolean;
  readonly isOpen: boolean;
  readonly isWriting: boolean;
  readonly unanswered: UnansweredTap | null;
  readonly onUnanswered: (tap: UnansweredTap | null) => void;
  readonly onToggle: () => void;
  readonly onRemoved: (removed: Removed) => void;
  readonly onSaved: (effort: number) => void;
}) {
  const { formatDay, formatKilometres, formatMinutes, formatShortDay } = useFormat();
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const unnamed = useUnnamed();
  const efforts = useMessages(EFFORT_MESSAGES);
  const toneNames = useToneNames();
  const sourceNames = useMessages(EFFORT_SOURCE_NAMES);
  const label = describe(activity, formatDay, unnamed);
  const day = activity.start_local.slice(0, 10);
  const { effort } = activity;
  const band = effort === null ? undefined : bandOf(effort, ranges);
  const isKnown = band !== undefined && effort !== null;
  const badge = (
    <Badge className={cn("gap-1", isKnown ? cn(TINTS[band], OUTLINES[band]) : UNKNOWN_LOOK)}>
      {isKnown && SOURCE_ICONS[activity.effort_source]}
      {isKnown ? `${toneNames[band]} ${String(effort)}` : efforts.unknown}
    </Badge>
  );
  const said = isKnown
    ? efforts.counted(toneNames[band], effort, sourceNames[activity.effort_source])
    : efforts.unknownSaid;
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
          {nameOf(activity, unnamed)}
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
              aria-label={messages.rateLabel(label, said, isKnown)}
              aria-expanded={isOpen}
              disabled={isWriting}
              onClick={onToggle}
              className="flex min-h-8 cursor-pointer items-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {badge}
            </button>
          ) : (
            <span title={messages.unrateable} className="flex min-h-8 items-center">
              <span className="sr-only">{messages.unrateableSaid(said)}</span>
              {badge}
            </span>
          )}
          {isHeartRateApart && (
            <Badge
              title={messages.heartRateTitle(toneNames[heartRate.band], heartRate.effort)}
              className={cn("gap-1", TINTS[heartRate.band])}
            >
              <span className="sr-only">{messages.heartRateApart}</span>
              {SOURCE_ICONS[HEART_RATE_SOURCE]}
              {`${toneNames[heartRate.band]} ${String(heartRate.effort)}`}
            </Badge>
          )}
        </span>
        <span role="cell">
          <RemoveActivity
            activityId={activity.activity_id}
            label={label}
            disabled={isWriting}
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
              disabled={isWriting}
              onUnanswered={onUnanswered}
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
 * @param props.disabled - True while a write of the table, this tap included, is sent.
 * @param props.onUnanswered - Told the tap left unanswered, or `null` once one was
 * answered.
 * @param props.onSaved - Told the effort saved.
 * @returns The scale.
 */
function EffortScale({
  activity,
  current,
  ranges,
  unanswered,
  disabled,
  onUnanswered,
  onSaved,
}: {
  readonly activity: ListedActivity;
  readonly current: number | null;
  readonly ranges: readonly EffortRange[];
  readonly unanswered: UnansweredTap | null;
  readonly disabled: boolean;
  readonly onUnanswered: (tap: UnansweredTap | null) => void;
  readonly onSaved: (effort: number) => void;
}) {
  const queryClient = useQueryClient();
  const readRatingAgain = useReadAgain();
  const messages = useMessages(EFFORT_MESSAGES);
  const toneNames = useToneNames();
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
    readRatingAgain();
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
  const picked = rate.isError ? current : (tap?.effort ?? current);
  const efforts = effortsOf(ranges);
  return (
    <div className="flex flex-col gap-1.5 px-3 pt-1 pb-3">
      <span className="text-xs text-zinc-700">{messages.scaleQuestion}</span>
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
              aria-label={messages.scaleEffort(item.value, toneNames[item.band])}
              disabled={disabled}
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
 * Describe an activity in a few words: its name and its day.
 *
 * @param activity - The activity.
 * @param formatDay - How the app's language writes a day.
 * @param unnamed - How the app's language names an activity without a name, by its sport.
 * @returns The description, such as "Indoor ride, Thursday 26 November".
 */
function describe(
  activity: ListedActivity,
  formatDay: Formats["formatDay"],
  unnamed: (sport: string) => string,
): string {
  return `${nameOf(activity, unnamed)}, ${formatDay(activity.start_local.slice(0, 10))}`;
}

/**
 * Read how an activity without a name is named, by its sport in the language of the app.
 *
 * @returns The namer, such as "Running (no name)".
 */
function useUnnamed(): (sport: string) => string {
  const { unnamed } = useMessages(ACTIVITIES_MESSAGES);
  const sportNames = useSportNames();
  return (sport) => unnamed(sportName(sport, sportNames));
}

/**
 * Name an activity by its name on the platform; one the platform gave no name is named
 * by its sport key, said to have no name.
 *
 * @param activity - The activity.
 * @param unnamed - How the app's language names an activity without a name, by its sport.
 * @returns The name.
 */
function nameOf(activity: ListedActivity, unnamed: (sport: string) => string): string {
  return activity.name ?? unnamed(activity.sport);
}
