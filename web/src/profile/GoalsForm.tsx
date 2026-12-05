/**
 * The form of the Goals section: every target race, added, changed or removed. The section
 * is saved whole, so a race removed here is removed from the season.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_GOALS_PATH, PROFILE_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { Button } from "@/components/ui/button";
import { ProblemMessage } from "@/components/ProblemMessage";
import { formatClock } from "@/format";
import { SPORT_NAMES } from "@/sports";

import { SaveOrCancel } from "./EditableSection";
import { RACE_PRIORITIES } from "./labels";

type GoalsSection = components["schemas"]["GoalsSection"];
type GoalsEdit = components["schemas"]["GoalsEdit"];
type Sport = components["schemas"]["Sport"];
type RacePriority = components["schemas"]["RacePriority"];

/** A race as typed: every field as its input holds it. */
interface TypedRace {
  /** Keeps the row of a race while others are added or removed. */
  readonly key: number;
  /** The athlete's name for it. */
  readonly name: string;
  /** Its sport. */
  readonly sport: Sport;
  /** Race day, `YYYY-MM-DD`, empty until typed. */
  readonly date: string;
  /** Start time, `HH:MM`, empty when not known. */
  readonly start: string;
  /** Distance in kilometres, empty until typed. */
  readonly distanceKm: string;
  /** Total climbing in metres, empty when not known. */
  readonly climbM: string;
  /** How much it matters. */
  readonly priority: RacePriority;
}

/** The sport a race added starts with, the coach's main one. */
const NEW_RACE_SPORT: Sport = "trail_running";

/** The priority a race added starts with, the one that changes the plan least. */
const NEW_RACE_PRIORITY: RacePriority = "C";

/** Step of the distance field, in kilometres. */
const DISTANCE_STEP_KM = 0.1;

/** Said when a race lacks what every race needs. */
const RACE_INCOMPLETE =
  "Each race needs a name, a date and a distance above zero; the climb is a whole number of metres.";

/**
 * Tell whether a value of the select names a sport.
 *
 * @param value - The value chosen.
 * @returns True for a sport.
 */
function isSport(value: string): value is Sport {
  return Object.hasOwn(SPORT_NAMES, value);
}

/**
 * Tell whether a value of the select names a priority.
 *
 * @param value - The value chosen.
 * @returns True for a priority.
 */
function isPriority(value: string): value is RacePriority {
  return (RACE_PRIORITIES as readonly string[]).includes(value);
}

/**
 * Tell whether a race may be saved as typed.
 *
 * @param race - The race as typed.
 * @returns True when its name, date and distance are given and its climb is whole.
 */
function isComplete(race: TypedRace): boolean {
  const distance = Number(race.distanceKm);
  const hasDistance = race.distanceKm.trim() !== "" && Number.isFinite(distance) && distance > 0;
  const climb = Number(race.climbM);
  const isClimbValid = race.climbM.trim() === "" || (Number.isInteger(climb) && climb >= 0);
  return race.name.trim() !== "" && race.date !== "" && hasDistance && isClimbValid;
}

/**
 * Write the section as the API reads it.
 *
 * @param races - Every race as typed.
 * @returns The section to save.
 */
function edit(races: readonly TypedRace[]): GoalsEdit {
  return {
    races: races.map((race) => ({
      name: race.name.trim(),
      sport: race.sport,
      date: race.date,
      start: race.start === "" ? null : race.start,
      distance_km: Number(race.distanceKm),
      climb_m: race.climbM.trim() === "" ? null : Number(race.climbM),
      priority: race.priority,
    })),
  };
}

