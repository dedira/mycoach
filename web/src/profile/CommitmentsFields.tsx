/**
 * The commitments of the Constraints and availability form: those fixed every week, with
 * the dates they are skipped, and those fixed on a date. Each is changed, added or removed.
 */
import type { ReactNode } from "react";

import type { components } from "@/api/schema";
import { Button } from "@/components/ui/button";
import { SPORT_NAMES } from "@/sports";

import type { CommitmentDraft, DatedDraft, WeeklyDraft } from "./constraintsDraft";
import { COMMITMENT_KIND_NAMES, INTENSITY_NAMES } from "./labels";
import { WeekdayChoice } from "./WeekdayChoice";

type CommitmentKind = components["schemas"]["CommitmentKind"];
type Sport = components["schemas"]["Sport"];
type Intensity = components["schemas"]["Intensity"];

/** The choice of no intensity, when the athlete does not say it. */
const NOT_SAID = "";

/** Classes of an input of the form. */
const INPUT_CLASS = "h-8 rounded-md border border-border bg-card px-2 text-sm";

/**
 * Tell whether a value of a select names a kind of commitment.
 *
 * @param value - The value chosen.
 * @returns True for a kind.
 */
function isKind(value: string): value is CommitmentKind {
  return Object.hasOwn(COMMITMENT_KIND_NAMES, value);
}

/**
 * Tell whether a value of a select names a sport.
 *
 * @param value - The value chosen.
 * @returns True for a sport.
 */
function isSport(value: string): value is Sport {
  return Object.hasOwn(SPORT_NAMES, value);
}

/**
 * Tell whether a value of a select names an intensity.
 *
 * @param value - The value chosen.
 * @returns True for an intensity.
 */
function isIntensity(value: string): value is Intensity {
  return Object.hasOwn(INTENSITY_NAMES, value);
}

/**
 * The fields every commitment has: name, kind, sport, start, duration and intensity.
 *
 * @param props - The commitment.
 * @param props.commitment - As typed.
 * @param props.onChange - Takes the fields changed.
 * @returns The fields.
 */
