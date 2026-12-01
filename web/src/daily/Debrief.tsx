/**
 * The debrief: the activities whose effort is unknown, each with the ten efforts of the
 * scale coloured by their band, and the single question with its example answer. A tap
 * records the effort at once, without a model; what is due today, the facts and the
 * week are then read again, so the rated activity leaves the debrief.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, EFFORTS_PATH, FACTS_PATH, TODAY_PATH, WEEK_PATH } from "@/api/client";
import { newClientId } from "@/api/clientId";
import { isConflict, isNotFound } from "@/api/errors";
import { isLasting } from "@/api/jobs";
import type { components } from "@/api/schema";
import { EffortBadge, SOLIDS, TINTS, TONE_LABELS } from "@/components/EffortBadge";
import { ProblemMessage } from "@/components/ProblemMessage";
import { formatDay, formatKilometres, formatMinutes } from "@/format";
import { cn } from "@/lib/utils";

type DueToday = components["schemas"]["DueToday"];
type SessionLoad = components["schemas"]["SessionLoad"];
type EffortRange = components["schemas"]["EffortRange"];
type RatedEffort = components["schemas"]["RatedEffort"];

/** An effort saved, said once its activity left the debrief. */
interface Saved {
  /** The activity, as the debrief described it. */
  readonly activity: string;
  /** The effort saved. */
  readonly effort: number;
  /** Its band. */
  readonly band: EffortRange["band"];
}

/** An effort tapped, with the identifier it is sent under. */
interface Tap {
  /** Identifier drawn for the tap, kept to send the same tap again. */
  readonly tapId: string;
  /** The effort tapped. */
  readonly effort: number;
}

/** The measure named for each source of an effort the coach estimated. */
const ESTIMATE_MEASURES: Partial<Record<SessionLoad["effort_source"], string>> = {
  heart_rate: "heart rate",
  power: "power",
  pace: "pace",
};

/** Said for an activity whose sport the source did not give. */
const SPORT_UNKNOWN = "sport unknown";

/**
 * Show the debrief.
 *
 * @param props - What is due today.
 * @param props.due - The debrief and the efforts each band covers.
 * @returns The debrief.
 */
