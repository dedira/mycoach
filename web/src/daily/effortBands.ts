/** The band an effort falls in, as the API's effort ranges say it, and where an effort came from. */
import type { components } from "@/api/schema";

type EffortRange = components["schemas"]["EffortRange"];
type Band = EffortRange["band"];
type EffortSource = components["schemas"]["EffortSource"];

/** Source of an effort the athlete tapped. */
export const RATED: EffortSource = "rated";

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