/**
 * Edit the target races.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function GoalsForm({
  section,
  onClose,
}: {
  readonly section: GoalsSection;
  readonly onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [races, setRaces] = useState<readonly TypedRace[]>(() =>
    section.races.map((race, index) => ({
      key: index,
      name: race.name,
      sport: race.sport,
      date: race.date,
      start: race.start === null ? "" : formatClock(race.start),
      distanceKm: String(race.distance_km),
      climbM: race.climb_m === null ? "" : String(race.climb_m),
      priority: race.priority,
    })),
  );
  const [nextKey, setNextKey] = useState(section.races.length);
  const save = api.useMutation("put", PROFILE_GOALS_PATH, {
    /**
     * Show the profile the API answers, and close the form.
     *
     * @param profile - The profile read again after the save.
     */
    onSuccess: (profile) => {
      queryClient.setQueryData(api.queryOptions("get", PROFILE_PATH).queryKey, profile);
      onClose();
    },
  });
  /**
   * Change some fields of one race.
   *
   * @param key - Which race.
   * @param part - The fields changed.
   */
  const change = (key: number, part: Partial<TypedRace>) => {
    setRaces((current) => current.map((race) => (race.key === key ? { ...race, ...part } : race)));
  };
  /** Add an empty race at the end, for the athlete to fill in. */
  const add = () => {
    setRaces((current) => [
      ...current,
      {
        key: nextKey,
        name: "",
        sport: NEW_RACE_SPORT,
        date: "",
        start: "",
        distanceKm: "",
        climbM: "",
        priority: NEW_RACE_PRIORITY,
      },
    ]);
    setNextKey(nextKey + 1);
  };
  const isEveryRaceComplete = races.every(isComplete);
  const inputClass = "h-8 rounded-md border border-border bg-card px-2 text-sm";
  return (
    <form
      aria-label="Goals"
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ body: edit(races) });
      }}
    >
      {races.map((race, index) => {
        const title = `Race ${String(index + 1)}`;
        return (
          <fieldset
            key={race.key}
            aria-label={title}
            disabled={save.isPending}
            className="m-0 flex flex-wrap items-center gap-2 rounded-md border border-border p-2 text-sm"
          >
            <legend className="px-1 text-xs text-muted-foreground">{title}</legend>
            <label className="flex items-center gap-1">
              Name
              <input
                type="text"
                value={race.name}
                onChange={(event) => {
                  change(race.key, { name: event.target.value });
                }}
                className={`${inputClass} w-44`}
              />
            </label>
            <label className="flex items-center gap-1">
              Sport
              <select
                value={race.sport}
                onChange={(event) => {
                  const chosen = event.target.value;
                  if (isSport(chosen)) {
                    change(race.key, { sport: chosen });
                  }
                }}
                className={inputClass}
              >
                {Object.entries(SPORT_NAMES).map(([sport, name]) => (
                  <option key={sport} value={sport}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1">
              Date
              <input
                type="date"
                value={race.date}
                onChange={(event) => {
                  change(race.key, { date: event.target.value });
                }}
                className={inputClass}
              />
            </label>
            <label className="flex items-center gap-1">
              Start
              <input
                type="time"
                value={race.start}
                onChange={(event) => {
                  change(race.key, { start: event.target.value });
                }}
                className={inputClass}
              />
            </label>
            <label className="flex items-center gap-1">
              Distance (km)
              <input
                type="number"
                inputMode="decimal"
                step={DISTANCE_STEP_KM}
                value={race.distanceKm}
                onChange={(event) => {
                  change(race.key, { distanceKm: event.target.value });
                }}
                className={`${inputClass} w-20`}
              />
            </label>
            <label className="flex items-center gap-1">
              Climb (m)
              <input
                type="number"
                inputMode="numeric"
                step={1}
                value={race.climbM}
                onChange={(event) => {
                  change(race.key, { climbM: event.target.value });
                }}
                className={`${inputClass} w-20`}
              />
            </label>
            <label className="flex items-center gap-1">
              Priority
              <select
                value={race.priority}
                onChange={(event) => {
                  const chosen = event.target.value;
                  if (isPriority(chosen)) {
                    change(race.key, { priority: chosen });
                  }
                }}
                className={inputClass}
              >
                {RACE_PRIORITIES.map((priority) => (
                  <option key={priority} value={priority}>
                    {priority}
                  </option>
                ))}
              </select>
            </label>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              aria-label={`Remove ${title}`}
              onClick={() => {
                setRaces((current) => current.filter((kept) => kept.key !== race.key));
              }}
            >
              Remove
            </Button>
          </fieldset>
        );
      })}
      <div>
        <Button type="button" variant="outline" size="sm" disabled={save.isPending} onClick={add}>
          Add a race
        </Button>
      </div>
      {!isEveryRaceComplete && (
        <p className="m-0 text-sm text-muted-foreground">{RACE_INCOMPLETE}</p>
      )}
      <SaveOrCancel canSave={isEveryRaceComplete} isSaving={save.isPending} onCancel={onClose} />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
