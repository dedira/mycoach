/** The band an effort falls in, as the API's effort ranges say it, and where an effort came from. */
import type { components } from "@/api/schema";

type EffortRange = components["schemas"]["EffortRange"];
type Band = EffortRange["band"];
type EffortSource = components["schemas"]["EffortSource"];

/** Source of an effort the athlete tapped. */
export const RATED: EffortSource = "rated";

/** Source of an effort the athlete told as a level, in the chat or in a report. */
export const TOLD: EffortSource = "level";

/** The look of the badge of an unknown effort. */
export const UNKNOWN_LOOK = "border border-dashed border-zinc-400 bg-muted text-muted-foreground";

/**
 * Find the band an effort falls in, as the coach counts it.
 *
 * @param effort - The effort.
 * @param ranges - The efforts each band covers, from the API.
 * @returns The band, or `undefined` when no band covers it.
 */
export function bandOf(effort: number, ranges: readonly EffortRange[]): Band | undefined {
  return ranges.find((range) => range.lowest <= effort && effort <= range.highest)?.band;
}

/** One effort of the scale, with the band it falls in. */
export interface ScaleEffort {
  /** The effort, from 1 to 10. */
  readonly value: number;
  /** The band it falls in. */
  readonly band: Band;
}

/**
 * List every effort the bands cover, lightest first.
 *
 * @param ranges - The efforts each band covers, from the API, lightest band first.
 * @returns Each effort with its band.
 */
export function effortsOf(ranges: readonly EffortRange[]): ScaleEffort[] {
  return ranges.flatMap((range) =>
    Array.from({ length: range.highest - range.lowest + 1 }, (_, offset) => ({
      value: range.lowest + offset,
      band: range.band,
    })),
  );
}
