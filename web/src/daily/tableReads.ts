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
 * The reads a write of the activities table or of an effort changes: the activities and
 * the load they count, the facts, the week and the latest replan, whose checks read
 * them, and the debrief question.
 */
const TABLE_READS = [
  ACTIVITIES_PATH,
  FACTS_PATH,
  WEEK_PATH,
  TODAY_PATH,
  WEEKLY_LOAD_PATH,
  WEEK_REPLANS_LATEST_PATH,
];

/**
 * Read again what a write of the table or of an effort changes, once it is answered.
 *
 * @returns The function that reads them again.
 */
export function useReadAgain(): () => void {
  const queryClient = useQueryClient();
  return () => {
    for (const path of TABLE_READS) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  };
}
