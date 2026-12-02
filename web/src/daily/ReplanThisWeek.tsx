/**
 * The button that asks the coach to plan the rest of this week again, and follows the job
 * until it ends. The new version is the plan at once: the week is read again, and the
 * days it changed and the coach's reason are handed to the strip. A replanning the coach
 * asked for by itself, after a change that departs from the plan, is found through the
 * latest one, read again after each such change, and followed the same way. One already
 * pending when the view opens is followed without saying who asked for it: the athlete
 * may have asked for it before opening the view again.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api, WEEK_PATH, WEEK_REPLANS_LATEST_PATH } from "@/api/client";
import { isNotFound } from "@/api/errors";
import { freshUntilFinished, isFinished, lastingError } from "@/api/jobs";
import { useJobProgress } from "@/api/useJobProgress";
import { ProblemMessage } from "@/components/ProblemMessage";
import { StillTrying } from "@/components/StillTrying";
import { Button } from "@/components/ui/button";

import { pollWhileRunning } from "./PlanNextWeek";

/** What a new version of this week changed, as the strip shows it. */
export interface Replanned {
  /** Days whose sessions changed, as ISO dates. */
  readonly changedDays: readonly string[];
  /** The coach's reason, in its own words. */
  readonly rationale: string;
}

/**
 * Ask the coach to replan the rest of this week, and follow the job until it ends.
 *
 * @param props - What to do with the new version.
 * @param props.planVersion - The version the strip shows, `null` before it is read or
 * without a plan; the outcome of a job is said only while its version is the one shown.
 * @param props.onReplanned - Receives the days changed and the reason once it is the plan,
 * and `null` when the athlete asks again, so an earlier outcome is not shown as this one.
 * @returns The button and where the job is.
 */
export function ReplanThisWeek({
  planVersion,
  onReplanned,
}: {
  readonly planVersion: number | null;
  readonly onReplanned: (replanned: Replanned | null) => void;
}) {
  const queryClient = useQueryClient();
  const [jobId, setJobId] = useState<string | null>(null);
  const [isByItself, setIsByItself] = useState(false);
  const [seenIds, setSeenIds] = useState<readonly string[]>([]);
  const ask = api.useMutation("post", "/api/v1/week-replans", { onSuccess: follow });
  const latest = api.useQuery("get", WEEK_REPLANS_LATEST_PATH, undefined, {
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  });

  /**
   * Follow the job replanning the week, asked for here.
   *
   * @param job - The job.
   * @param job.job_id - Its identifier.
   */
  function follow(job: { job_id: string }): void {
    setIsByItself(false);
    setJobId(job.job_id);
    setSeenIds((seen) => [...seen, job.job_id]);
    void queryClient.invalidateQueries({ queryKey: ["get", WEEK_REPLANS_LATEST_PATH] });
  }
  const found = latest.data;
  const foundPendingId = found !== undefined && !isFinished(found) ? found.job_id : null;
  const isNewFound = foundPendingId !== null && !seenIds.includes(foundPendingId);
  const latestReadAt = Math.max(latest.dataUpdatedAt, latest.errorUpdatedAt);
  const [openReadAt, setOpenReadAt] = useState<number | null>(null);
  const hasLatestAnswered = latest.status !== "pending";
  if (hasLatestAnswered && openReadAt === null) {
    setOpenReadAt(latestReadAt);
  }
  const isFirstRead = openReadAt === null || latestReadAt === openReadAt;
  if (isNewFound) {
    setSeenIds([...seenIds, foundPendingId]);
    setIsByItself(!isFirstRead);
    setJobId(foundPendingId);
  }
  const latestError = isNotFound(latest.error) ? null : lastingError(latest);
  const hasJob = jobId !== null;
  const job = api.useQuery(
    "get",
    "/api/v1/week-replans/{job_id}",
    { params: { path: { job_id: jobId ?? "" } } },
    {
      enabled: hasJob,
      refetchInterval: pollWhileRunning,
      staleTime: freshUntilFinished,
      refetchOnWindowFocus: false,
    },
  );
  const { isRunning, isPreviousShown, shownJobError, isStillTrying, hasSucceeded } = useJobProgress(
    ask,
    job,
    hasJob,
  );
  const result = job.data?.result ?? null;
  const stored = hasSucceeded && result?.refused === null ? result.checked : null;
  const isStored = stored != null;
  const isNotStored = hasSucceeded && !isStored;
  const isStoredShown = stored?.stored.version === planVersion;
  useEffect(() => {
    if (hasSucceeded) {
      void queryClient.invalidateQueries({ queryKey: ["get", WEEK_PATH] });
    }
  }, [hasSucceeded, queryClient]);
  const hasEnded = isFinished(job.data);
  useEffect(() => {
    if (hasEnded) {
      void queryClient.invalidateQueries({ queryKey: ["get", WEEK_REPLANS_LATEST_PATH] });
    }
  }, [hasEnded, queryClient]);
  useEffect(() => {
    if (stored != null && result !== null) {
      onReplanned({ changedDays: result.changed_days, rationale: stored.stored.plan.rationale });
    }
  }, [stored, result, onReplanned]);
  return (
    <div className="flex items-center gap-2">
      {isRunning && (
        <span className="text-xs text-muted-foreground">
          {isByItself
            ? "Your change departs from the plan: the coach is replanning this week."
            : "The coach is replanning this week."}
        </span>
      )}
      {isStillTrying && <StillTrying />}
      {isPreviousShown && isStored && isStoredShown && (
        <span className="text-xs text-moderate-ink">This week is replanned.</span>
      )}
      {isPreviousShown && isNotStored && (
        <span role="alert" className="text-xs text-maximal-ink">
          The coach found no version within the rules, or your inputs changed meanwhile: the week
          stays as it was. Ask again.
        </span>
      )}
      {ask.isError && <ProblemMessage error={ask.error} />}
      {latestError !== null && <ProblemMessage error={latestError} />}
      {shownJobError !== null && <ProblemMessage error={shownJobError} />}
      {isPreviousShown && job.data?.failure != null && <ProblemMessage error={job.data.failure} />}
      <Button
        variant="outline"
        size="sm"
        disabled={isRunning}
        onClick={() => {
          onReplanned(null);
          ask.mutate({});
        }}
      >
        Replan this week
      </Button>
    </div>
  );
}
