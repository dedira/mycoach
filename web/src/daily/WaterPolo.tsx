/**
 * The water-polo sessions of the activities table, played without a watch: the form that
 * adds a practice or a match, the rows of the sessions added or told in the chat, and the
 * editor that corrects a row's duration and effort. Each write is recorded by the server
 * without a model, under an identifier drawn here, so a write sent again after a lost
 * answer is recorded once.
 */
import { Minus, Pencil, Plus } from "lucide-react";
import { useState } from "react";

import { api, WATER_POLO_CORRECTIONS_PATH, WATER_POLO_SESSIONS_PATH } from "@/api/client";
import { newClientId } from "@/api/clientId";
import type { components } from "@/api/schema";
import { OUTLINES, SOLIDS, TINTS, TONE_LABELS } from "@/components/EffortBadge";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { type Formats, useFormat } from "@/format";
import { cn } from "@/lib/utils";

import { bandOf, effortsOf, RATED, UNKNOWN_LOOK } from "./effortBands";
import { isUnusualDuration, LongDurationQuestion } from "./LongDuration";
import { ISO_DAY_LENGTH } from "./tableRows";
import { type RemovedWaterPolo, RemoveWaterPolo } from "./WaterPoloRemoval";
import { useReadAgain } from "./tableReads";

type ListedWaterPolo = components["schemas"]["ListedWaterPolo"];
type WaterPoloKind = components["schemas"]["WaterPoloKind"];
type EffortRange = components["schemas"]["EffortRange"];

/** Minutes the minus and plus buttons move the duration by. */
export const DURATION_STEP = 5;

/** The longest duration the server takes: no session lasts more than a day. */
const LONGEST = 24 * 60;

/** The shortest duration the minus button reaches. */
const SHORTEST = DURATION_STEP;

/** A water-polo practice, the kind a new session starts as. */
const PRACTICE: WaterPoloKind = "practice";

/** A water-polo match. */
const MATCH: WaterPoloKind = "match";

/** Each kind's name, in the order the form offers them. */
const KIND_NAMES: Readonly<Record<WaterPoloKind, string>> = {
  [PRACTICE]: "Practice",
  [MATCH]: "Match",
};

/** The kinds the form offers, in order, with their names. */
const KINDS = [PRACTICE, MATCH].map((kind) => ({ kind, name: KIND_NAMES[kind] }));

/**
 * Name a water-polo session by its kind.
 *
 * @param kind - Practice or match, `null` when no report said which.
 * @returns The name, such as "Water-polo practice".
 */
export function waterPoloName(kind: WaterPoloKind | null): string {
  if (kind === null) {
    return "Water-polo";
  }
  return `Water-polo ${KIND_NAMES[kind].toLowerCase()}`;
}

/** What a saved session without its duration says in its place. */
const UNKNOWN_DURATION = "duration unknown";

/**
 * Write the duration of a saved session.
 *
 * @param minutes - Its minutes, none when unknown.
 * @param formatMinutes - How the app's language writes minutes.
 * @returns The duration, such as "90 min", or that it is unknown.
 */
function savedDuration(minutes: number | null, formatMinutes: Formats["formatMinutes"]): string {
  return minutes === null ? UNKNOWN_DURATION : formatMinutes(minutes);
}

/**
 * Describe a water-polo session in a few words: its name and its day.
 *
 * @param session - The session, as listed.
 * @param formatDay - How the app's language writes a day.
 * @returns The description, such as "Water-polo practice, Tuesday 8 January".
 */
function describeWaterPolo(session: ListedWaterPolo, formatDay: Formats["formatDay"]): string {
  return `${waterPoloName(session.water_polo_kind)}, ${formatDay(session.day)}`;
}

/** Milliseconds in a minute, the unit of a time zone offset. */
const MS_PER_MINUTE = 60_000;

/**
 * Write today in the athlete's calendar, as a day input reads it.
 *
 * @returns Today, as `YYYY-MM-DD`.
 */
