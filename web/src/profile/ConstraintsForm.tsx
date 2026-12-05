/**
 * The form of the Constraints and availability section: the commitments, the availability
 * of each weekday, the facilities and the preferred days. The section is saved whole.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_CONSTRAINTS_PATH, PROFILE_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";
import { ANSWER_NAMES } from "@/names";

import { DatedCommitmentsFields, WeeklyCommitmentsFields } from "./CommitmentsFields";
import {
  areCommitmentsComplete,
  areCountsValid,
  type ConstraintsDraft,
  disagreementsOf,
  draftOf,
  editOf,
  SLOTS,
  WEEK,
} from "./constraintsDraft";
import { SaveOrCancel } from "./EditableSection";
import { HILL_ACCESS_NAMES, POOL_LENGTH_NAMES, SLOT_NAMES } from "./labels";
import { CONSTRAINTS_FORM_MESSAGES, FORM_MESSAGES, SECTION_MESSAGES } from "./messages";
import { WeekdayChoice } from "./WeekdayChoice";

type ConstraintsSection = components["schemas"]["ConstraintsSection"];
type HillAccess = components["schemas"]["HillAccess"];
type PoolLength = components["schemas"]["PoolLength"];

/** The choice of a value the athlete does not say. */
const NOT_SAID = "";

/** The answers to a yes or no question, by the value of their option. */
const YES_NO: Readonly<Record<string, boolean>> = { yes: true, no: false };

/** Classes of an input of the form. */
const INPUT_CLASS = "h-8 rounded-md border border-border bg-card px-2 text-sm";

/**
 * Tell whether a value of a select names a kind of hill access.
 *
 * @param value - The value chosen.
 * @param names - The name of each hill access, in the language of the app.
 * @returns True for a hill access.
 */
function isHillAccess(
  value: string,
  names: Readonly<Record<HillAccess, string>>,
): value is HillAccess {
  return Object.hasOwn(names, value);
}

/**
 * Tell whether a value of a select names a pool length.
 *
 * @param value - The value chosen.
 * @returns True for a pool length.
 */
function isPoolLength(value: string): value is PoolLength {
  return Object.hasOwn(POOL_LENGTH_NAMES, value);
}

/**
 * A yes or no question the athlete may leave unsaid.
 *
 * @param props - The question.
 * @param props.label - What it asks.
 * @param props.value - The answer, null when not said.
 * @param props.onChange - Takes the answer chosen.
 * @returns The select.
 */
function YesNo({
  label,
  value,
  onChange,
}: {
  readonly label: string;
  readonly value: boolean | null;
  readonly onChange: (value: boolean | null) => void;
}) {
  const answers = useMessages(ANSWER_NAMES);
  const formMessages = useMessages(FORM_MESSAGES);
  const current = value === null ? NOT_SAID : value ? "yes" : "no";
  return (
    <label className="flex items-center gap-1 text-sm">
      {label}
      <select
        value={current}
        onChange={(event) => {
          onChange(YES_NO[event.target.value] ?? null);
        }}
        className={INPUT_CLASS}
      >
        <option value={NOT_SAID}>{formMessages.notSaid}</option>
        <option value="yes">{answers.yes}</option>
        <option value="no">{answers.no}</option>
      </select>
    </label>
  );
}

