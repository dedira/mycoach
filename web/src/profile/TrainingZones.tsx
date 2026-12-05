/**
 * The Training zones section: each zone with its name and its ranges, as the API
 * computes them. A system without its references says what it needs.
 */
import type { components } from "@/api/schema";
import { type Formats, useFormat } from "@/format";

import { VALUE_NAMES } from "./labels";

type TrainingZonesSection = components["schemas"]["TrainingZonesSection"];
type ZoneRange = components["schemas"]["ZoneRange"];
type PaceRange = components["schemas"]["PaceRange"];
type ZoneName = components["schemas"]["ZoneName"];
type ZoneSystem = components["schemas"]["ZoneSystem"];

/** The name of each zone. */
const ZONE_NAMES: Readonly<Record<ZoneName, string>> = {
  recovery: "Recovery",
  endurance: "Endurance",
  tempo: "Tempo",
  threshold: "Threshold",
  vo2max: "VO2max",
  anaerobic: "Anaerobic",
  sprint: "Sprint",
};

/** The name of each system of ranges, said when its references are missing. */
const SYSTEM_NAMES: Readonly<Record<ZoneSystem, string>> = {
  running_heart_rate: "Running heart rate ranges",
  cycling_heart_rate: "Cycling heart rate ranges",
  speed: "Speed and pace ranges",
  power: "Power ranges",
};

/** Said in a cell of a zone the system gives no range. */
const NO_RANGE = "none";

/** Said in a cell of a system whose references are missing. */
const MISSING = "missing";

/** Seconds in a minute, to write a pace. */
const SECONDS_PER_MINUTE = 60;

/** Digits of a speed, as the API rounds it. */
const SPEED_DIGITS = 1;

/**
 * Write a range with its unit.
 *
 * @param range - The range, as the API gives it.
 * @param unit - Its unit.
 * @param formatNumber - How the app's language writes a number.
 * @param digits - Digits it is written with.
 * @returns The range, such as "140 to 158 bpm", "up to 9.0 km/h" or "above 276 W".
 */
function zoneRange(
  range: ZoneRange,
  unit: string,
  formatNumber: Formats["formatNumber"],
  digits = 0,
): string {
  const low = formatNumber(range.low, digits);
  if (range.high === null) {
    return `above ${low} ${unit}`;
  }
  const high = formatNumber(range.high, digits);
  return range.low === 0 ? `up to ${high} ${unit}` : `${low} to ${high} ${unit}`;
}

/**
 * Write a pace in minutes and seconds.
 *
 * @param seconds - Whole seconds per kilometre.
 * @returns The pace, such as "4:02".
 */
function minutes(seconds: number): string {
  const whole = Math.floor(seconds / SECONDS_PER_MINUTE);
  const rest = String(seconds % SECONDS_PER_MINUTE).padStart(2, "0");
  return `${String(whole)}:${rest}`;
}

/**
 * Write a pace range per kilometre.
 *
 * @param pace - The range, as the API gives it.
 * @returns The range, such as "4:02 to 4:45 /km" or "slower than 6:42 /km".
 */
function paceRange(pace: PaceRange): string {
  const fastest = pace.fastest_s_per_km;
  const slowest = pace.slowest_s_per_km;
  if (fastest === null) {
    return slowest === null ? NO_RANGE : `faster than ${minutes(slowest)} /km`;
  }
  if (slowest === null) {
    return `slower than ${minutes(fastest)} /km`;
  }
  return `${minutes(fastest)} to ${minutes(slowest)} /km`;
}

/**
 * Show the Training zones section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The zones table, and what each system without ranges needs.
 */
export function TrainingZones({ section }: { readonly section: TrainingZonesSection }) {
  const { formatNumber } = useFormat();
  const missing = new Set(section.missing.map((m) => m.ranges));
  /**
   * Fill a cell of the table.
   *
   * @param system - The system of the column.
   * @param text - The range written, or null when there is none.
   * @returns The range, or why there is none.
   */
  const cell = (system: ZoneSystem, text: string | null) =>
    text ?? (missing.has(system) ? MISSING : NO_RANGE);
  return (
    <>
      <div className="overflow-x-auto">
        <table aria-label="Training zones" className="w-full text-left text-sm">
          <thead className="text-muted-foreground">
            <tr>
              <th className="pr-3 font-normal">Zone</th>
              <th className="pr-3 font-normal">Heart rate, running</th>
              <th className="pr-3 font-normal">Heart rate, cycling</th>
              <th className="pr-3 font-normal">Speed</th>
              <th className="pr-3 font-normal">Pace</th>
              <th className="font-normal">Power</th>
            </tr>
          </thead>
          <tbody>
            {section.zones.map((zone) => (
              <tr key={zone.zone}>
                <th scope="row" className="pr-3 font-medium">
                  {`${String(zone.zone)} ${ZONE_NAMES[zone.name]}`}
                </th>
                <td className="pr-3">
                  {cell(
                    "running_heart_rate",
                    zone.running_heart_rate_bpm &&
                      zoneRange(zone.running_heart_rate_bpm, "bpm", formatNumber),
                  )}
                </td>
                <td className="pr-3">
                  {cell(
                    "cycling_heart_rate",
                    zone.cycling_heart_rate_bpm &&
                      zoneRange(zone.cycling_heart_rate_bpm, "bpm", formatNumber),
                  )}
                </td>
                <td className="pr-3">
                  {cell(
                    "speed",
                    zone.speed_kmh && zoneRange(zone.speed_kmh, "km/h", formatNumber, SPEED_DIGITS),
                  )}
                </td>
                <td className="pr-3">{cell("speed", zone.pace && paceRange(zone.pace))}</td>
                <td>{cell("power", zone.power_w && zoneRange(zone.power_w, "W", formatNumber))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {section.missing.map((m) => (
        <p key={m.ranges} className="m-0 text-sm">
          <span className="font-medium">{`${SYSTEM_NAMES[m.ranges]} need: `}</span>
          {`${m.needs.map((value) => VALUE_NAMES[value]).join(", ")}.`}
        </p>
      ))}
    </>
  );
}