function today(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * MS_PER_MINUTE);
  return local.toISOString().slice(0, ISO_DAY_LENGTH);
}

/**
 * Show the duration of a session, moved by 5 minutes or typed.
 *
 * @param props - The duration.
 * @param props.minutes - The minutes shown, `null` while empty.
 * @param props.onChange - Told the new minutes, `null` once emptied.
 * @param props.disabled - True while the session is sent.
 * @returns The stepper.
 */
function DurationStepper({
  minutes,
  onChange,
  disabled,
}: {
  readonly minutes: number | null;
  readonly onChange: (minutes: number | null) => void;
  readonly disabled: boolean;
}) {
  return (
    <div className="flex items-center gap-1.5">
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-label={`Minus ${String(DURATION_STEP)} minutes`}
        disabled={disabled || minutes === null || minutes <= SHORTEST}
        onClick={() => {
          if (minutes !== null) {
            onChange(Math.max(SHORTEST, minutes - DURATION_STEP));
          }
        }}
      >
        <Minus aria-hidden className="size-4" />
      </Button>
      <input
        type="number"
        inputMode="numeric"
        min={1}
        max={LONGEST}
        step={1}
        aria-label="Duration in minutes"
        disabled={disabled}
        value={minutes === null ? "" : String(minutes)}
        onChange={(event) => {
          const typed = event.target.value;
          onChange(typed === "" ? null : Number(typed));
        }}
        className="h-8 w-20 rounded-md border border-border bg-card px-2 text-[13px]"
      />
      <span className="text-xs text-zinc-700">min</span>
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-label={`Plus ${String(DURATION_STEP)} minutes`}
        disabled={disabled || (minutes !== null && minutes + DURATION_STEP > LONGEST)}
        onClick={() => {
          onChange(minutes === null ? DURATION_STEP : minutes + DURATION_STEP);
        }}
      >
        <Plus aria-hidden className="size-4" />
      </Button>
    </div>
  );
}

/**
 * Show the ten efforts, the picked one highlighted.
 *
 * @param props - The scale.
 * @param props.picked - The effort picked, `null` while none is.
 * @param props.ranges - The efforts each band covers.
 * @param props.onPick - Told the effort tapped.
 * @param props.disabled - True while the session is sent.
 * @returns The scale.
 */
