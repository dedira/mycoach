/**
 * The form of the Performance section: each reference with the day it was tested, and the
 * coefficient set of the heart rate impulse. A reference left empty is removed.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_PATH, PROFILE_PERFORMANCE_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { isoDay } from "@/daily/days";
import { useMessages } from "@/i18n/LanguageProvider";

import { SaveOrCancel } from "./EditableSection";
import { COEFFICIENT_SET_NAMES } from "./labels";
import { PERFORMANCE_FORM_MESSAGES, SECTION_MESSAGES } from "./messages";

type PerformanceSection = components["schemas"]["PerformanceSection"];
type PerformanceEdit = components["schemas"]["PerformanceEdit"];
type CoefficientSet = components["schemas"]["CoefficientSet"];

/** A reference of the section the athlete types, with the day it was tested. */
type Reference =
  | "max_heart_rate"
  | "resting_heart_rate"
  | "lactate_threshold_heart_rate"
  | "threshold_power"
  | "maximal_aerobic_speed";

/** A reference as typed: its number and its day, both as the inputs hold them. */
interface Typed {
  /** The number typed, empty when the reference is removed. */
  readonly value: string;
  /** The day it was tested, `YYYY-MM-DD`. */
  readonly testedOn: string;
}

/** How each reference is typed, in the order the form shows them. */
const REFERENCES: readonly {
  readonly key: Reference;
  readonly unit: string;
  readonly step: number;
}[] = [
  { key: "max_heart_rate", unit: "bpm", step: 1 },
  { key: "resting_heart_rate", unit: "bpm", step: 1 },
  { key: "lactate_threshold_heart_rate", unit: "bpm", step: 1 },
  { key: "threshold_power", unit: "W", step: 1 },
  { key: "maximal_aerobic_speed", unit: "km/h", step: 0.1 },
];

/**
 * Name each reference in the language of the app.
 *
 * @param sectionMessages - The texts of the sections, in the app's language.
 * @param formMessages - The texts of the Performance form, in the app's language.
 * @returns The name of each reference.
 */
function referenceNames(
  sectionMessages: (typeof SECTION_MESSAGES)["en"],
  formMessages: (typeof PERFORMANCE_FORM_MESSAGES)["en"],
): Readonly<Record<Reference, string>> {
  return {
    max_heart_rate: sectionMessages.maxHeartRate,
    resting_heart_rate: sectionMessages.restingHeartRate,
    lactate_threshold_heart_rate: sectionMessages.lactateThresholdHeartRate,
    threshold_power: formMessages.thresholdPower,
    maximal_aerobic_speed: formMessages.maximalAerobicSpeed,
  };
}

/**
 * Tell whether a value of the select names a coefficient set.
 *
 * @param value - The value chosen.
 * @param names - The name of each coefficient set, in the language of the app.
 * @returns True for a coefficient set, false for none.
 */
function isCoefficientSet(
  value: string,
  names: Readonly<Record<CoefficientSet, string>>,
): value is CoefficientSet {
  return Object.hasOwn(names, value);
}

/**
 * Tell whether a reference is typed.
 *
 * @param reference - The reference as typed.
 * @returns True when a number is typed, even an invalid one.
 */
function isTyped(reference: Typed): boolean {
  return reference.value.trim() !== "";
}

/** The choice of no coefficient set, which goes with no heart rate. */
const NO_SET = "";

/**
 * Start a reference from the section. A reference not recorded is dated today, ready to
 * be typed; one recorded without its day starts with no day, so the athlete types it
 * rather than saving today in its place.
 *
 * @param value - The reference as the API gives it.
 * @param testedOn - The day it was tested, as the API gives it.
 * @returns The reference as typed.
 */
function typed(value: number | null, testedOn: string | null): Typed {
  if (value === null) {
    return { value: "", testedOn: isoDay(new Date()) };
  }
  return { value: String(value), testedOn: testedOn ?? "" };
}

/**
 * Tell whether a reference may be saved: removed, or a number with its day.
 *
 * @param reference - The reference as typed.
 * @returns True when it may be saved.
 */
function isComplete(reference: Typed): boolean {
  if (reference.value.trim() === "") {
    return true;
  }
  return Number.isFinite(Number(reference.value)) && reference.testedOn !== "";
}

/**
 * Give the number typed, or null when the reference is removed.
 *
 * @param reference - The reference as typed.
 * @returns The number.
 */
function number(reference: Typed): number | null {
  return reference.value.trim() === "" ? null : Number(reference.value);
}

/**
 * Write the section as the API reads it.
 *
 * @param references - Each reference as typed.
 * @param coefficientSet - The coefficient set chosen, or none.
 * @returns The section to save.
 */