/**
 * Edit the constraints and availability.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function ConstraintsForm({
  section,
  onClose,
}: {
  readonly section: ConstraintsSection;
  readonly onClose: () => void;
}) {
  const { formatWeekdays } = useFormat();
  const messages = useMessages(CONSTRAINTS_FORM_MESSAGES);
  const sectionMessages = useMessages(SECTION_MESSAGES);
  const formMessages = useMessages(FORM_MESSAGES);
  const slotNames = useMessages(SLOT_NAMES);
  const hillAccessNames = useMessages(HILL_ACCESS_NAMES);
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<ConstraintsDraft>(() => draftOf(section.constraints));
  const [nextKey, setNextKey] = useState(() => draft.weekly.length + draft.dated.length);
  const save = api.useMutation("put", PROFILE_CONSTRAINTS_PATH, {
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
   * Change some parts of the section.
   *
   * @param part - The parts changed.
   */
  const change = (part: Partial<ConstraintsDraft>) => {
    setDraft((current) => ({ ...current, ...part }));
  };
  /**
   * Give the key of a commitment added, never given before.
   *
   * @returns The key.
   */
  const newKey = () => {
    setNextKey(nextKey + 1);
    return nextKey;
  };
  const isComplete = areCommitmentsComplete(draft);
  const isCounted = areCountsValid(draft);
  const disagreements = disagreementsOf(draft, messages);
  return (
    <form
      aria-label={messages.form}
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ body: editOf(draft) });
      }}
    >
      <fieldset disabled={save.isPending} className="m-0 flex flex-col gap-3 border-0 p-0">
        <WeeklyCommitmentsFields
          commitments={draft.weekly}
          onChange={(weekly) => {
            change({ weekly });
          }}
          newKey={newKey}
        />
        <DatedCommitmentsFields
          commitments={draft.dated}
          onChange={(dated) => {
            change({ dated });
          }}
          newKey={newKey}
        />
        <div className="flex flex-col gap-1">
          <h3 className="m-0 text-sm font-semibold">{sectionMessages.availability}</h3>
          {WEEK.map((day) => {
            const name = formatWeekdays([day]);
            const available = draft.availability[day];
            return (
              <div key={day} className="flex flex-wrap items-center gap-2 text-sm">
                <label className="flex w-48 items-center gap-1">
                  {`${name} (min)`}
                  <input
                    type="number"
                    inputMode="numeric"
                    step={1}
                    value={available.minutes}
                    onChange={(event) => {
                      change({
                        availability: {
                          ...draft.availability,
                          [day]: { ...available, minutes: event.target.value },
                        },
                      });
                    }}
                    className={`${INPUT_CLASS} w-20`}
                  />
                </label>
                {SLOTS.map((slot) => (
                  <label key={slot} className="flex items-center gap-1 text-xs">
                    <input
                      type="checkbox"
                      aria-label={`${name} ${slotNames[slot]}`}
                      checked={available.slots.includes(slot)}
                      onChange={(event) => {
                        const others = available.slots.filter((kept) => kept !== slot);
                        const after = event.target.checked ? [...others, slot] : others;
                        change({
                          availability: {
                            ...draft.availability,
                            [day]: { ...available, slots: SLOTS.filter((s) => after.includes(s)) },
                          },
                        });
                      }}
                    />
                    {slotNames[slot]}
                  </label>
                ))}
              </div>
            );
          })}
        </div>
        <div className="flex flex-col gap-2">
          <h3 className="m-0 text-sm font-semibold">{sectionMessages.facilitiesAndPreferences}</h3>
          <div className="flex flex-wrap items-center gap-3">
            <YesNo
              label={sectionMessages.indoorTrainer}
              value={draft.indoorTrainer}
              onChange={(indoorTrainer) => {
                change({ indoorTrainer });
              }}
            />
            <YesNo
              label={sectionMessages.treadmill}
              value={draft.treadmill}
              onChange={(treadmill) => {
                change({ treadmill });
              }}
            />
          </div>
          <WeekdayChoice
            label={messages.poolDays}
            chosen={draft.poolWeekdays}
            onChange={(poolWeekdays) => {
              change({ poolWeekdays });
            }}
          />
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <label className="flex items-center gap-1">
              {messages.poolLength}
              <select
                value={draft.poolLength ?? NOT_SAID}
                onChange={(event) => {
                  const chosen = event.target.value;
                  change({ poolLength: isPoolLength(chosen) ? chosen : null });
                }}
                className={INPUT_CLASS}
              >
                <option value={NOT_SAID}>{formMessages.notSaid}</option>
                {Object.entries(POOL_LENGTH_NAMES).map(([length, name]) => (
                  <option key={length} value={length}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1">
              {sectionMessages.hills}
              <select
                value={draft.hillAccess ?? NOT_SAID}
                onChange={(event) => {
                  const chosen = event.target.value;
                  change({ hillAccess: isHillAccess(chosen, hillAccessNames) ? chosen : null });
                }}
                className={INPUT_CLASS}
              >
                <option value={NOT_SAID}>{formMessages.notSaid}</option>
                {Object.entries(hillAccessNames).map(([access, name]) => (
                  <option key={access} value={access}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1">
              {messages.climbPerHillSession}
              <input
                type="number"
                inputMode="numeric"
                step={1}
                value={draft.climbPerSession}
                onChange={(event) => {
                  change({ climbPerSession: event.target.value });
                }}
                className={`${INPUT_CLASS} w-20`}
              />
            </label>
          </div>
          <WeekdayChoice
            label={sectionMessages.longRunOn}
            chosen={draft.longRunWeekdays}
            onChange={(longRunWeekdays) => {
              change({ longRunWeekdays });
            }}
          />
          <WeekdayChoice
            label={sectionMessages.restOn}
            chosen={draft.restWeekdays}
            onChange={(restWeekdays) => {
              change({ restWeekdays });
            }}
          />
        </div>
      </fieldset>
      {!isComplete && (
        <p className="m-0 text-sm text-muted-foreground">{messages.commitmentIncomplete}</p>
      )}
      {!isCounted && <p className="m-0 text-sm text-muted-foreground">{messages.notACount}</p>}
      {disagreements.map((disagreement) => (
        <p key={disagreement} className="m-0 text-sm text-muted-foreground">
          {disagreement}
        </p>
      ))}
      <SaveOrCancel
        canSave={isComplete && isCounted && disagreements.length === 0}
        isSaving={save.isPending}
        onCancel={onClose}
      />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
