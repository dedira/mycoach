/**
 * The sections of the profile page, each a card of what the coach reads, as the API gives
 * it. A missing value is said missing with what it is used for, never filled in; a file
 * that cannot be read is named in its section.
 */
import type { ReactNode } from "react";

import type { components } from "@/api/schema";
import { Card, CardTitle } from "@/components/ui/card";
import { formatClock, formatDay, formatKilometres, formatMinutes, formatWeekdays } from "@/format";
import { SPORT_NAMES } from "@/sports";

import { WEEK } from "./constraintsDraft";
import {
  COEFFICIENT_SET_NAMES,
  COMMITMENT_KIND_NAMES,
  HILL_ACCESS_NAMES,
  INTENSITY_NAMES,
  PEAK_PRIORITY,
  SLOT_NAMES,
  SPORT_LEVEL_NAMES,
  SPORT_ROLE_NAMES,
  VALUE_NAMES,
} from "./labels";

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

/** Said by a section whose content is only free text the coach does not read yet. */
const NOTHING_RECORDED = "Nothing the coach reads is recorded here yet.";

/** Said by the Goals section when no race is a peak of the season. */
const NO_A_RACE = "No A race: the season has no phases until one is added.";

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
 * Say a section holds nothing the coach reads yet.
 *
 * @returns The line.
 */
export function NothingRecorded() {
  return <p className="m-0 text-sm text-muted-foreground">{NOTHING_RECORDED}</p>;
}

/**
 * Show the values of a section that are written, one per line.
 *
 * @param props - The values.
 * @param props.fields - Each label and its value; those without one are left out.
 * @returns The list.
 */
