/**
 * The button that asks the coach for next week, and follows the proposal until it ends.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api, WEEK_PATH } from "@/api/client";
import { freshUntilFinished, pollUntilFinished, SLOW_JOB_POLL_MS } from "@/api/jobs";
import { useJobProgress } from "@/api/useJobProgress";
import { ProblemMessage } from "@/components/ProblemMessage";
import { StillTrying } from "@/components/StillTrying";
import { Button } from "@/components/ui/button";
import { useMessages } from "@/i18n/LanguageProvider";

import { PLANNING_MESSAGES } from "./messages/week";

/** The wait between two reads of a week job. */
export const pollWhileRunning = pollUntilFinished(SLOW_JOB_POLL_MS);

/**
 * Ask the coach for next week, and follow the proposal until it ends.
 *
 * @returns The button and where the proposal is.
 */
export function PlanNextWeek() {
  const messages = useMessages(PLANNING_MESSAGES);
  const queryClient = useQueryClient();
  const [jobId, setJobId] = useState<string | null>(null);
  const ask = api.useMutation("post", "/api/v1/week-proposals", { onSuccess: follow });

  /**
   * Follow the job proposing the week.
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
    "/api/v1/week-proposals/{job_id}",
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
  const isStored =
    hasSucceeded && result !== null && result.checked !== null && result.refused === null;
  const isNotStored = hasSucceeded && !isStored;
  useEffect(() => {
    if (hasSucceeded) {
      void queryClient.invalidateQueries({ queryKey: ["get", WEEK_PATH] });
    }
  }, [hasSucceeded, queryClient]);
  return (
    <div className="flex items-center gap-2">
      {isRunning && <span className="text-xs text-muted-foreground">{messages.planning}</span>}
      {isStillTrying && <StillTrying />}
      {isPreviousShown && isStored && (
        <span className="text-xs text-moderate-ink">{messages.planned}</span>
      )}
      {isPreviousShown && isNotStored && (
        <span role="alert" className="text-xs text-maximal-ink">
          {messages.notPlanned}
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
          ask.mutate({});
        }}
      >
        {messages.planNextWeek}
      </Button>
    </div>
  );
}
