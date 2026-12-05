/**
 * The button that fetches the activities from the activity platform, from the first day
 * the athlete picks or over the default window when none is picked, and where the fetch
 * is: running, what it brought, or why it failed. A fetch still running when the view
 * opens is found again and followed; once a fetch seen running or asked for here
 * succeeds, the activities and the week are read again, and the day picked is cleared.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import {
  ACTIVITIES_PATH,
  api,
  FETCH_JOB_PATH,
  FETCHES_LATEST_PATH,
  FETCHES_PATH,
  TODAY_PATH,
  WEEK_PATH,
  WEEK_REPLANS_LATEST_PATH,
} from "@/api/client";
import { isConflict, isNotFound } from "@/api/errors";
import {
  freshUntilFinished,
  isFinished,
  lastingError,
  pollUntilFinished,
  retryWhilePassing,
  SLOW_JOB_POLL_MS,
  SUCCEEDED,
} from "@/api/jobs";
import type { components } from "@/api/schema";
import { useKeepsFailing } from "@/api/useKeepsFailing";
import { ProblemMessage } from "@/components/ProblemMessage";
import { StillTrying } from "@/components/StillTrying";
import { Button } from "@/components/ui/button";
import { useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";

import { isoDay } from "./days";
import { ACTIVITIES_MESSAGES } from "./messages/activities";

type FetchReply = components["schemas"]["FetchReply"];

/** The wait between two reads of a fetch. */
const pollWhileRunning = pollUntilFinished(SLOW_JOB_POLL_MS);

/** The wait before the last fetch is read again after a failure that may pass. */
const retryLatest = retryWhilePassing(SLOW_JOB_POLL_MS);

/**
 * Show the button and where the latest fetch is.
 *
 * @returns The button and its status.
 */
