/**
 * The strip of the current week: each day's planned sessions and fixed commitments with
 * their effort band, whether the week passes the rules, and the button that asks the
 * coach for next week.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api, CURRENT_WEEK, WEEK_PATH } from "@/api/client";
import {
  freshUntilFinished,
  isFinished,
  lastingError,
  pollUntilFinished,
  SLOW_JOB_POLL_MS,
  SUCCEEDED,
} from "@/api/jobs";
import type { components } from "@/api/schema";
import { useKeepsFailing } from "@/api/useKeepsFailing";
import { ProblemMessage } from "@/components/ProblemMessage";
import { StillTrying } from "@/components/StillTrying";
import { ReadProblem } from "@/components/ReadProblem";
import { EffortBadge, REST, type Tone } from "@/components/EffortBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DISPLAY_LOCALE, formatMinutes, parseDay } from "@/format";
import { cn } from "@/lib/utils";

import { isoDay, weekDays } from "./days";

type PlannedWeek = components["schemas"]["PlannedWeek"];

/** The wait between two reads of a week proposal. */
const pollWhileRunning = pollUntilFinished(SLOW_JOB_POLL_MS);

/** One line of a day: a planned session or a fixed commitment. */
interface DayItem {
  /** Its name. */
  readonly name: string;
  /** Its duration and zone, as shown. */
  readonly detail: string;
  /** Its effort band, as the API gives it; `null` when unknown. */
  readonly tone: Tone | null;
  /** The zone, shown beside the band. */
  readonly zone: string | undefined;
}

/** How a day is named in the strip, such as "Thu 26". */
const DAY_LABEL = new Intl.DateTimeFormat(DISPLAY_LOCALE, { weekday: "short", day: "numeric" });

/**
 * Show the current week.
 *
 * @returns The strip.
 */
export function WeekStrip() {
  const week = api.useQuery("get", WEEK_PATH, {
    params: { path: { week: CURRENT_WEEK } },
  });
  return (
    <Card aria-labelledby="week-title">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="week-title" className="m-0 text-[15px] font-semibold">
          {week.data === undefined ? "This week" : `This week, from ${week.data.week_start}`}
        </h2>
        <div className="flex flex-wrap items-center gap-3">
          {week.data !== undefined && <Verdict week={week.data} />}
          <PlanNextWeek />
        </div>
      </div>
      {week.isPending && <p className="m-0 text-sm text-muted-foreground">Loading the week.</p>}
      <ReadProblem read={week} />
      {week.data !== undefined && <Days week={week.data} />}
    </Card>
  );
}

/**
 * Say whether the week passes every rule.
 *
 * @param props - The week.
 * @param props.week - The planned week and its checks.
 * @returns The verdict, or nothing when the week has no plan.
 */
function Verdict({ week }: { readonly week: PlannedWeek }) {
  const { checked } = week;
  if (checked === null) {
    return null;
  }
  const broken = new Set(checked.report.violations.map((finding) => finding.check)).size;
  const isClean = broken === 0;
  return (
    <span className={cn("text-xs", isClean ? "text-moderate-ink" : "text-maximal-ink")}>
      {isClean ? "Passes every rule" : `Breaks ${String(broken)} rule${broken === 1 ? "" : "s"}`}
    </span>
  );
}

/**
 * Show the seven days of the week, today framed.
 *
 * @param props - The week.
 * @param props.week - The planned week.
 * @returns The days.
 */
function Days({ week }: { readonly week: PlannedWeek }) {
  const plan = week.checked?.stored.plan;
  const hasPlan = plan !== undefined;
  const bands = new Map(week.zone_bands.map((zoneBand) => [zoneBand.zone, zoneBand.band]));
  const today = isoDay(new Date());
  const days = weekDays(week.week_start).map((day) => {
    const sessions: DayItem[] = (plan?.sessions ?? [])
      .filter((session) => session.day === day)
      .map((session) => ({
        name: session.title,
        detail: formatMinutes(session.duration_minutes),
        tone: bands.get(session.zone) ?? null,
        zone: `zone ${String(session.zone)}`,
      }));
    const commitments: DayItem[] = (plan?.commitments ?? [])
      .filter((commitment) => commitment.day === day)
      .map((commitment) => ({
        name: commitment.name,
        detail:
          commitment.duration_minutes === null
            ? "fixed"
            : formatMinutes(commitment.duration_minutes),
        tone: commitment.intensity,
        zone: undefined,
      }));
    return { day, items: [...commitments, ...sessions], isToday: day === today };
  });
  if (!hasPlan) {
    return <p className="m-0 text-sm text-muted-foreground">No plan for this week yet.</p>;
  }
  return (
    <ul className="m-0 grid list-none grid-cols-[repeat(auto-fit,minmax(140px,1fr))] gap-2 p-0">
      {days.map(({ day, items, isToday }) => (
        <li
          key={day}
          aria-current={isToday ? "date" : undefined}
          className={cn(
            "flex flex-col gap-2.5 rounded-lg border p-3",
            isToday ? "border-primary bg-background" : "border-border bg-card",
          )}
        >
          <div className="flex items-baseline justify-between">
            <span className="text-xs font-semibold text-muted-foreground">
              {DAY_LABEL.format(parseDay(day))}
            </span>
            {isToday && <span className="text-[11px] font-semibold">Today</span>}
          </div>
          {items.length === 0 && <EffortBadge tone={REST} />}
          {items.map((item, position) => (
            <div key={position} className="flex flex-col gap-1">
              <span className="text-[13px] font-semibold">{item.name}</span>
              <span className="text-xs text-muted-foreground">{item.detail}</span>
              {item.tone !== null && (
                <EffortBadge
                  tone={item.tone}
                  {...(item.zone === undefined ? {} : { suffix: item.zone })}
                />
              )}
            </div>
          ))}
        </li>
      ))}
    </ul>
  );
}

/**
 * Ask the coach for next week, and follow the proposal until it ends.
 *
 * @returns The button and where the proposal is.
 */
function PlanNextWeek() {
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
  const jobError = lastingError(job);
  const hasLastingFailure = jobError !== null;
  const isRunning = ask.isPending || (hasJob && !hasLastingFailure && !isFinished(job.data));
  const isPreviousShown = !isRunning && !ask.isError;
  const isAskSent = ask.isPending || ask.isError;
  const shownJobError = isAskSent ? null : jobError;
  const keepsFailing = useKeepsFailing(job);
  const isStillTrying = keepsFailing && isRunning && !isAskSent;
  const hasSucceeded = job.data?.status === SUCCEEDED;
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
      {isRunning && (
        <span className="text-xs text-muted-foreground">The coach is planning next week.</span>
      )}
      {isStillTrying && <StillTrying />}
      {isPreviousShown && isStored && (
        <span className="text-xs text-moderate-ink">Next week is planned.</span>
      )}
      {isPreviousShown && isNotStored && (
        <span role="alert" className="text-xs text-maximal-ink">
          The coach proposed a week that breaks the rules or your inputs changed meanwhile: nothing
          was stored. Ask again.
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
        Plan next week
      </Button>
    </div>
  );
}
