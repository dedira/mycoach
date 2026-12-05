/**
 * One exchange of the chat: the athlete's message, then what the coach made of it, read
 * from the job processing it until that job ends.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import {
  ACTIVITIES_PATH,
  api,
  FACTS_PATH,
  MEMORY_PATH,
  TODAY_PATH,
  WEEK_PATH,
  WEEK_REPLANS_LATEST_PATH,
} from "../api/client";
import { FAILED, freshUntilFinished, isFinished, pollUntilFinished, SUCCEEDED } from "../api/jobs";
import type { components } from "../api/schema";
import { ProblemMessage } from "../components/ProblemMessage";
import { useMessages } from "../i18n/LanguageProvider";
import { describeFact } from "./describeFact";
import { useFormat } from "../format";
import { CHAT_MESSAGES, type ChatMessages, FACT_MESSAGES } from "./messages";

type MessageJob = components["schemas"]["MessageJobAnswer"];
type MessageReply = components["schemas"]["MessageReply"];
type ProcessingOutcome = components["schemas"]["ProcessingOutcome"];
type ProposalOutcome = components["schemas"]["ProposalOutcome"];

/** How often a message still being processed is asked about again. */
export const POLL_MS = 1_000;

/** Outcome of a message the coach understood. */
const UNDERSTOOD = "understood" satisfies ProcessingOutcome;

/** A message of the chat that tells the athlete a message was not understood. */
type Advice = "retryLater" | "notUnderstood" | "notProcessed";

/** The message the athlete is told for each way a message was not understood. */
const ADVICE: Readonly<Record<Exclude<ProcessingOutcome, typeof UNDERSTOOD>, Advice>> = {
  retry_later: "retryLater",
  not_understood: "notUnderstood",
  not_processed: "notProcessed",
};

/**
 * The wait between two reads of a message's job: none once the job is over or the API
 * answers a problem that will not pass by itself, such as a job it does not know; a busy
 * server, a server away or an answer without a problem, as from a restarting proxy, is
 * asked about again.
 */
const pollMessage = pollUntilFinished(POLL_MS);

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
  const messages = useMessages(CHAT_MESSAGES);
  const job = api.useQuery(
    "get",
    "/api/v1/messages/{job_id}",
    { params: { path: { job_id: jobId } } },
    {
      refetchInterval: pollMessage,
      staleTime: freshUntilFinished,
      refetchOnWindowFocus: false,
    },
  );
  const { data } = job;
  const hasReadFailure = job.isError && !isFinished(data);
  const hasSucceeded = data?.status === SUCCEEDED;
  useEffect(() => {
    if (hasSucceeded) {
      for (const path of [
        ACTIVITIES_PATH,
        MEMORY_PATH,
        FACTS_PATH,
        WEEK_PATH,
        TODAY_PATH,
        WEEK_REPLANS_LATEST_PATH,
      ]) {
        void queryClient.invalidateQueries({ queryKey: ["get", path] });
      }
    }
  }, [hasSucceeded, queryClient]);
  const text = data?.result?.message.text ?? sentText;
  const hasText = text !== undefined;
  return (
    <article className="flex flex-col gap-2">
      <p className="m-0 max-w-[75%] self-end rounded-2xl rounded-br-sm bg-primary px-3.5 py-2.5 text-sm whitespace-pre-wrap text-primary-foreground">
        {hasText ? text : messages.lastMessage}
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
  const messages = useMessages(CHAT_MESSAGES);
  const isWaiting = !isFinished(job) && !isStopped;
  const { failure, result } = job;
  const hasFailed = job.status === FAILED;
  const hasFailedWithReason = hasFailed && failure !== null;
  const hasFailedSilently = hasFailed && failure === null;
  const hasSucceededWithoutReply = job.status === SUCCEEDED && result === null;
  return (
    <>
      {isWaiting && <p>{messages.reading}</p>}
      {hasFailedWithReason && <ProblemMessage error={failure} />}
      {(hasFailedSilently || hasSucceededWithoutReply) && (
        <p role="alert">{messages.notProcessed}</p>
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
  const formats = useFormat();
  const messages = useMessages(CHAT_MESSAGES);
  const factMessages = useMessages(FACT_MESSAGES);
  const { outcome } = reply;
  const isUnderstood = outcome === UNDERSTOOD;
  if (!isUnderstood) {
    return <p role="alert">{messages[ADVICE[outcome]]}</p>;
  }
  const hasFacts = reply.facts.length > 0;
  const hasNothingShown = !hasFacts && reply.proposals.length === 0 && !reply.proposals_failed;
  return (
    <>
      {hasFacts && (
        <>
          <p>{messages.recorded}</p>
          <ul>
            {reply.facts.map((fact, position) => (
              <li key={position}>{describeFact(fact, formats, factMessages)}</li>
            ))}
          </ul>
        </>
      )}
      {hasNothingShown && <p>{messages.nothingRecorded}</p>}
      {reply.proposals.map((outcome, position) => (
        <p key={position}>{proposalLine(outcome, messages)}</p>
      ))}
      {reply.proposals_failed && <p role="alert">{messages.proposalsFailed}</p>}
    </>
  );
}

/**
 * Say what happened to one change a message states.
 *
 * @param outcome - The outcome.
 * @param messages - What the chat says, in the language of the app.
 * @returns The change waiting for the athlete in the memory, or why it was not proposed.
 */
function proposalLine(outcome: ProposalOutcome, messages: ChatMessages): string {
  const isNotProposed = outcome.proposal === null;
  if (isNotProposed) {
    const reason = outcome.not_proposed_because ?? messages.reasonUnknown;
    return messages.notProposed(outcome.description, reason);
  }
  return messages.toRemember(outcome.description);
}