export function Debrief({ due }: { readonly due: DueToday }) {
  const { debrief, effort_bands: ranges } = due;
  const days = due.summary.short.days;
  const { ask } = debrief;
  const hasUnreachable = debrief.cannot_reach.length > 0;
  const hasEstimated = debrief.estimated.length > 0;
  const hasNothing = ask === null && !hasUnreachable && !hasEstimated;
  const [saved, setSaved] = useState<Saved | null>(null);
  return (
    <>
      {saved !== null && (
        <span role="status" className="flex items-center gap-2 text-xs font-medium text-zinc-700">
          Saved for {saved.activity}: {saved.effort}/10 <EffortBadge tone={saved.band} />
        </span>
      )}
      {hasNothing && (
        <p className="m-0 text-sm">
          Nothing to debrief: no activity of the last {days} days to ask about.
        </p>
      )}
      {ask !== null && (
        <>
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm text-zinc-700">{ask.question}.</span>
          </div>
          <Legend ranges={ranges} />
          {debrief.to_ask.map((session, position) => (
            <Rating
              key={
                session.activity_id ?? `${session.day}-${String(session.sport)}-${String(position)}`
              }
              session={session}
              ranges={ranges}
              words={debrief.answer_words}
              onSaved={setSaved}
            />
          ))}
          <p className="m-0 text-xs text-muted-foreground">
            Or answer in the chat, for example: <q>{ask.example_answer}</q>
          </p>
        </>
      )}
      {hasEstimated && (
        <div role="group" aria-labelledby="estimated-title" className="flex flex-col gap-2">
          <span id="estimated-title" className="text-sm font-semibold">
            Estimated efforts
          </span>
          <span className="text-xs text-muted-foreground">
            Not asked: the coach estimated these from heart rate, power or pace. Tap an effort to
            correct one.
          </span>
          {ask === null && <Legend ranges={ranges} />}
          {debrief.estimated.map((session, position) => (
            <Rating
              key={session.activity_id ?? `estimated-${String(position)}`}
              session={session}
              ranges={ranges}
              words={debrief.answer_words}
              onSaved={setSaved}
            />
          ))}
        </div>
      )}
      {hasUnreachable && (
        <div className="flex flex-col gap-1.5">
          <span className="text-sm font-semibold">Not asked yet</span>
          <span className="text-xs text-muted-foreground">
            An answer cannot be tied to these yet: the same sport twice that day, a mixed sport, or
            a sport the source did not give.
          </span>
          <ul className="m-0 list-none p-0 text-sm">
            {debrief.cannot_reach.map((session, position) => {
              const estimate = estimateOf(session, ranges);
              return (
                <li key={session.activity_id ?? position}>
                  {describe(session, {})}
                  {estimate !== null &&
                    `, estimated from ${estimate.measure} ${String(estimate.effort)}/10 (${String(estimate.lowest)}-${String(estimate.highest)})`}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </>
  );
}

/**
 * Show the bands above the efforts, each as wide as the efforts it covers.
 *
 * @param props - The bands.
 * @param props.ranges - The efforts each band covers, from the API.
 * @returns The legend.
 */
function Legend({ ranges }: { readonly ranges: readonly EffortRange[] }) {
  const columns = ranges.map((range) => `${String(range.highest - range.lowest + 1)}fr`).join(" ");
  return (
    <div aria-hidden="true" className="grid gap-1" style={{ gridTemplateColumns: columns }}>
      {ranges.map((range) => (
        <span
          key={range.band}
          className={cn("rounded py-0.5 text-center text-[11px] font-semibold", TINTS[range.band])}
        >
          {TONE_LABELS[range.band]} {range.lowest}-{range.highest}
        </span>
      ))}
    </div>
  );
}

/**
 * Show one activity and its ten efforts to tap.
 *
 * @param props - The activity.
 * @param props.session - Its load.
 * @param props.ranges - The efforts each band covers.
 * @param props.words - The athlete's word for each sport family.
 * @param props.onSaved - Told what was saved, so the debrief still says it once the
 * rated activity left it.
 * @returns The rating.
 */
function Rating({
  session,
  ranges,
  words,
  onSaved,
}: {
  readonly session: SessionLoad;
  readonly ranges: readonly EffortRange[];
  readonly words: DueToday["debrief"]["answer_words"];
  readonly onSaved: (saved: Saved) => void;
}) {
  const queryClient = useQueryClient();
  const [tap, setTap] = useState<Tap | null>(null);
  const rate = api.useMutation("post", EFFORTS_PATH, {
    onSuccess: readAgain,
    onError: readDueAgain,
  });

  /**
   * Read what is due again when the tap no longer fits it: the activity is out of reach
   * of a rating, or the tap's effort was removed, so the debrief shows what holds now.
   *
   * @param error - Why the tap was refused.
   */
  function readDueAgain(error: unknown): void {
    const isOutdated = isNotFound(error) || isConflict(error);
    if (isOutdated) {
      void queryClient.invalidateQueries({ queryKey: ["get", TODAY_PATH] });
    }
  }

  /**
   * Say what was saved, then read again what the recorded effort changes: what is due,
   * the facts and the week, whose checks read the facts.
   *
   * @param answer - The fact recorded, holding the effort saved.
   */
  function readAgain(answer: RatedEffort): void {
    const value = answer.fact.effort;
    const band = efforts.find((item) => item.value === value)?.band;
    if (value !== null && band !== undefined) {
      onSaved({ activity: describe(session, words), effort: value, band });
    }
    void queryClient.invalidateQueries({ queryKey: ["get", TODAY_PATH] });
    void queryClient.invalidateQueries({ queryKey: ["get", FACTS_PATH] });
    void queryClient.invalidateQueries({ queryKey: ["get", WEEK_PATH] });
  }

  /**
   * Record an effort tapped. The same effort tapped again after a failure that may pass
   * is sent under the same identifier, so a first send whose answer was lost is not
   * recorded twice; after a refusal, a new tap is drawn.
   *
   * @param value - The effort tapped.
   */
  function send(value: number): void {
    if (session.activity_id === null) {
      return;
    }
    const isRetry = rate.isError && !isLasting(rate.error) && tap?.effort === value;
    const sent: Tap = isRetry ? tap : { tapId: newClientId(), effort: value };
    setTap(sent);
    rate.mutate({
      body: { tap_id: sent.tapId, activity_id: session.activity_id, effort: sent.effort },
    });
  }
  const effort = tap?.effort ?? null;
  const estimate = estimateOf(session, ranges);
  const isRated = effort !== null;
  const isLocked = rate.isPending || rate.isSuccess || session.activity_id === null;
  const efforts = ranges.flatMap((range) =>
    Array.from({ length: range.highest - range.lowest + 1 }, (_, offset) => ({
      value: range.lowest + offset,
      band: range.band,
    })),
  );
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm font-semibold">{describe(session, words)}</span>
      {estimate !== null && (
        <span className="flex items-center gap-2 text-xs text-zinc-700">
          Estimated from {estimate.measure}: {estimate.effort}/10{" "}
          <EffortBadge tone={estimate.band} /> ({estimate.lowest}-{estimate.highest})
        </span>
      )}
      <div
        className="grid gap-1"
        style={{ gridTemplateColumns: `repeat(${String(efforts.length)}, minmax(0, 1fr))` }}
      >
        {efforts.map((item) => {
          const isPicked = item.value === effort;
          const isDimmed = isRated && !isPicked;
          return (
            <button
              key={item.value}
              type="button"
              aria-pressed={isPicked}
              aria-label={`Effort ${String(item.value)} of 10, ${item.band}`}
              disabled={isLocked}
              onClick={() => {
                send(item.value);
              }}
              className={cn(
                "h-9 rounded-md text-[13px] font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring",
                isPicked ? cn(SOLIDS[item.band], "font-bold") : TINTS[item.band],
                isDimmed && "opacity-55",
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

/** An effort the coach estimated from an activity's measures, as shown. */
interface Estimate {
  /** The measure it was estimated from. */
  readonly measure: string;
  /** The effort counted, the middle of its band. */
  readonly effort: number;
  /** Its band. */
  readonly band: EffortRange["band"];
  /** Lowest effort of the band. */
  readonly lowest: number;
  /** Highest effort of the band. */
  readonly highest: number;
}

/**
 * Find the effort the coach estimated for an activity from its measures.
 *
 * @param session - The activity's load.
 * @param ranges - The efforts each band covers.
 * @returns The estimate, or `null` when the effort was not estimated by the coach.
 */
function estimateOf(session: SessionLoad, ranges: readonly EffortRange[]): Estimate | null {
  const { effort, lowest_effort: lowest, highest_effort: highest } = session;
  const measure = ESTIMATE_MEASURES[session.effort_source];
  if (measure === undefined || effort === null || lowest === null || highest === null) {
    return null;
  }
  const band = ranges.find((range) => range.lowest <= effort && effort <= range.highest)?.band;
  return band === undefined ? null : { measure, effort, band, lowest, highest };
}

/**
 * Describe one activity in a line.
 *
 * @param session - The activity's load.
 * @param words - The athlete's word for each sport family an answer can reach.
 * @returns Its day, sport, and the duration and distance when known.
 */
function describe(session: SessionLoad, words: DueToday["debrief"]["answer_words"]): string {
  const sport = session.sport ?? SPORT_UNKNOWN;
  const word = session.sport_family === null ? undefined : words[session.sport_family];
  const parts = [formatDay(session.day), word === undefined ? sport : `${word} (${sport})`];
  if (session.duration_minutes !== null) {
    parts.push(formatMinutes(session.duration_minutes));
  }
  if (session.distance_km !== null) {
    parts.push(formatKilometres(session.distance_km));
  }
  return parts.join(", ");
}