export function FetchActivities() {
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const queryClient = useQueryClient();
  const [startedId, setStartedId] = useState<string | null>(null);
  const [since, setSince] = useState("");
  const awaitedId = useRef<string | null>(null);
  const latest = api.useQuery("get", FETCHES_LATEST_PATH, undefined, {
    staleTime: Infinity,
    gcTime: 0,
    refetchInterval: retryLatest,
    refetchOnWindowFocus: false,
  });
  const start = api.useMutation("post", FETCHES_PATH, {
    onSuccess: follow,
    onError: followRunning,
  });

  /**
   * Follow the fetch just asked for, and await its end to read again what it changed.
   *
   * @param job - The job, or the one already queued or running.
   * @param job.job_id - Its identifier.
   */
  function follow(job: { job_id: string }): void {
    awaitedId.current = job.job_id;
    setStartedId(job.job_id);
  }

  /**
   * Follow the fetch running on the server when a new one is refused for clashing with
   * it: the last fetch is read again and followed as if asked for here, today and the
   * week read again once it succeeds, even if it ended meanwhile. A fetch started here is
   * never replaced, since the button is only enabled once it ended. When no fetch can be
   * found again, the clash is told.
   *
   * @param error - Why the new fetch was refused.
   */
  function followRunning(error: unknown): void {
    if (isConflict(error)) {
      setStartedId(null);
      void queryClient.invalidateQueries({ queryKey: ["get", FETCHES_LATEST_PATH] });
    }
  }
  const found = latest.data;
  const isClash = isConflict(start.error);
  const isFoundAfterClash =
    isClash && found !== undefined && latest.dataUpdatedAt >= start.submittedAt;
  useEffect(() => {
    if (found === undefined) {
      return;
    }
    if (isFoundAfterClash) {
      awaitedId.current = found.job_id;
      return;
    }
    const isFoundRunning = !isFinished(found);
    if (isFoundRunning) {
      awaitedId.current ??= found.job_id;
    }
  }, [found, isFoundAfterClash]);
  const followedId = startedId ?? found?.job_id ?? null;
  const job = api.useQuery(
    "get",
    FETCH_JOB_PATH,
    { params: { path: { job_id: followedId ?? "" } } },
    {
      enabled: followedId !== null,
      refetchInterval: pollWhileRunning,
      staleTime: freshUntilFinished,
      refetchOnWindowFocus: false,
    },
  );
  const { data } = job;
  const isNeverFetched = isNotFound(latest.error);
  const hasStarted = startedId !== null;
  const jobError = lastingError(job);
  const hasLastingFailure = jobError !== null;
  const isReadRunning = data !== undefined && !isFinished(data) && !hasLastingFailure;
  const isStartedUnread = hasStarted && data === undefined && !hasLastingFailure;
  const isFoundRunning = found !== undefined && !isFinished(found);
  const isFoundUnread = !hasStarted && isFoundRunning && data === undefined && !hasLastingFailure;
  const lastAnswerAt = Math.max(latest.dataUpdatedAt, latest.errorUpdatedAt);
  const hasLatestAnsweredSince = lastAnswerAt >= start.submittedAt;
  const isClashRead = isClash && !hasLatestAnsweredSince;
  const isRunning =
    start.isPending || isClashRead || isStartedUnread || isFoundUnread || isReadRunning;
  const result = data?.status === SUCCEEDED ? data.result : null;
  const isOver = !isRunning;
  const isClashFollowed = isClashRead || isFoundAfterClash;
  const hasStartFailed = start.isError && !isClashFollowed;
  const isStartAsked = start.isPending || hasStartFailed;
  const isPreviousShown = isOver && !hasStartFailed;
  const isLatestErrorShown = !isNeverFetched && !hasStarted && !isStartAsked;
  const shownLatestError = isLatestErrorShown ? lastingError(latest) : null;
  const shownJobError = isStartAsked ? null : jobError;
  const jobKeepsFailing = useKeepsFailing(job);
  const latestKeepsFailing = useKeepsFailing(latest);
  const isStillTrying =
    !isStartAsked && ((isRunning && jobKeepsFailing) || (!hasStarted && latestKeepsFailing));
  useEffect(() => {
    if (data === undefined) {
      return;
    }
    const isRunningJob = !isFinished(data);
    if (isRunningJob) {
      awaitedId.current = data.job_id;
    }
    const hasAwaitedSucceeded = data.job_id === awaitedId.current && data.status === SUCCEEDED;
    if (hasAwaitedSucceeded) {
      awaitedId.current = null;
      setSince("");
      for (const path of [ACTIVITIES_PATH, WEEK_PATH, TODAY_PATH, WEEK_REPLANS_LATEST_PATH]) {
        void queryClient.invalidateQueries({ queryKey: ["get", path] });
      }
    }
  }, [data, queryClient]);
  return (
    <div className="flex flex-wrap items-end gap-2">
      {isRunning && <span className="text-xs text-muted-foreground">{messages.fetching}</span>}
      {isStillTrying && <StillTrying />}
      {isPreviousShown && result !== null && <Fetched reply={result} />}
      {isPreviousShown && data?.failure != null && <ProblemMessage error={data.failure} />}
      {shownLatestError !== null && <ProblemMessage error={shownLatestError} />}
      {hasStartFailed && <ProblemMessage error={start.error} />}
      {shownJobError !== null && <ProblemMessage error={shownJobError} />}
      <label className="flex flex-col gap-1 text-xs font-medium text-zinc-700">
        {messages.fetchSince}
        <input
          type="date"
          value={since}
          max={isoDay(new Date())}
          disabled={isRunning}
          onChange={(event) => {
            setSince(event.target.value);
          }}
          aria-describedby="fetch-since-hint"
          className="h-8 rounded-md border border-border bg-card px-2 text-[13px] font-normal text-foreground"
        />
      </label>
      <span id="fetch-since-hint" className="sr-only">
        {messages.fetchSinceHint}
      </span>
      <Button
        variant="outline"
        size="sm"
        disabled={isRunning}
        onClick={() => {
          start.mutate(since === "" ? {} : { body: { since } });
        }}
      >
        {messages.fetch}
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
  const { formatDay } = useFormat();
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const count = reply.activities.length;
  const setAside = Object.values(reply.issues).filter((found) => found.length > 0).length;
  return (
    <span className="text-xs text-muted-foreground">
      {messages.fetched(count, formatDay(reply.since), formatDay(reply.until), setAside)}
    </span>
  );
}