function CommonFields({
  commitment,
  onChange,
}: {
  readonly commitment: CommitmentDraft;
  readonly onChange: (part: Partial<CommitmentDraft>) => void;
}) {
  return (
    <>
      <label className="flex items-center gap-1">
        Name
        <input
          type="text"
          value={commitment.name}
          onChange={(event) => {
            onChange({ name: event.target.value });
          }}
          className={`${INPUT_CLASS} w-36`}
        />
      </label>
      <label className="flex items-center gap-1">
        Kind
        <select
          value={commitment.kind}
          onChange={(event) => {
            const chosen = event.target.value;
            if (isKind(chosen)) {
              onChange({ kind: chosen });
            }
          }}
          className={INPUT_CLASS}
        >
          {Object.entries(COMMITMENT_KIND_NAMES).map(([kind, name]) => (
            <option key={kind} value={kind}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex items-center gap-1">
        Sport
        <select
          value={commitment.sport}
          onChange={(event) => {
            const chosen = event.target.value;
            if (isSport(chosen)) {
              onChange({ sport: chosen });
            }
          }}
          className={INPUT_CLASS}
        >
          {Object.entries(SPORT_NAMES).map(([sport, name]) => (
            <option key={sport} value={sport}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex items-center gap-1">
        Start
        <input
          type="time"
          value={commitment.start}
          onChange={(event) => {
            onChange({ start: event.target.value });
          }}
          className={INPUT_CLASS}
        />
      </label>
      <label className="flex items-center gap-1">
        Duration (min)
        <input
          type="number"
          inputMode="numeric"
          step={1}
          value={commitment.durationMinutes}
          onChange={(event) => {
            onChange({ durationMinutes: event.target.value });
          }}
          className={`${INPUT_CLASS} w-20`}
        />
      </label>
      <label className="flex items-center gap-1">
        Intensity
        <select
          value={commitment.intensity ?? NOT_SAID}
          onChange={(event) => {
            const chosen = event.target.value;
            onChange({ intensity: isIntensity(chosen) ? chosen : null });
          }}
          className={INPUT_CLASS}
        >
          <option value={NOT_SAID}>not said</option>
          {Object.entries(INTENSITY_NAMES).map(([intensity, name]) => (
            <option key={intensity} value={intensity}>
              {name}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}

/**
 * The card of one commitment, with its Remove button.
 *
 * @param props - The card.
 * @param props.title - Its name, such as "Weekly commitment 1".
 * @param props.onRemove - Removes the commitment.
 * @param props.children - Its fields.
 * @returns The card.
 */
function CommitmentCard({
  title,
  onRemove,
  children,
}: {
  readonly title: string;
  readonly onRemove: () => void;
  readonly children: ReactNode;
}) {
  return (
    <fieldset
      aria-label={title}
      className="m-0 flex flex-wrap items-center gap-2 rounded-md border border-border p-2 text-sm"
    >
      <legend className="px-1 text-xs text-muted-foreground">{title}</legend>
      {children}
      <Button
        type="button"
        variant="ghost"
        size="sm"
        aria-label={`Remove ${title}`}
        onClick={onRemove}
      >
        Remove
      </Button>
    </fieldset>
  );
}

/**
 * Edit the commitments fixed every week.
 *
 * @param props - The commitments.
 * @param props.commitments - As typed.
 * @param props.onChange - Takes the commitments after a change.
 * @param props.newKey - Gives the key of a commitment added.
 * @returns The fields.
 */
export function WeeklyCommitmentsFields({
  commitments,
  onChange,
  newKey,
}: {
  readonly commitments: readonly WeeklyDraft[];
  readonly onChange: (commitments: readonly WeeklyDraft[]) => void;
  readonly newKey: () => number;
}) {
  /**
   * Change some fields of one commitment.
   *
   * @param key - Which commitment.
   * @param part - The fields changed.
   */
  const change = (key: number, part: Partial<WeeklyDraft>) => {
    onChange(commitments.map((c) => (c.key === key ? { ...c, ...part } : c)));
  };
  return (
    <div className="flex flex-col gap-2">
      <h3 className="m-0 text-sm font-semibold">Weekly commitments</h3>
      {commitments.map((commitment, index) => {
        const title = `Weekly commitment ${String(index + 1)}`;
        return (
          <CommitmentCard
            key={commitment.key}
            title={title}
            onRemove={() => {
              onChange(commitments.filter((kept) => kept.key !== commitment.key));
            }}
          >
            <CommonFields
              commitment={commitment}
              onChange={(part) => {
                change(commitment.key, part);
              }}
            />
            <WeekdayChoice
              label="Days"
              chosen={commitment.weekdays}
              onChange={(weekdays) => {
                change(commitment.key, { weekdays });
              }}
            />
            {commitment.skippedDates.map((day, dayIndex) => (
              <span key={`${String(dayIndex)}-${day}`} className="flex items-center gap-1">
                <input
                  type="date"
                  aria-label={`Skipped date ${String(dayIndex + 1)}`}
                  value={day}
                  onChange={(event) => {
                    change(commitment.key, {
                      skippedDates: commitment.skippedDates.map((kept, i) =>
                        i === dayIndex ? event.target.value : kept,
                      ),
                    });
                  }}
                  className={INPUT_CLASS}
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove skipped date ${String(dayIndex + 1)}`}
                  onClick={() => {
                    change(commitment.key, {
                      skippedDates: commitment.skippedDates.filter((_, i) => i !== dayIndex),
                    });
                  }}
                >
                  Remove
                </Button>
              </span>
            ))}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                change(commitment.key, { skippedDates: [...commitment.skippedDates, ""] });
              }}
            >
              Add a skipped date
            </Button>
          </CommitmentCard>
        );
      })}
      <div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => {
            onChange([
              ...commitments,
              { ...newCommitment(newKey()), weekdays: [], skippedDates: [] },
            ]);
          }}
        >
          Add a weekly commitment
        </Button>
      </div>
    </div>
  );
}

/**
 * Edit the commitments fixed on a date.
 *
 * @param props - The commitments.
 * @param props.commitments - As typed.
 * @param props.onChange - Takes the commitments after a change.
 * @param props.newKey - Gives the key of a commitment added.
 * @returns The fields.
 */
export function DatedCommitmentsFields({
  commitments,
  onChange,
  newKey,
}: {
  readonly commitments: readonly DatedDraft[];
  readonly onChange: (commitments: readonly DatedDraft[]) => void;
  readonly newKey: () => number;
}) {
  /**
   * Change some fields of one commitment.
   *
   * @param key - Which commitment.
   * @param part - The fields changed.
   */
  const change = (key: number, part: Partial<DatedDraft>) => {
    onChange(commitments.map((c) => (c.key === key ? { ...c, ...part } : c)));
  };
  return (
    <div className="flex flex-col gap-2">
      <h3 className="m-0 text-sm font-semibold">Dated commitments</h3>
      {commitments.map((commitment, index) => {
        const title = `Dated commitment ${String(index + 1)}`;
        return (
          <CommitmentCard
            key={commitment.key}
            title={title}
            onRemove={() => {
              onChange(commitments.filter((kept) => kept.key !== commitment.key));
            }}
          >
            <CommonFields
              commitment={commitment}
              onChange={(part) => {
                change(commitment.key, part);
              }}
            />
            <label className="flex items-center gap-1">
              Date
              <input
                type="date"
                value={commitment.date}
                onChange={(event) => {
                  change(commitment.key, { date: event.target.value });
                }}
                className={INPUT_CLASS}
              />
            </label>
          </CommitmentCard>
        );
      })}
      <div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => {
            onChange([...commitments, { ...newCommitment(newKey()), date: "" }]);
          }}
        >
          Add a dated commitment
        </Button>
      </div>
    </div>
  );
}

/** The kind a commitment added starts with. */
const NEW_KIND: CommitmentKind = "practice";

/** The sport a commitment added starts with, the athlete's team sport. */
const NEW_SPORT: Sport = "water_polo";

/**
 * Start a commitment added, with nothing said but its kind and sport.
 *
 * @param key - The key of its row.
 * @returns The commitment as typed.
 */
function newCommitment(key: number): CommitmentDraft {
  return {
    key,
    name: "",
    kind: NEW_KIND,
    sport: NEW_SPORT,
    start: "",
    durationMinutes: "",
    intensity: null,
  };
}
