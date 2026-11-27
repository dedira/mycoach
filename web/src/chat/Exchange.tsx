/**
 * One exchange of the chat: the athlete's message, then what the coach made of it, read
 * from the job processing it until that job ends.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api, FACTS_PATH, MEMORY_PATH, TODAY_PATH, WEEK_PATH } from "../api/client";
import { isProblem } from "../api/errors";
import { passesByItself } from "../api/queryClient";
import type { components } from "../api/schema";
import { ProblemMessage } from "../components/ProblemMessage";
import { describeFact } from "./describeFact";

type MessageJob = components["schemas"]["MessageJobAnswer"];
type MessageReply = components["schemas"]["MessageReply"];
type ProcessingOutcome = components["schemas"]["ProcessingOutcome"];
type ProposalOutcome = components["schemas"]["ProposalOutcome"];

/** How often a message still being processed is asked about again. */
export const POLL_MS = 1_000;

/** Status of a job that ended with what came of the message. */
export const SUCCEEDED: MessageJob["status"] = "succeeded";

/** Status of a job that ended without processing the message. */
const FAILED: MessageJob["status"] = "failed";

/** Outcome of a message the coach understood. */
const UNDERSTOOD = "understood" satisfies ProcessingOutcome;

/** Statuses of a job that is over: it will not change any more. */
const FINISHED: ReadonlySet<MessageJob["status"]> = new Set([SUCCEEDED, FAILED]);

/** What the athlete is told for each way a message was not understood. */
const ADVICE: Readonly<Record<Exclude<ProcessingOutcome, typeof UNDERSTOOD>, string>> = {
  retry_later:
    "Your message is saved, but the coach could not process it now. Send it again later.",
  not_understood:
    "Your message is saved, but the coach could not understand it. Rephrase it and send it again.",
  not_processed: "Your message is saved, but the coach could not process it.",
};

/**
 * Tell whether a job is over.
 *
 * @param job - The job, `undefined` before it is first read.
 * @returns Whether it succeeded or failed.
 */
export function isFinished(job: { readonly status: MessageJob["status"] } | undefined): boolean {
  return job !== undefined && FINISHED.has(job.status);
}

/**
 * Say how long to wait before asking about a job again.
 *
 * @param query - The query reading the job.
 * @param query.state - What it read last.
 * @param query.state.data - The job as last read.
 * @param query.state.error - What its last read failed with, `null` when it did not.
 * @returns The wait, or `false` once the job is over or the API answers a problem that
 * will not pass by itself, such as a job it does not know; a busy server, a server away
 * or an answer without a problem, as from a restarting proxy, is asked about again.
 */
function pollUntilFinished(query: {
  state: { data: MessageJob | undefined; error: unknown };
}): number | false {
  const { data, error } = query.state;
  const isLasting = isProblem(error) && !passesByItself(error);
  return isFinished(data) || isLasting ? false : POLL_MS;
}

/**
 * Say how long a job read stays fresh: for ever once the job is over, since it will not
 * change, so a finished exchange is never read again.
 *
 * @param query - The query reading the job.
 * @param query.state - What it read last.
 * @param query.state.data - The job as last read.
 * @returns How long the read stays fresh, in milliseconds.
 */
function freshUntilFinished(query: { state: { data: MessageJob | undefined } }): number {
  return isFinished(query.state.data) ? Infinity : 0;
}

/**
 * Show one message and what came of it.
 *
 * @param props - The exchange.
 * @param props.jobId - The job processing the message.
 * @param props.sentText - The words the athlete sent from this screen, shown until the
 * coach returns the message as saved; `undefined` for a message sent before.
 * @returns The exchange.
 */
