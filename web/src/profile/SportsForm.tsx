/**
 * The form of the Profile section: the role of each sport in the season, and the level in
 * each goal sport. A sport whose role is not said is left out.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_PATH, PROFILE_SPORTS_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { useMessages } from "@/i18n/LanguageProvider";
import { SPORTS, useSportNames } from "@/sports";

import { SaveOrCancel } from "./EditableSection";
import { GOAL_ROLE, SPORT_LEVEL_NAMES, SPORT_ROLE_NAMES } from "./labels";
import { FORM_MESSAGES, SPORTS_FORM_MESSAGES } from "./messages";

type AthleteSection = components["schemas"]["ProfileSection"];
type Sport = components["schemas"]["Sport"];
type SportRole = components["schemas"]["SportRole"];
type SportLevel = components["schemas"]["SportLevel"];
type SportProfile = components["schemas"]["SportProfile"];

/** The choice of a role or a level the athlete does not say. */
const NOT_SAID = "";

/** A sport as chosen: its role and level, null when not said. */
interface Chosen {
  /** Its role, null to leave the sport out. */
  readonly role: SportRole | null;
  /** The level, kept for a goal sport only. */
  readonly level: SportLevel | null;
}

/**
 * Tell whether a value of a select names a role.
 *
 * @param value - The value chosen.
 * @param names - The name of each role, in the language of the app.
 * @returns True for a role.
 */
function isRole(value: string, names: Readonly<Record<SportRole, string>>): value is SportRole {
  return Object.hasOwn(names, value);
}

/**
 * Tell whether a value of a select names a level.
 *
 * @param value - The value chosen.
 * @param names - The name of each level, in the language of the app.
 * @returns True for a level.
 */
function isLevel(value: string, names: Readonly<Record<SportLevel, string>>): value is SportLevel {
  return Object.hasOwn(names, value);
}

/**
 * List the sports chosen as the API reads them, in the order of the coach's sports.
 *
 * @param chosen - Each sport as chosen.
 * @returns The sports said.
 */
function sportsOf(chosen: Readonly<Record<Sport, Chosen>>): SportProfile[] {
  return SPORTS.flatMap((sport) => {
    const { role, level } = chosen[sport];
    if (role === null) {
      return [];
    }
    return [{ sport, role, level: role === GOAL_ROLE ? level : null }];
  });
}

/**
 * Edit the role of each sport and the level in each goal sport.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function SportsForm({
  section,
  onClose,
}: {
  readonly section: AthleteSection;
  readonly onClose: () => void;
}) {
  const sportNames = useSportNames();
  const messages = useMessages(SPORTS_FORM_MESSAGES);
  const formMessages = useMessages(FORM_MESSAGES);
  const roleNames = useMessages(SPORT_ROLE_NAMES);
  const levelNames = useMessages(SPORT_LEVEL_NAMES);
  const queryClient = useQueryClient();
  const [chosen, setChosen] = useState<Readonly<Record<Sport, Chosen>>>(() => {
    const said = new Map(section.sports.map((entry) => [entry.sport, entry]));
    return Object.fromEntries(
      SPORTS.map((sport) => {
        const entry = said.get(sport);
        return [sport, { role: entry?.role ?? null, level: entry?.level ?? null }];
      }),
    ) as Record<Sport, Chosen>;
  });
  const save = api.useMutation("put", PROFILE_SPORTS_PATH, {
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
   * Change what is chosen for one sport.
   *
   * @param sport - The sport.
   * @param part - What changed.
   */
  const change = (sport: Sport, part: Partial<Chosen>) => {
    setChosen((current) => ({ ...current, [sport]: { ...current[sport], ...part } }));
  };
  const sports = sportsOf(chosen);
  const isEveryGoalLevelled = sports.every(
    (entry) => entry.role !== GOAL_ROLE || entry.level !== null,
  );
  const inputClass = "h-8 rounded-md border border-border bg-card px-2 text-sm";
  return (
    <form
      aria-label={messages.form}
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ body: { sports } });
      }}
    >
      <div className="grid grid-cols-[max-content_max-content_max-content] items-center gap-x-3 gap-y-2 text-sm">
        {SPORTS.map((sport) => {
          const name = sportNames[sport];
          const { role, level } = chosen[sport];
          return (
            <div key={sport} className="contents">
              <span>{name}</span>
              <select
                aria-label={messages.roleOf(name)}
                value={role ?? NOT_SAID}
                disabled={save.isPending}
                onChange={(event) => {
                  const picked = event.target.value;
                  change(sport, { role: isRole(picked, roleNames) ? picked : null });
                }}
                className={inputClass}
              >
                <option value={NOT_SAID}>{formMessages.notSaid}</option>
                {Object.entries(roleNames).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
              {role === GOAL_ROLE ? (
                <select
                  aria-label={messages.levelIn(name)}
                  value={level ?? NOT_SAID}
                  disabled={save.isPending}
                  onChange={(event) => {
                    const picked = event.target.value;
                    change(sport, { level: isLevel(picked, levelNames) ? picked : null });
                  }}
                  className={inputClass}
                >
                  <option value={NOT_SAID}>{messages.levelNotSaid}</option>
                  {Object.entries(levelNames).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              ) : (
                <span />
              )}
            </div>
          );
        })}
      </div>
      {!isEveryGoalLevelled && (
        <p className="m-0 text-sm text-muted-foreground">{messages.goalWithoutLevel}</p>
      )}
      <SaveOrCancel canSave={isEveryGoalLevelled} isSaving={save.isPending} onCancel={onClose} />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
