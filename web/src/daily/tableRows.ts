/**
 * The rows of the activities table: the recorded activities and the reported water-polo
 * sessions of a page, newest day first.
 */
import type { components } from "@/api/schema";

type ListedActivity = components["schemas"]["ListedActivity"];
type ListedWaterPolo = components["schemas"]["ListedWaterPolo"];

/** Characters of a day written as `YYYY-MM-DD`. */
export const ISO_DAY_LENGTH = 10;

/** Key part of the one water-polo row a day has for the sessions told in the chat. */
const TOLD_KEY = "told";

/** One row of the table: a recorded activity or a reported water-polo session. */
export type TableRow =
  | { readonly key: string; readonly activity: ListedActivity; readonly waterPolo?: undefined }
  | { readonly key: string; readonly waterPolo: ListedWaterPolo; readonly activity?: undefined };

/**
 * Put the activities and the water-polo sessions of a page in one list, newest day first,
 * the recorded activities of a day before its reported sessions.
 *
 * @param activities - The recorded activities, newest first, as the page lists them.
 * @param waterPolo - The reported water-polo sessions, newest first, as the page lists them.
 * @returns The rows.
 */
export function tableRows(
  activities: readonly ListedActivity[],
  waterPolo: readonly ListedWaterPolo[],
): TableRow[] {
  const recorded = activities.map((activity, place) => ({
    day: activity.start_local.slice(0, ISO_DAY_LENGTH),
    place,
    row: { key: activity.activity_id, activity } satisfies TableRow,
  }));
  const reported = waterPolo.map((session, place) => ({
    day: session.day,
    place: activities.length + place,
    row: {
      key: `water-polo-${session.day}-${session.session_id ?? TOLD_KEY}`,
      waterPolo: session,
    } satisfies TableRow,
  }));
  return [...recorded, ...reported]
    .sort((one, other) =>
      one.day === other.day ? one.place - other.place : other.day.localeCompare(one.day),
    )
    .map((item) => item.row);
}
