/**
 * The debrief: the activities whose effort is unknown, each with the ten efforts of the
 * scale coloured by their band, and the single question with its example answer.
 * Rating in one tap has no route yet: a tap is kept on screen only and marked mock.
 */
import { useState } from "react";

import type { components } from "@/api/schema";
import { MockTag } from "@/components/MockTag";
import { EffortBadge, SOLIDS, TINTS, TONE_LABELS } from "@/components/EffortBadge";
import { formatDay, formatKilometres, formatMinutes } from "@/format";
import { cn } from "@/lib/utils";

type DueToday = components["schemas"]["DueToday"];
type SessionLoad = components["schemas"]["SessionLoad"];
type EffortRange = components["schemas"]["EffortRange"];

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
  const hasNothing = ask === null && !hasUnreachable;
  return (
    <>
      {hasNothing && (
        <p className="m-0 text-sm">
          Nothing to debrief: no activity of the last {days} days to ask about.
        </p>
      )}
      {ask !== null && (
        <>
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm text-zinc-700">{ask.question}.</span>
            <MockTag missing="no route records an effort tapped from the debrief yet (AC-308)" />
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
            />
          ))}
          <p className="m-0 text-xs text-muted-foreground">
            Or answer in the chat, for example: <q>{ask.example_answer}</q>
          </p>
        </>
      )}
      {hasUnreachable && (
        <div className="flex flex-col gap-1.5">
          <span className="text-sm font-semibold">Not asked yet</span>
          <span className="text-xs text-muted-foreground">
            An answer cannot be tied to these yet: the same sport twice that day, a mixed sport, or
            a sport the source did not give.
          </span>
          <ul className="m-0 list-none p-0 text-sm">
            {debrief.cannot_reach.map((session, position) => (
              <li key={session.activity_id ?? position}>{describe(session, {})}</li>
            ))}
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
 * @returns The rating.
 */
function Rating({
  session,
  ranges,
  words,
}: {
  readonly session: SessionLoad;
  readonly ranges: readonly EffortRange[];
  readonly words: DueToday["debrief"]["answer_words"];
}) {
  const [effort, setEffort] = useState<number | null>(null);
  const isRated = effort !== null;
  const efforts = ranges.flatMap((range) =>
    Array.from({ length: range.highest - range.lowest + 1 }, (_, offset) => ({
      value: range.lowest + offset,
      band: range.band,
    })),
  );
  const picked = efforts.find((item) => item.value === effort);
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm font-semibold">{describe(session, words)}</span>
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
              onClick={() => {
                setEffort(item.value);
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
      {picked !== undefined && (
        <span className="flex items-center gap-2 text-xs font-medium text-zinc-700">
          Tapped: {picked.value}/10 <EffortBadge tone={picked.band} /> not saved
        </span>
      )}
    </div>
  );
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
