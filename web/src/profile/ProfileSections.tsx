/**
 * The sections of the profile page, each a card of what the coach reads, as the API gives
 * it. A missing value is said missing with what it is used for, never filled in; a file
 * that cannot be read is named in its section.
 */
import type { ReactNode } from "react";

import type { components } from "@/api/schema";
import { Card, CardTitle } from "@/components/ui/card";
import { formatClock, type Formats, useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";
import { INTENSITY_NAMES } from "@/names";
import { useSportNames } from "@/sports";

import { WEEK } from "./constraintsDraft";
import {
  COEFFICIENT_SET_NAMES,
  COMMITMENT_KIND_NAMES,
  HILL_ACCESS_NAMES,
  POOL_LENGTH_NAMES,
  SLOT_NAMES,
  SPORT_LEVEL_NAMES,
  SPORT_ROLE_NAMES,
  VALUE_NAMES,
} from "./labels";
import { FORM_MESSAGES, SECTION_MESSAGES } from "./messages";

/** What any section could not show. */
type SectionReading = Pick<
  components["schemas"]["MorphologySection"],
  "missing" | "unreadable_values" | "unreadable_files"
>;
type AthleteSection = components["schemas"]["ProfileSection"];
type MorphologySection = components["schemas"]["MorphologySection"];
type PerformanceSection = components["schemas"]["PerformanceSection"];
type GoalsSection = components["schemas"]["GoalsSection"];
type ConstraintsSection = components["schemas"]["ConstraintsSection"];
type AthleteConstraints = components["schemas"]["AthleteConstraints"];
type Intensity = components["schemas"]["Intensity"];

/** The texts of the sections, in one language. */
type SectionMessages = (typeof SECTION_MESSAGES)["en"];

/** A label and its value, one line of a section. */
interface Field {
  /** What the value is. */
  readonly label: string;
  /** The value, written; `null` when the section has none to show. */
  readonly value: string | null;
  /** The day the value was tested or set, `YYYY-MM-DD`; `null` or absent when unknown. */
  readonly testedOn?: string | null;
}

/**
 * Show one section of the profile.
 *
 * @param props - The section.
 * @param props.title - Its title.
 * @param props.action - A button beside the title, such as Edit.
 * @param props.children - What it shows.
 * @returns The card.
 */
export function ProfileSection({
  title,
  action = null,
  children,
}: {
  readonly title: string;
  readonly action?: ReactNode;
  readonly children: ReactNode;
}) {
  const id = `profile-${title.toLowerCase().replaceAll(" ", "-")}`;
  return (
    <Card aria-labelledby={id}>
      <div className="flex items-center justify-between gap-2">
        <CardTitle id={id}>{title}</CardTitle>
        {action}
      </div>
      {children}
    </Card>
  );
}

/**
 * Show the values of a section that are written, one per line.
 *
 * @param props - The values.
 * @param props.fields - Each label and its value; those without one are left out.
 * @returns The list.
 */
function Fields({ fields }: { readonly fields: readonly Field[] }) {
  const { formatDay } = useFormat();
  const messages = useMessages(SECTION_MESSAGES);
  const shown = fields.filter((field) => field.value !== null);
  if (shown.length === 0) {
    return null;
  }
  return (
    <dl className="m-0 grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
      {shown.map((field) => (
        <div key={field.label} className="contents">
          <dt className="text-muted-foreground">{field.label}</dt>
          <dd className="m-0 font-medium">
            <span>{field.value}</span>
            {field.testedOn != null && (
              <span className="font-normal text-muted-foreground">
                {messages.testedOn(formatDay(field.testedOn))}
              </span>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/**
 * Say which files of a section cannot be read, and which values are missing or not readable.
 *
 * @param props - The section.
 * @param props.reading - What it could not show.
 * @returns The lines, or nothing when it shows everything.
 */
export function Shortfalls({ reading }: { readonly reading: SectionReading }) {
  const messages = useMessages(SECTION_MESSAGES);
  const valueNames = useMessages(VALUE_NAMES);
  return (
    <>
      {reading.unreadable_files.map((file) => (
        <p key={file} role="status" className="m-0 text-sm text-high-ink">
          {messages.unreadableFile(file)}
        </p>
      ))}
      {reading.missing.map((missing) => (
        <p key={missing.value} className="m-0 text-sm">
          <span className="font-medium">{messages.missingValue(valueNames[missing.value])}</span>{" "}
          <span className="text-muted-foreground">{missing.used_for}</span>
        </p>
      ))}
      {reading.unreadable_values.map((value) => (
        <p key={value} role="status" className="m-0 text-sm text-high-ink">
          {messages.unreadableValue(valueNames[value])}
        </p>
      ))}
    </>
  );
}

/**
 * Write a number with its unit, or nothing when it is missing.
 *
 * @param value - The number.
 * @param unit - Its unit.
 * @param formatNumber - How the app's language writes a number.
 * @param digits - Digits after the point.
 * @returns The value, such as "230 W".
 */
function measure(
  value: number | null,
  unit: string,
  formatNumber: Formats["formatNumber"],
  digits = 0,
): string | null {
  return value === null ? null : `${formatNumber(value, digits)} ${unit}`;
}

/**
 * Show the Morphology section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Morphology({ section }: { readonly section: MorphologySection }) {
  const { formatDay, formatNumber } = useFormat();
  const messages = useMessages(SECTION_MESSAGES);
  return (
    <>
      <Fields
        fields={[
          { label: messages.weight, value: measure(section.weight_kg, "kg", formatNumber, 1) },
          {
            label: messages.weightSetOn,
            value: section.weight_set_on === null ? null : formatDay(section.weight_set_on),
          },
        ]}
      />
      <Shortfalls reading={section} />
    </>
  );
}

/**
 * Show the Profile section: each sport with its role, and the usual running volume.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function AthleteSports({ section }: { readonly section: AthleteSection }) {
  const sportNames = useSportNames();
  const roleNames = useMessages(SPORT_ROLE_NAMES);
  const levelNames = useMessages(SPORT_LEVEL_NAMES);
  const messages = useMessages(SECTION_MESSAGES);
  const { formatKilometres } = useFormat();
  return (
    <>
      {section.sports.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
          {section.sports.map((entry) => (
            <li key={entry.sport}>
              <span className="font-medium">{sportNames[entry.sport]}</span>
              {messages.sportRole(roleNames[entry.role])}
              {entry.level === null ? "" : `, ${levelNames[entry.level]}`}
            </li>
          ))}
        </ul>
      )}
      <Fields
        fields={[
          {
            label: messages.usualRunningVolume,
            value:
              section.running_volume_km === null
                ? null
                : messages.runningVolume(formatKilometres(section.running_volume_km)),
          },
        ]}
      />
      <Shortfalls reading={section} />
    </>
  );
}

/**
 * Show the Performance section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Performance({ section }: { readonly section: PerformanceSection }) {
  const { formatNumber } = useFormat();
  const messages = useMessages(SECTION_MESSAGES);
  const setNames = useMessages(COEFFICIENT_SET_NAMES);
  return (
    <>
      <Fields
        fields={[
          {
            label: messages.maxHeartRate,
            value: measure(section.max_heart_rate_bpm, "bpm", formatNumber),
            testedOn: section.max_heart_rate_tested_on,
          },
          {
            label: messages.restingHeartRate,
            value: measure(section.resting_heart_rate_bpm, "bpm", formatNumber),
            testedOn: section.resting_heart_rate_tested_on,
          },
          {
            label: messages.lactateThresholdHeartRate,
            value: measure(section.lactate_threshold_bpm, "bpm", formatNumber),
            testedOn: section.lactate_threshold_tested_on,
          },
          {
            label: messages.coefficients,
            value:
              section.coefficient_set === null
                ? null
                : messages.coefficientSet(setNames[section.coefficient_set]),
          },
          {
            label: messages.thresholdPower,
            value: measure(section.threshold_power_w, "W", formatNumber),
            testedOn: section.threshold_power_tested_on,
          },
          {
            label: messages.maximalAerobicSpeed,
            value: measure(section.maximal_aerobic_speed_kmh, "km/h", formatNumber, 1),
            testedOn: section.maximal_aerobic_speed_tested_on,
          },
        ]}
      />
      <Shortfalls reading={section} />
    </>
  );
}

/**
 * Show the Goals section: each target race.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Goals({ section }: { readonly section: GoalsSection }) {
  const sportNames = useSportNames();
  const messages = useMessages(SECTION_MESSAGES);
  const { formatDay, formatKilometres } = useFormat();
  const isReadable = section.unreadable_files.length === 0;
  return (
    <>
      {section.races.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
          {section.races.map((race) => (
            <li key={`${race.name}-${race.date}`}>
              <span className="font-medium">{race.name}</span>
              {messages.race(race.priority, sportNames[race.sport], formatDay(race.date))}
              {race.start === null ? "" : messages.at(formatClock(race.start))}
              {`, ${formatKilometres(race.distance_km)}`}
              {race.climb_m === null ? "" : messages.climb(String(race.climb_m))}
            </li>
          ))}
        </ul>
      )}
      {isReadable && !section.has_a_race && (
        <p className="m-0 text-sm text-muted-foreground">{messages.noARace}</p>
      )}
      <Shortfalls reading={section} />
    </>
  );
}

/**
 * Write the dates a weekly commitment does not happen.
 *
 * @param days - The dates, `YYYY-MM-DD`.
 * @param formatDay - How the app's language writes a day.
 * @param messages - The texts of the sections, in the app's language.
 * @returns The dates in words after a comma, empty when there are none.
 */
function skipped(
  days: readonly string[],
  formatDay: Formats["formatDay"],
  messages: SectionMessages,
): string {
  return days.length === 0 ? "" : messages.skippedOn(days.map((day) => formatDay(day)));
}

/**
 * Show the Constraints and availability section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Constraints({ section }: { readonly section: ConstraintsSection }) {
  return (
    <>
      {section.constraints !== null && <ConstraintsContent constraints={section.constraints} />}
      <Shortfalls reading={section} />
    </>
  );
}

/**
 * Show the athlete's commitments, availability, facilities and preferences.
 *
 * @param props - The constraints.
 * @param props.constraints - As the API gives them.
 * @returns The content.
 */
function ConstraintsContent({ constraints }: { readonly constraints: AthleteConstraints }) {
  const sportNames = useSportNames();
  const messages = useMessages(SECTION_MESSAGES);
  const formMessages = useMessages(FORM_MESSAGES);
  const kindNames = useMessages(COMMITMENT_KIND_NAMES);
  const intensityNames = useMessages(INTENSITY_NAMES);
  const slotNames = useMessages(SLOT_NAMES);
  const hillAccessNames = useMessages(HILL_ACCESS_NAMES);
  const { formatDay, formatMinutes, formatNumber, formatWeekdays } = useFormat();
  const { facilities, preferences } = constraints;
  const commitments = [
    ...constraints.weekly_commitments.map((commitment, index) => ({
      key: `weekly-${String(index)}-${commitment.name}`,
      text: `${messages.weeklyCommitment(commitment.name, sportNames[commitment.sport], kindNames[commitment.kind], formatWeekdays(commitment.weekdays))}${schedule(commitment, formatMinutes, messages, intensityNames)}${skipped(commitment.skipped_dates, formatDay, messages)}`,
    })),
    ...constraints.dated_commitments.map((commitment) => ({
      key: `dated-${commitment.name}-${commitment.date}`,
      text: `${messages.datedCommitment(commitment.name, sportNames[commitment.sport], kindNames[commitment.kind], formatDay(commitment.date))}${schedule(commitment, formatMinutes, messages, intensityNames)}`,
    })),
  ];
  return (
    <div className="flex flex-col gap-3 text-sm">
      <div className="flex flex-col gap-1">
        <h3 className="m-0 text-sm font-semibold">{messages.commitments}</h3>
        {commitments.length === 0 ? (
          <p className="m-0 text-muted-foreground">{messages.none}</p>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-1 p-0">
            {commitments.map((commitment) => (
              <li key={commitment.key}>{commitment.text}</li>
            ))}
          </ul>
        )}
      </div>
      <div className="flex flex-col gap-1">
        <h3 className="m-0 text-sm font-semibold">{messages.availability}</h3>
        <Fields
          fields={WEEK.map((day) => {
            const available = constraints.availability[day];
            const minutes =
              available.minutes === null ? formMessages.notSaid : formatMinutes(available.minutes);
            const slots = available.slots.map((slot) => slotNames[slot]).join(", ");
            return {
              label: formatWeekdays([day]),
              value: slots === "" ? minutes : `${minutes}, ${slots}`,
            };
          })}
        />
      </div>
      <div className="flex flex-col gap-1">
        <h3 className="m-0 text-sm font-semibold">{messages.facilitiesAndPreferences}</h3>
        <Fields
          fields={[
            { label: messages.indoorTrainer, value: yesNo(facilities.indoor_trainer, messages) },
            { label: messages.treadmill, value: yesNo(facilities.treadmill, messages) },
            {
              label: messages.pool,
              value:
                facilities.pool.weekdays.length === 0
                  ? null
                  : `${formatWeekdays(facilities.pool.weekdays)}${
                      facilities.pool.length_m === null
                        ? ""
                        : `, ${POOL_LENGTH_NAMES[facilities.pool.length_m]}`
                    }`,
            },
            {
              label: messages.hills,
              value:
                facilities.hills.access === null ? null : hillAccessNames[facilities.hills.access],
            },
            {
              label: messages.climbPerHillSession,
              value: measure(facilities.hills.climb_m_per_session, "m", formatNumber),
            },
            {
              label: messages.longRunOn,
              value:
                preferences.long_run_weekdays.length === 0
                  ? null
                  : formatWeekdays(preferences.long_run_weekdays),
            },
            {
              label: messages.restOn,
              value:
                preferences.rest_weekdays.length === 0
                  ? null
                  : formatWeekdays(preferences.rest_weekdays),
            },
          ]}
        />
      </div>
    </div>
  );
}

/**
 * Write when a commitment starts, how long it lasts and how hard it is, as far as known.
 *
 * @param commitment - The commitment.
 * @param commitment.start - Its start, `null` when not known.
 * @param commitment.duration_minutes - Its length, `null` when not known.
 * @param commitment.intensity - Its intensity, `null` when not known.
 * @param formatMinutes - How the app's language writes a duration.
 * @param messages - The texts of the sections, in the app's language.
 * @param intensityNames - The name of each intensity, in the app's language.
 * @returns The details, each after a comma, or nothing.
 */
function schedule(
  commitment: {
    readonly start: string | null;
    readonly duration_minutes: number | null;
    readonly intensity: Intensity | null;
  },
  formatMinutes: Formats["formatMinutes"],
  messages: SectionMessages,
  intensityNames: Readonly<Record<Intensity, string>>,
): string {
  const start = commitment.start === null ? "" : messages.at(formatClock(commitment.start));
  const length =
    commitment.duration_minutes === null ? "" : `, ${formatMinutes(commitment.duration_minutes)}`;
  const intensity =
    commitment.intensity === null ? "" : `, ${intensityNames[commitment.intensity]}`;
  return `${start}${length}${intensity}`;
}

/**
 * Write whether the athlete has a facility.
 *
 * @param has - True, false, or `null` when not said.
 * @param messages - The texts of the sections, in the app's language.
 * @returns "Yes", "No", or nothing when not said.
 */
function yesNo(has: boolean | null, messages: SectionMessages): string | null {
  if (has === null) {
    return null;
  }
  return has ? messages.yes : messages.no;
}