function edit(
  references: Readonly<Record<Reference, Typed>>,
  coefficientSet: CoefficientSet | typeof NO_SET,
): PerformanceEdit {
  /**
   * Give a heart rate reference as the API reads it.
   *
   * @param key - Which one.
   * @returns The reference, or null when removed.
   */
  const heartRate = (key: Reference) => {
    const bpm = number(references[key]);
    return bpm === null ? null : { bpm, tested_on: references[key].testedOn };
  };
  const watts = number(references.threshold_power);
  const kmh = number(references.maximal_aerobic_speed);
  return {
    max_heart_rate: heartRate("max_heart_rate"),
    resting_heart_rate: heartRate("resting_heart_rate"),
    lactate_threshold_heart_rate: heartRate("lactate_threshold_heart_rate"),
    coefficient_set: coefficientSet === NO_SET ? null : coefficientSet,
    threshold_power:
      watts === null ? null : { watts, tested_on: references.threshold_power.testedOn },
    maximal_aerobic_speed:
      kmh === null ? null : { kmh, tested_on: references.maximal_aerobic_speed.testedOn },
  };
}

/**
 * Edit the performance references, each starting from the day the API gives it.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function PerformanceForm({
  section,
  onClose,
}: {
  readonly section: PerformanceSection;
  readonly onClose: () => void;
}) {
  const messages = useMessages(PERFORMANCE_FORM_MESSAGES);
  const sectionMessages = useMessages(SECTION_MESSAGES);
  const setNames = useMessages(COEFFICIENT_SET_NAMES);
  const names = referenceNames(sectionMessages, messages);
  const queryClient = useQueryClient();
  const [references, setReferences] = useState<Readonly<Record<Reference, Typed>>>({
    max_heart_rate: typed(section.max_heart_rate_bpm, section.max_heart_rate_tested_on),
    resting_heart_rate: typed(section.resting_heart_rate_bpm, section.resting_heart_rate_tested_on),
    lactate_threshold_heart_rate: typed(
      section.lactate_threshold_bpm,
      section.lactate_threshold_tested_on,
    ),
    threshold_power: typed(section.threshold_power_w, section.threshold_power_tested_on),
    maximal_aerobic_speed: typed(
      section.maximal_aerobic_speed_kmh,
      section.maximal_aerobic_speed_tested_on,
    ),
  });
  const [coefficientSet, setCoefficientSet] = useState<CoefficientSet | typeof NO_SET>(
    section.coefficient_set ?? NO_SET,
  );
  const save = api.useMutation("put", PROFILE_PERFORMANCE_PATH, {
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
   * Change one part of a reference.
   *
   * @param key - Which reference.
   * @param part - The part changed.
   */
  const change = (key: Reference, part: Partial<Typed>) => {
    setReferences((current) => ({ ...current, [key]: { ...current[key], ...part } }));
  };
  const hasSet = coefficientSet !== NO_SET;
  const isHeartRateTogether =
    isTyped(references.max_heart_rate) === hasSet &&
    isTyped(references.resting_heart_rate) === hasSet &&
    (hasSet || !isTyped(references.lactate_threshold_heart_rate));
  const canSave = Object.values(references).every(isComplete) && isHeartRateTogether;
  return (
    <form
      aria-label={messages.form}
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ body: edit(references, coefficientSet) });
      }}
    >
      <div className="grid grid-cols-[max-content_max-content_max-content] items-center gap-x-3 gap-y-2 text-sm">
        {REFERENCES.map(({ key, unit, step }) => (
          <div key={key} className="contents">
            <label htmlFor={`performance-${key}`}>{`${names[key]} (${unit})`}</label>
            <input
              id={`performance-${key}`}
              type="number"
              inputMode="decimal"
              step={step}
              value={references[key].value}
              disabled={save.isPending}
              onChange={(event) => {
                change(key, { value: event.target.value });
              }}
              className="h-8 w-24 rounded-md border border-border bg-card px-2 text-sm"
            />
            <input
              type="date"
              aria-label={messages.testedOn(names[key])}
              value={references[key].testedOn}
              max={isoDay(new Date())}
              disabled={save.isPending}
              onChange={(event) => {
                change(key, { testedOn: event.target.value });
              }}
              className="h-8 rounded-md border border-border bg-card px-2 text-[13px]"
            />
          </div>
        ))}
      </div>
      <label className="flex items-center gap-2 text-sm">
        {sectionMessages.coefficients}
        <select
          value={coefficientSet}
          disabled={save.isPending}
          onChange={(event) => {
            const chosen = event.target.value;
            setCoefficientSet(isCoefficientSet(chosen, setNames) ? chosen : NO_SET);
          }}
          className="h-8 rounded-md border border-border bg-card px-2 text-sm"
        >
          <option value={NO_SET}>{messages.noSet}</option>
          {Object.entries(setNames).map(([set, name]) => (
            <option key={set} value={set}>
              {name}
            </option>
          ))}
        </select>
      </label>
      {!isHeartRateTogether && (
        <p className="m-0 text-sm text-muted-foreground">{messages.heartRatesTogether}</p>
      )}
      <SaveOrCancel canSave={canSave} isSaving={save.isPending} onCancel={onClose} />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