function EffortPicker({
  picked,
  ranges,
  onPick,
  disabled,
}: {
  readonly picked: number | null;
  readonly ranges: readonly EffortRange[];
  readonly onPick: (effort: number) => void;
  readonly disabled: boolean;
}) {
  const efforts = effortsOf(ranges);
  return (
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
            disabled={disabled}
            onClick={() => {
              onPick(item.value);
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
  );
}

/**
 * The button that opens the form adding a water-polo session, and the form.
 *
 * @param props - What the form starts from.
 * @param props.minutes - The duration of the latest session, `null` when none has one.
 * @param props.ranges - The efforts each band covers.
 * @param props.disabled - True while another write of the table is on its way.
 * @param props.onSaved - Told what was saved, said by the table, and the session's
 * identifier.
 * @returns The button, or the form while it is open.
 */
export function AddWaterPolo({
  minutes,
  ranges,
  disabled,
  onSaved,
}: {
  readonly minutes: number | null;
  readonly ranges: readonly EffortRange[];
  readonly disabled: boolean;
  readonly onSaved: (said: string, sessionId: string) => void;
}) {
  const [isOpen, setOpen] = useState(false);
  if (!isOpen) {
    return (
      <Button
        variant="outline"
        size="sm"
        className="self-start"
        onClick={() => {
          setOpen(true);
        }}
      >
        <Plus aria-hidden className="size-4" />
        Add a water-polo session
      </Button>
    );
  }
  return (
    <WaterPoloForm
      minutes={minutes === null ? null : Math.round(minutes)}
      ranges={ranges}
      disabled={disabled}
      onCancel={() => {
        setOpen(false);
      }}
      onSaved={(said, sessionId) => {
        setOpen(false);
        onSaved(said, sessionId);
      }}
    />
  );
}

/**
 * The form adding a water-polo session: its day, kind, duration and effort.
 *
 * @param props - What the form starts from.
 * @param props.minutes - The duration it starts from, `null` for an empty one.
 * @param props.ranges - The efforts each band covers.
 * @param props.onCancel - Told the form was closed without saving.
 * @param props.onSaved - Told what was saved, and the session's identifier.
 * @param props.disabled - True while another write of the table is on its way.
 * @returns The form.
 */
function WaterPoloForm({
  minutes,
  ranges,
  onCancel,
  onSaved,
  disabled,
}: {
  readonly minutes: number | null;
  readonly ranges: readonly EffortRange[];
  readonly onCancel: () => void;
  readonly onSaved: (said: string, sessionId: string) => void;
  readonly disabled: boolean;
}) {
  const { formatDay, formatMinutes } = useFormat();
  const readAgain = useReadAgain();
  const [sessionId] = useState(newClientId);
  const [day, setDay] = useState(today);
  const [kind, setKind] = useState<WaterPoloKind>(PRACTICE);
  const [duration, setDuration] = useState<number | null>(minutes);
  const [asked, setAsked] = useState<number | null>(null);
  const [effort, setEffort] = useState<number | null>(null);

  const add = api.useMutation("post", WATER_POLO_SESSIONS_PATH, {
    /**
     * Close the form, saying what was saved.
     *
     * @param answer - The report recorded.
     */
    onSuccess: (answer) => {
      const added = answer.fact;
      const name = waterPoloName(added.water_polo_kind ?? null);
      const day = added.day === null ? "" : `, ${formatDay(added.day)}`;
      onSaved(
        `Saved ${name}${day}: ${savedDuration(added.duration_minutes, formatMinutes)}, effort ${String(added.effort)}/10.`,
        sessionId,
      );
    },
    onSettled: readAgain,
  });
  const isBusy = disabled;

  /** Send the session as the form says it. */
  function send(): void {
    if (duration !== null && effort !== null) {
      const values = { day, water_polo_kind: kind, duration_minutes: duration, effort };
      add.mutate({ body: { session_id: sessionId, ...values } });
    }
  }
  const isAsking = asked !== null;
  const isPastDay = day !== "" && day <= today();
  const isComplete = isWholeDuration(duration) && effort !== null && isPastDay;
  const canSave = isComplete && !isBusy && !isAsking;
  return (
    <form
      aria-label="Add a water-polo session"
      className="flex flex-col gap-2.5 rounded-lg border border-border bg-muted/50 px-3 py-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (isUnusualDuration(duration)) {
          setAsked(duration);
        } else {
          send();
        }
      }}
    >
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-1.5 text-xs text-zinc-700">
          Day
          <input
            type="date"
            value={day}
            max={today()}
            disabled={isBusy}
            onChange={(event) => {
              setDay(event.target.value);
            }}
            className="h-8 rounded-md border border-border bg-card px-2 text-[13px]"
          />
        </label>
        <div role="group" aria-label="Kind" className="flex items-center gap-1">
          {KINDS.map((item) => (
            <Button
              key={item.kind}
              type="button"
              variant={item.kind === kind ? "default" : "outline"}
              size="sm"
              aria-pressed={item.kind === kind}
              disabled={isBusy}
              onClick={() => {
                setKind(item.kind);
              }}
            >
              {item.name}
            </Button>
          ))}
        </div>
        <DurationStepper
          minutes={duration}
          onChange={(next) => {
            setDuration(next);
            setAsked(null);
          }}
          disabled={isBusy}
        />
      </div>
      <span className="text-xs text-zinc-700">How hard did it feel, from 1 to 10?</span>
      <EffortPicker
        picked={effort}
        ranges={ranges}
        onPick={(next) => {
          setEffort(next);
        }}
        disabled={isBusy}
      />
      <div className="flex items-center gap-2">
        <Button type="submit" size="sm" disabled={!canSave}>
          Save
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          disabled={isBusy}
          onClick={() => {
            onCancel();
          }}
        >
          Cancel
        </Button>
      </div>
      {asked !== null && (
        <LongDurationQuestion minutes={asked} disabled={!isComplete || isBusy} onConfirm={send} />
      )}
      {add.isError && <ProblemMessage error={add.error} />}
    </form>
  );
}