function Fields({ fields }: { readonly fields: readonly Field[] }) {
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
              <span className="font-normal text-muted-foreground">{`, tested ${formatDay(field.testedOn)}`}</span>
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
  return (
    <>
      {reading.unreadable_files.map((file) => (
        <p key={file} role="status" className="m-0 text-sm text-high-ink">
          {`Could not read ${file}: check the file.`}
        </p>
      ))}
      {reading.missing.map((missing) => (
        <p key={missing.value} className="m-0 text-sm">
          <span className="font-medium">{`${VALUE_NAMES[missing.value]}: missing.`}</span>{" "}
          <span className="text-muted-foreground">{missing.used_for}</span>
        </p>
      ))}
      {reading.unreadable_values.map((value) => (
        <p key={value} role="status" className="m-0 text-sm text-high-ink">
          {`${VALUE_NAMES[value]}: not readable, check how it is written.`}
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
 * @param digits - Digits after the point.
 * @returns The value, such as "230 W".
 */
function measure(value: number | null, unit: string, digits = 0): string | null {
  return value === null ? null : `${value.toFixed(digits)} ${unit}`;
}

/**
 * Show the Morphology section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Morphology({ section }: { readonly section: MorphologySection }) {
  return (
    <>
      <Fields
        fields={[
          { label: "Weight", value: measure(section.weight_kg, "kg", 1) },
          {
            label: "Set on",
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
  return (
    <>
      {section.sports.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
          {section.sports.map((entry) => (
            <li key={entry.sport}>
              <span className="font-medium">{SPORT_NAMES[entry.sport]}</span>
              {`: ${SPORT_ROLE_NAMES[entry.role]}`}
              {entry.level === null ? "" : `, ${SPORT_LEVEL_NAMES[entry.level]}`}
            </li>
          ))}
        </ul>
      )}
      <Fields
        fields={[
          {
            label: "Usual running volume",
            value:
              section.running_volume_km === null
                ? null
                : `${formatKilometres(section.running_volume_km)} a week, computed from the recorded runs`,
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
  return (
    <>
      <Fields
        fields={[
          {
            label: "Maximal heart rate",
            value: measure(section.max_heart_rate_bpm, "bpm"),
            testedOn: section.max_heart_rate_tested_on,
          },
          {
            label: "Resting heart rate",
            value: measure(section.resting_heart_rate_bpm, "bpm"),
            testedOn: section.resting_heart_rate_tested_on,
          },
          {
            label: "Lactate threshold heart rate",
            value: measure(section.lactate_threshold_bpm, "bpm"),
            testedOn: section.lactate_threshold_tested_on,
          },
          {
            label: "Heart rate impulse coefficients",
            value:
              section.coefficient_set === null
                ? null
                : `${COEFFICIENT_SET_NAMES[section.coefficient_set]} set`,
          },
          {
            label: "Threshold power (FTP)",
            value: measure(section.threshold_power_w, "W"),
            testedOn: section.threshold_power_tested_on,
          },
          {
            label: "Maximal aerobic speed (VMA)",
            value: measure(section.maximal_aerobic_speed_kmh, "km/h", 1),
            testedOn: section.maximal_aerobic_speed_tested_on,
          },
          {
            label: "Tested on",
            value: section.tested_on === null ? null : formatDay(section.tested_on),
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
  const isReadable = section.unreadable_files.length === 0;
  const hasARace = section.races.some((race) => race.priority === PEAK_PRIORITY);
  return (
    <>
      {section.races.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
          {section.races.map((race) => (
            <li key={`${race.name}-${race.date}`}>
              <span className="font-medium">{race.name}</span>
              {`, ${race.priority} race: ${SPORT_NAMES[race.sport]}, ${formatDay(race.date)}`}
              {race.start === null ? "" : ` at ${formatClock(race.start)}`}
              {`, ${formatKilometres(race.distance_km)}`}
              {race.climb_m === null ? "" : `, ${String(race.climb_m)} m of climbing`}
            </li>
          ))}
        </ul>
      )}
      {isReadable && !hasARace && <p className="m-0 text-sm text-muted-foreground">{NO_A_RACE}</p>}
      <Shortfalls reading={section} />
    </>
  );
}

/**
 * Write the dates a weekly commitment does not happen.
 *
 * @param days - The dates, `YYYY-MM-DD`.
 * @returns The dates in words after a comma, empty when there are none.
 */
function skipped(days: readonly string[]): string {
  return days.length === 0 ? "" : `, skipped on ${days.map(formatDay).join(", ")}`;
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
  const { facilities, preferences } = constraints;
  const commitments = [
    ...constraints.weekly_commitments.map((commitment, index) => ({
      key: `weekly-${String(index)}-${commitment.name}`,
      text: `${commitment.name}: ${SPORT_NAMES[commitment.sport]} ${COMMITMENT_KIND_NAMES[commitment.kind]}, every ${formatWeekdays(commitment.weekdays)}${schedule(commitment)}${skipped(commitment.skipped_dates)}`,
    })),
    ...constraints.dated_commitments.map((commitment) => ({
      key: `dated-${commitment.name}-${commitment.date}`,
      text: `${commitment.name}: ${SPORT_NAMES[commitment.sport]} ${COMMITMENT_KIND_NAMES[commitment.kind]}, ${formatDay(commitment.date)}${schedule(commitment)}`,
    })),
  ];
  return (
    <div className="flex flex-col gap-3 text-sm">
      <div className="flex flex-col gap-1">
        <h3 className="m-0 text-sm font-semibold">Commitments</h3>
        {commitments.length === 0 ? (
          <p className="m-0 text-muted-foreground">None.</p>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-1 p-0">
            {commitments.map((commitment) => (
              <li key={commitment.key}>{commitment.text}</li>
            ))}
          </ul>
        )}
      </div>
      <div className="flex flex-col gap-1">
        <h3 className="m-0 text-sm font-semibold">Availability</h3>
        <Fields
          fields={WEEK.map((day) => {
            const available = constraints.availability[day];
            const minutes =
              available.minutes === null ? "not said" : formatMinutes(available.minutes);
            const slots = available.slots.map((slot) => SLOT_NAMES[slot]).join(", ");
            return {
              label: formatWeekdays([day]),
              value: slots === "" ? minutes : `${minutes}, ${slots}`,
            };
          })}
        />
      </div>
      <div className="flex flex-col gap-1">
        <h3 className="m-0 text-sm font-semibold">Facilities and preferences</h3>
        <Fields
          fields={[
            { label: "Indoor trainer", value: yesNo(facilities.indoor_trainer) },
            { label: "Treadmill", value: yesNo(facilities.treadmill) },
            {
              label: "Pool",
              value:
                facilities.pool.weekdays.length === 0
                  ? null
                  : `${formatWeekdays(facilities.pool.weekdays)}${
                      facilities.pool.length_m === null ? "" : `, ${facilities.pool.length_m} m`
                    }`,
            },
            {
              label: "Hills",
              value:
                facilities.hills.access === null
                  ? null
                  : HILL_ACCESS_NAMES[facilities.hills.access],
            },
            {
              label: "Climb per hill session",
              value: measure(facilities.hills.climb_m_per_session, "m"),
            },
            {
              label: "Long run on",
              value:
                preferences.long_run_weekdays.length === 0
                  ? null
                  : formatWeekdays(preferences.long_run_weekdays),
            },
            {
              label: "Rest on",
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
 * @returns The details, each after a comma, or nothing.
 */
function schedule(commitment: {
  readonly start: string | null;
  readonly duration_minutes: number | null;
  readonly intensity: components["schemas"]["Intensity"] | null;
}): string {
  const start = commitment.start === null ? "" : ` at ${formatClock(commitment.start)}`;
  const length =
    commitment.duration_minutes === null ? "" : `, ${formatMinutes(commitment.duration_minutes)}`;
  const intensity =
    commitment.intensity === null ? "" : `, ${INTENSITY_NAMES[commitment.intensity]}`;
  return `${start}${length}${intensity}`;
}

/**
 * Write whether the athlete has a facility.
 *
 * @param has - True, false, or `null` when not said.
 * @returns "Yes", "No", or nothing when not said.
 */
function yesNo(has: boolean | null): string | null {
  if (has === null) {
    return null;
  }
  return has ? "Yes" : "No";
}