export function Exchange({
  jobId,
  sentText,
}: {
  readonly jobId: string;
  readonly sentText: string | undefined;
}) {
  const queryClient = useQueryClient();
  const job = api.useQuery(
    "get",
    "/api/v1/messages/{job_id}",
    { params: { path: { job_id: jobId } } },
    {
      refetchInterval: pollUntilFinished,
      staleTime: freshUntilFinished,
      refetchOnWindowFocus: false,
    },
  );
  const { data } = job;
  const hasReadFailure = job.isError && !isFinished(data);
  const hasSucceeded = data?.status === SUCCEEDED;
  useEffect(() => {
    if (hasSucceeded) {
      for (const path of [TODAY_PATH, MEMORY_PATH, FACTS_PATH, WEEK_PATH]) {
        void queryClient.invalidateQueries({ queryKey: ["get", path] });
      }
    }
  }, [hasSucceeded, queryClient]);
  const text = data?.result?.message.text ?? sentText;
  const hasText = text !== undefined;
  return (
    <article className="flex flex-col gap-2">
      <p className="m-0 max-w-[75%] self-end rounded-2xl rounded-br-sm bg-primary px-3.5 py-2.5 text-sm whitespace-pre-wrap text-primary-foreground">
        {hasText ? text : "Your last message"}
      </p>
      <div
        className="flex max-w-[85%] flex-col gap-1.5 self-start rounded-2xl rounded-bl-sm border border-border bg-background px-3.5 py-3 text-sm [&_p]:m-0 [&_ul]:m-0 [&_ul]:pl-4"
        aria-live="polite"
      >
        {hasReadFailure && <ProblemMessage error={job.error} />}
        {data !== undefined && <JobView job={data} isStopped={job.isError} />}
      </div>
    </article>
  );
}

/**
 * Show where the processing of a message is, or what came of it.
 *
 * @param props - The job.
 * @param props.job - The job processing the message, as last read.
 * @param props.isStopped - Whether its last read failed: it is then no longer said to be
 * read, the failure is shown instead.
 * @returns The coach's side of the exchange.
 */
function JobView({ job, isStopped }: { readonly job: MessageJob; readonly isStopped: boolean }) {
  const isWaiting = !isFinished(job) && !isStopped;
  const { failure, result } = job;
  const hasFailed = job.status === FAILED;
  const hasFailedWithReason = hasFailed && failure !== null;
  const hasFailedSilently = hasFailed && failure === null;
  const hasSucceededWithoutReply = job.status === SUCCEEDED && result === null;
  return (
    <>
      {isWaiting && <p>The coach is reading your message.</p>}
      {hasFailedWithReason && <ProblemMessage error={failure} />}
      {(hasFailedSilently || hasSucceededWithoutReply) && (
        <p role="alert">{ADVICE.not_processed}</p>
      )}
      {result !== null && <ReplyView reply={result} />}
    </>
  );
}

/**
 * Show what the coach recorded and proposes from a processed message.
 *
 * @param props - The reply.
 * @param props.reply - What came of the message.
 * @returns The reply.
 */
function ReplyView({ reply }: { readonly reply: MessageReply }) {
  const { outcome } = reply;
  const isUnderstood = outcome === UNDERSTOOD;
  if (!isUnderstood) {
    return <p role="alert">{ADVICE[outcome]}</p>;
  }
  const hasFacts = reply.facts.length > 0;
  const hasNothingShown = !hasFacts && reply.proposals.length === 0 && !reply.proposals_failed;
  return (
    <>
      {hasFacts && (
        <>
          <p>Recorded from your message:</p>
          <ul>
            {reply.facts.map((fact, position) => (
              <li key={position}>{describeFact(fact)}</li>
            ))}
          </ul>
        </>
      )}
      {hasNothingShown && <p>Nothing to record from your message.</p>}
      {reply.proposals.map((outcome, position) => (
        <p key={position}>{proposalLine(outcome)}</p>
      ))}
      {reply.proposals_failed && (
        <p role="alert">Your message is recorded, but nothing could be proposed to remember.</p>
      )}
    </>
  );
}

/**
 * Say what happened to one change a message states.
 *
 * @param outcome - The outcome.
 * @returns The change waiting for the athlete in the memory, or why it was not proposed.
 */
function proposalLine(outcome: ProposalOutcome): string {
  const isNotProposed = outcome.proposal === null;
  if (isNotProposed) {
    const reason = outcome.not_proposed_because ?? "reason unknown";
    return `Not proposed for memory, ${outcome.description}: ${reason}`;
  }
  return `To remember, once you accept it: ${outcome.description}`;
}
