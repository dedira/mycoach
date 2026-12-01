/**
 * The button that asks the coach to plan the rest of this week again, and follows the job
 * until it ends. The new version is the plan at once: the week is read again, and the
 * days it changed and the coach's reason are handed to the strip.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api, WEEK_PATH } from "@/api/client";
import { freshUntilFinished } from "@/api/jobs";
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
 * @param props.onReplanned - Receives the days changed and the reason once it is the plan,
 * and `null` when the athlete asks again, so an earlier outcome is not shown as this one.
 * @returns The button and where the job is.
 */
export function ReplanThisWeek({
  onReplanned,
}: {
  readonly onReplanned: (replanned: Replanned | null) => void;
}) {
  const queryClient = useQueryClient();
  const [jobId, setJobId] = useState<string | null>(null);
  const ask = api.useMutation("post", "/api/v1/week-replans", { onSuccess: follow });

  /**
   * Follow the job replanning the week.
   *
   * @param job - The job.
   * @param job.job_id - Its identifier.
   */
  function follow(job: { job_id: string }): void {
    setJobId(job.job_id);
  }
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
  useEffect(() => {
    if (hasSucceeded) {
      void queryClient.invalidateQueries({ queryKey: ["get", WEEK_PATH] });
    }
  }, [hasSucceeded, queryClient]);
  useEffect(() => {
    if (stored != null && result !== null) {
      onReplanned({ changedDays: result.changed_days, rationale: stored.stored.plan.rationale });
    }
  }, [stored, result, onReplanned]);
  return (
    <div className="flex items-center gap-2">
      {isRunning && (
        <span className="text-xs text-muted-foreground">The coach is replanning this week.</span>
      )}
      {isStillTrying && <StillTrying />}
      {isPreviousShown && isStored && (
        <span className="text-xs text-moderate-ink">This week is replanned.</span>
      )}
      {isPreviousShown && isNotStored && (
        <span role="alert" className="text-xs text-maximal-ink">
          The coach found no version within the rules, or your inputs changed meanwhile: the week
          stays as it was. Ask again.
        </span>
      )}
      {ask.isError && <ProblemMessage error={ask.error} />}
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
