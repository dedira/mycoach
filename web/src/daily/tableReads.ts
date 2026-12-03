/** What a write of the activities table changes, read again once it is answered. */
import { useQueryClient } from "@tanstack/react-query";

import {
  ACTIVITIES_PATH,
  FACTS_PATH,
  TODAY_PATH,
  WEEK_PATH,
  WEEK_REPLANS_LATEST_PATH,
  WEEKLY_LOAD_PATH,
} from "@/api/client";

/**
 * The reads a write of the activities table changes: the activities and the load they
 * count, the facts, the week, whose checks read them, and the debrief question.
 */
export const TABLE_READS: readonly string[] = [
  ACTIVITIES_PATH,
  FACTS_PATH,
  WEEK_PATH,
  TODAY_PATH,
  WEEKLY_LOAD_PATH,
];

/**
 * What an effort given to a session changes: the reads of a table write, and the latest
 * replan, whose check reads the efforts.
 */
export const RATING_READS: readonly string[] = [...TABLE_READS, WEEK_REPLANS_LATEST_PATH];

/**
 * Read again what a write changes, once it is answered.
 *
 * @param paths - The addresses of the reads it changes, those of the activities table by
 * default.
 * @returns The function that reads them again.
 */
export function useReadAgain(paths: readonly string[] = TABLE_READS): () => void {
  const queryClient = useQueryClient();
  return () => {
    for (const path of paths) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  };
}
