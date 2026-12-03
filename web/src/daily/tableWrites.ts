/** Whether a write of the activities table is on its way, so the table sends one at a time. */
import { type Mutation, useIsMutating } from "@tanstack/react-query";

import {
  EFFORTS_PATH,
  REMOVE_ACTIVITY_PATH,
  RESTORE_ACTIVITY_PATH,
  WATER_POLO_CORRECTIONS_PATH,
  WATER_POLO_REMOVALS_PATH,
  WATER_POLO_RESTORES_PATH,
  WATER_POLO_SESSIONS_PATH,
} from "@/api/client";

/**
 * Addresses of every write of the activities table: an effort tapped, an activity removed
 * or brought back, a water-polo session added, corrected, removed or brought back.
 */
const TABLE_WRITE_PATHS: ReadonlySet<unknown> = new Set([
  EFFORTS_PATH,
  REMOVE_ACTIVITY_PATH,
  RESTORE_ACTIVITY_PATH,
  WATER_POLO_SESSIONS_PATH,
  WATER_POLO_CORRECTIONS_PATH,
  WATER_POLO_REMOVALS_PATH,
  WATER_POLO_RESTORES_PATH,
]);

/**
 * Tell whether a write of the activities table is on its way, so no other is sent
 * meanwhile and their answers never race on the lines above the table.
 *
 * @returns True while any write of the table is waiting for its answer.
 */
export function useIsTableWriting(): boolean {
  return useIsMutating({ predicate: isTableWrite }) > 0;
}

/**
 * Tell whether a write of the app is one of the activities table.
 *
 * @param mutation - The write.
 * @returns True for a write of the table.
 */
function isTableWrite(mutation: Mutation): boolean {
  return TABLE_WRITE_PATHS.has(mutation.options.mutationKey?.[1]);
}