/**
 * Show one reported water-polo session, and the editor correcting it when open.
 *
 * @param props - The session.
 * @param props.session - The session, as listed.
 * @param props.ranges - The efforts each band covers.
 * @param props.columns - The classes of the table's columns.
 * @param props.isFirstRow - True for the first row, drawn without a top border.
 * @param props.disabled - True while another write of the table is on its way.
 * @param props.onRemoved - Told the session was removed, so Undo is offered.
 * @param props.onAlreadyRemoved - Told, with its label, that another removal had already
 * taken the session.
 * @param props.onSaved - Told what a correction saved, said by the table.
 * @returns The row.
 */
export function WaterPoloRow({
  session,
  ranges,
  columns,
  isFirstRow,
  disabled,
  onRemoved,
  onAlreadyRemoved,
  onSaved,
}: {
  readonly session: ListedWaterPolo;
  readonly ranges: readonly EffortRange[];
  readonly columns: string;
  readonly isFirstRow: boolean;
  readonly disabled: boolean;
  readonly onRemoved: (removed: RemovedWaterPolo) => void;
  readonly onAlreadyRemoved: (label: string) => void;
  readonly onSaved: (said: string) => void;
}) {
  const { formatDay, formatMinutes, formatShortDay } = useFormat();
  const [isOpen, setOpen] = useState(false);
  const { effort } = session;
  const band = effort === null ? undefined : bandOf(effort, ranges);
  const isKnown = band !== undefined && effort !== null;
  const label = describeWaterPolo(session, formatDay);
  const said = isKnown
    ? `${TONE_LABELS[band]} ${String(effort)} of 10, ${session.effort_source === RATED ? "rated by you" : "told by you"}, counts`
    : "effort unknown";
  return (
    <div
      className={cn(!isFirstRow && "border-t border-border", isOpen ? "bg-muted/50" : "bg-card")}
    >
      <div role="row" className={cn(columns, "px-3 py-2 text-[13px]")}>
        <span role="cell" className="text-zinc-700">
          {formatShortDay(session.day)}
        </span>
        <span role="cell" className="flex items-center gap-1.5 truncate font-medium">
          {waterPoloName(session.water_polo_kind)}
          <Badge className="border border-border bg-muted text-zinc-700">reported</Badge>
        </span>
        <span role="cell" className="text-zinc-700">
          {session.duration_minutes === null ? "Unknown" : formatMinutes(session.duration_minutes)}
        </span>
        <span role="cell" className="text-zinc-700">
          -
        </span>
        <span role="cell" className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            aria-label={`${label}: ${said}. Correct it`}
            aria-expanded={isOpen}
            disabled={disabled}
            onClick={() => {
              setOpen(!isOpen);
            }}
            className="flex min-h-8 cursor-pointer items-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Badge
              className={cn("gap-1", isKnown ? cn(TINTS[band], OUTLINES[band]) : UNKNOWN_LOOK)}
            >
              {isKnown && <Pencil aria-hidden="true" className="size-3" strokeWidth={2.2} />}
              {isKnown ? `${TONE_LABELS[band]} ${String(effort)}` : "Unknown"}
            </Badge>
          </button>
        </span>
        <span role="cell">
          <RemoveWaterPolo
            session={session}
            label={label}
            disabled={disabled}
            onRemoved={onRemoved}
            onAlreadyRemoved={onAlreadyRemoved}
          />
        </span>
      </div>
      {isOpen && (
        <div role="row">
          <div role="cell">
            <WaterPoloCorrection
              key={`${String(session.duration_minutes)}-${String(session.effort)}`}
              session={session}
              ranges={ranges}
              disabled={disabled}
              onClose={(saved) => {
                setOpen(false);
                if (saved !== null) {
                  onSaved(saved);
                }
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * The editor of a water-polo row: its duration and effort, recorded as a correction.
 *
 * @param props - The session.
 * @param props.session - The session, as listed.
 * @param props.ranges - The efforts each band covers.
 * @param props.onClose - Told what was saved, or `null` when cancelled.
 * @param props.disabled - True while another write of the table is on its way.
 * @returns The editor.
 */
function WaterPoloCorrection({
  session,
  ranges,
  onClose,
  disabled,
}: {
  readonly session: ListedWaterPolo;
  readonly ranges: readonly EffortRange[];
  readonly onClose: (said: string | null) => void;
  readonly disabled: boolean;
}) {
  const { formatDay, formatMinutes } = useFormat();
  const readAgain = useReadAgain();
  const [correctionId] = useState(newClientId);
  const [duration, setDuration] = useState<number | null>(
    session.duration_minutes === null ? null : Math.round(session.duration_minutes),
  );
  const [effort, setEffort] = useState<number | null>(session.effort);
  const [asked, setAsked] = useState<number | null>(null);

  const correct = api.useMutation("post", WATER_POLO_CORRECTIONS_PATH, {
    /**
     * Close the editor, saying what was saved.
     *
     * @param answer - The correction recorded.
     */
    onSuccess: (answer) => {
      const fact = answer.fact;
      onClose(
        `Saved ${describeWaterPolo(session, formatDay)}: ${savedDuration(fact.duration_minutes, formatMinutes)}, effort ${String(fact.effort)}/10.`,
      );
    },
    onSettled: readAgain,
  });
  const isBusy = disabled;
  const isComplete = isWholeDuration(duration) && effort !== null;
  const isAsking = asked !== null;
  const canSave = isComplete && !isBusy && !isAsking;
  const isRecordedDuration =
    session.duration_minutes !== null && duration === Math.round(session.duration_minutes);

  /** Send the correction as the editor says it. */
  function send(): void {
    if (duration !== null && effort !== null) {
      const values = {
        session: { session_id: session.session_id, day: session.day },
        duration_minutes: duration,
        effort,
      };
      correct.mutate({ body: { correction_id: correctionId, ...values } });
    }
  }
  return (
    <div className="flex flex-col gap-2 px-3 pt-1 pb-3">
      <DurationStepper
        minutes={duration}
        onChange={(next) => {
          setDuration(next);
          setAsked(null);
        }}
        disabled={isBusy}
      />
      <span className="text-xs text-zinc-700">How hard did it feel, from 1 to 10?</span>
      <EffortPicker
        picked={effort}
        ranges={ranges}
        onPick={(next) => {
          setEffort(next);
        }}
        disabled={isBusy}
      />
      <div className="flex items-center gap-2">
        <Button
          size="sm"
          disabled={!canSave}
          onClick={() => {
            if (isUnusualDuration(duration) && !isRecordedDuration) {
              setAsked(duration);
            } else {
              send();
            }
          }}
        >
          Save
        </Button>
        <Button
          variant="ghost"
          size="sm"
          disabled={isBusy}
          onClick={() => {
            onClose(null);
          }}
        >
          Cancel
        </Button>
      </div>
      {asked !== null && (
        <LongDurationQuestion minutes={asked} disabled={!isComplete || isBusy} onConfirm={send} />
      )}
      {correct.isError && <ProblemMessage error={correct.error} />}
    </div>
  );
}

/**
 * Tell whether a duration is one the server takes: a whole number of minutes, from one to
 * a day.
 *
 * @param duration - The duration typed, or `null` when none is.
 * @returns True when it can be saved.
 */
function isWholeDuration(duration: number | null): duration is number {
  return duration !== null && Number.isInteger(duration) && duration > 0 && duration <= LONGEST;
}
