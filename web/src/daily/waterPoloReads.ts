/**
 * What a water-polo write of the activities table changes, read again once it is
 * answered.
 */
import { useQueryClient } from "@tanstack/react-query";

import { ACTIVITIES_PATH, FACTS_PATH, TODAY_PATH, WEEK_PATH, WEEKLY_LOAD_PATH } from "@/api/client";

/** The reads a water-polo write changes. */
const CHANGED_READS = [ACTIVITIES_PATH, FACTS_PATH, WEEK_PATH, TODAY_PATH, WEEKLY_LOAD_PATH];

/**
 * Read again what a water-polo write changes: the activities and the load they count,
 * the facts, the week, whose checks read them, and the debrief question.
 *
 * @returns The function that reads them again.
 */
export function useReadAgainAfterWaterPolo(): () => void {
  const queryClient = useQueryClient();
  return () => {
    for (const path of CHANGED_READS) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  };
}
