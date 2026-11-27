/**
 * The button that fetches the latest activities from the activity platform, and where
 * the fetch is: running, what it brought, or why it failed. A fetch still running when
 * the view opens is found again and followed.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api, FETCHES_LATEST_PATH, TODAY_PATH, WEEK_PATH } from "@/api/client";
import { isProblem } from "@/api/errors";
import { isLasting, pollUntilOver } from "@/api/jobs";
import type { components } from "@/api/schema";
import { isFinished, SUCCEEDED } from "@/chat/Exchange";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";
import { formatDay } from "@/format";

type FetchJob = components["schemas"]["FetchJobAnswer"];
type FetchReply = components["schemas"]["FetchReply"];
type ErrorKind = components["schemas"]["ErrorKind"];

/** How often a fetch still running is asked about again. */
const POLL_MS = 2_000;

/** The kind of problem the API answers when no fetch was ever asked for. */
const NOT_FOUND: ErrorKind = "not_found";

/** The wait between two reads of a fetch. */
const pollWhileRunning = pollUntilOver<FetchJob>(POLL_MS, isFinished);

/**
 * Show the button and where the latest fetch is.
 *
 * @returns The button and its status.
 */
export function FetchActivities() {
  const queryClient = useQueryClient();
  const [startedId, setStartedId] = useState<string | null>(null);
  const latest = api.useQuery("get", FETCHES_LATEST_PATH, undefined, {
    staleTime: Infinity,
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  const start = api.useMutation("post", "/api/v1/fetches", { onSuccess: follow });

  /**
   * Follow the fetch just asked for.
   *
   * @param job - The job, or the one already queued or running.
   * @param job.job_id - Its identifier.
   */
  function follow(job: { job_id: string }): void {
    setStartedId(job.job_id);
  }
  const followedId = startedId ?? latest.data?.job_id ?? null;
  const hasJob = followedId !== null;
  const job = api.useQuery(
    "get",
    "/api/v1/fetches/{job_id}",
    { params: { path: { job_id: followedId ?? "" } } },
    { enabled: hasJob, refetchInterval: pollWhileRunning },
  );
  const isNeverFetched = isProblem(latest.error) && latest.error.kind === NOT_FOUND;
  const hasLatestFailure = latest.isError && !isNeverFetched;
  const hasLastingFailure = job.isError && isLasting(job.error);
  const isRunning = start.isPending || (hasJob && !hasLastingFailure && !isFinished(job.data));
  const result = job.data?.status === SUCCEEDED ? job.data.result : null;
  const sawRunning = useRef(false);
  useEffect(() => {
    if (isRunning) {
      sawRunning.current = true;
    }
    const hasJustSucceeded = sawRunning.current && result !== null;
    if (hasJustSucceeded) {
      sawRunning.current = false;
      void queryClient.invalidateQueries({ queryKey: ["get", TODAY_PATH] });
      void queryClient.invalidateQueries({ queryKey: ["get", WEEK_PATH] });
    }
  }, [isRunning, result, queryClient]);
  return (
    <div className="flex flex-wrap items-center gap-2">
      {isRunning && (
        <span className="text-xs text-muted-foreground">Fetching the latest activities.</span>
      )}
      {!isRunning && result !== null && <Fetched reply={result} />}
      {hasLatestFailure && <ProblemMessage error={latest.error} />}
      {start.isError && <ProblemMessage error={start.error} />}
      {job.isError && <ProblemMessage error={job.error} />}
      {job.data?.failure != null && <ProblemMessage error={job.data.failure} />}
      <Button
        variant="outline"
        size="sm"
        disabled={isRunning}
        onClick={() => {
          start.mutate({});
        }}
      >
        Fetch latest activities
      </Button>
    </div>
  );
}

/**
 * Say what the last fetch brought.
 *
 * @param props - What it brought.
 * @param props.reply - The window fetched, its activities and those set aside.
 * @returns The sentence.
 */
function Fetched({ reply }: { readonly reply: FetchReply }) {
  const count = reply.activities.length;
  const setAside = Object.keys(reply.issues).length;
  const activities = `${String(count)} activit${count === 1 ? "y" : "ies"}`;
  const span = `from ${formatDay(reply.since)} to ${formatDay(reply.until)}`;
  const aside = setAside === 0 ? "" : `, ${String(setAside)} set aside for impossible measurements`;
  return (
    <span className="text-xs text-muted-foreground">
      Fetched {activities} {span}
      {aside}.
    </span>
  );
}
