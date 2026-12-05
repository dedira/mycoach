/**
 * The Training zones section: each zone with its name and its ranges, as the API
 * computes them. A system without its references says what it needs.
 */
import type { components } from "@/api/schema";
import { type Formats, useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";

import { VALUE_NAMES, ZONE_NAMES, ZONE_SYSTEM_NAMES } from "./labels";
import { ZONE_MESSAGES } from "./messages";

type TrainingZonesSection = components["schemas"]["TrainingZonesSection"];
type ZoneRange = components["schemas"]["ZoneRange"];
type PaceRange = components["schemas"]["PaceRange"];
type ZoneSystem = components["schemas"]["ZoneSystem"];

/** The texts of the zones table, in one language. */
type ZoneMessages = (typeof ZONE_MESSAGES)["en"];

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
 * @param messages - The texts of the zones table, in the app's language.
 * @param digits - Digits it is written with.
 * @returns The range, such as "140 to 158 bpm", "up to 9.0 km/h" or "above 276 W".
 */
function zoneRange(
  range: ZoneRange,
  unit: string,
  formatNumber: Formats["formatNumber"],
  messages: ZoneMessages,
  digits = 0,
): string {
  const low = formatNumber(range.low, digits);
  if (range.high === null) {
    return messages.above(low, unit);
  }
  const high = formatNumber(range.high, digits);
  return range.low === 0 ? messages.upTo(high, unit) : messages.between(low, high, unit);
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
 * @param messages - The texts of the zones table, in the app's language.
 * @returns The range, such as "4:02 to 4:45 /km" or "slower than 6:42 /km".
 */
function paceRange(pace: PaceRange, messages: ZoneMessages): string {
  const fastest = pace.fastest_s_per_km;
  const slowest = pace.slowest_s_per_km;
  if (fastest === null) {
    return slowest === null ? messages.noRange : messages.fasterThan(minutes(slowest));
  }
  if (slowest === null) {
    return messages.slowerThan(minutes(fastest));
  }
  return messages.paceBetween(minutes(fastest), minutes(slowest));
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
  const messages = useMessages(ZONE_MESSAGES);
  const zoneNames = useMessages(ZONE_NAMES);
  const systemNames = useMessages(ZONE_SYSTEM_NAMES);
  const valueNames = useMessages(VALUE_NAMES);
  const missing = new Set(section.missing.map((m) => m.ranges));
  /**
   * Fill a cell of the table.
   *
   * @param system - The system of the column.
   * @param text - The range written, or null when there is none.
   * @returns The range, or why there is none.
   */
  const cell = (system: ZoneSystem, text: string | null) =>
    text ?? (missing.has(system) ? messages.missing : messages.noRange);
  return (
    <>
      <div className="overflow-x-auto">
        <table aria-label={messages.table} className="w-full text-left text-sm">
          <thead className="text-muted-foreground">
            <tr>
              <th className="pr-3 font-normal">{messages.zone}</th>
              <th className="pr-3 font-normal">{messages.runningHeartRate}</th>
              <th className="pr-3 font-normal">{messages.cyclingHeartRate}</th>
              <th className="pr-3 font-normal">{messages.speed}</th>
              <th className="pr-3 font-normal">{messages.pace}</th>
              <th className="font-normal">{messages.power}</th>
            </tr>
          </thead>
          <tbody>
            {section.zones.map((zone) => (
              <tr key={zone.zone}>
                <th scope="row" className="pr-3 font-medium">
                  {`${String(zone.zone)} ${zoneNames[zone.name]}`}
                </th>
                <td className="pr-3">
                  {cell(
                    "running_heart_rate",
                    zone.running_heart_rate_bpm &&
                      zoneRange(zone.running_heart_rate_bpm, "bpm", formatNumber, messages),
                  )}
                </td>
                <td className="pr-3">
                  {cell(
                    "cycling_heart_rate",
                    zone.cycling_heart_rate_bpm &&
                      zoneRange(zone.cycling_heart_rate_bpm, "bpm", formatNumber, messages),
                  )}
                </td>
                <td className="pr-3">
                  {cell(
                    "speed",
                    zone.speed_kmh &&
                      zoneRange(zone.speed_kmh, "km/h", formatNumber, messages, SPEED_DIGITS),
                  )}
                </td>
                <td className="pr-3">
                  {cell("speed", zone.pace && paceRange(zone.pace, messages))}
                </td>
                <td>
                  {cell(
                    "power",
                    zone.power_w && zoneRange(zone.power_w, "W", formatNumber, messages),
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {section.missing.map((m) => (
        <p key={m.ranges} className="m-0 text-sm">
          <span className="font-medium">{messages.systemNeeds(systemNames[m.ranges])}</span>
          {`${m.needs.map((value) => valueNames[value]).join(", ")}.`}
        </p>
      ))}
    </>
  );
}
