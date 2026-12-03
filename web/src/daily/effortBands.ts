/** The band an effort falls in, as the API's effort ranges say it. */
import type { components } from "@/api/schema";

type EffortRange = components["schemas"]["EffortRange"];
type Band = EffortRange["band"];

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
