/**
 * The Chat screen: the athlete writes to the coach and sees what it recorded and
 * proposes. It opens on the coach's debrief question, when activities wait for their
 * effort, then the last message sent, and adds each message sent from it.
 */
import { useEffect, useRef, useState, type SubmitEvent } from "react";

import { api } from "../api/client";
import { isProblem, NOT_FOUND } from "../api/errors";
import type { components } from "../api/schema";
import { FAILED_KEY, MAY_HAVE_ARRIVED_KEY, useKeptAttempt } from "../chat/attempts";
import { useChatPrompt } from "../chat/ChatPrompt";
import { DebriefQuestion } from "../chat/DebriefQuestion";
import { Exchange } from "../chat/Exchange";
import { newClientId } from "../api/clientId";
import { ProblemMessage } from "../components/ProblemMessage";
import { ScreenBoundary } from "../components/ScreenBoundary";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { useMessages } from "../i18n/LanguageProvider";
import { SCREEN_MESSAGES } from "./messages";

/** Kind of the problem answered when another job already holds a message's identifier. */
const CONFLICT: ErrorKind = "conflict";

/** Kind of the problem answered for a message the contract refuses. */
const INVALID: ErrorKind = "invalid";

/**
 * Kinds of problem the API answers before it saves a message: any other failure, or no
 * answer at all, may come after the message was saved.
 */
const REFUSED_BEFORE_SAVING: ReadonlySet<ErrorKind> = new Set([CONFLICT, INVALID]);

/** Longest message the coach accepts, in characters. */
const MAX_LENGTH = 4_000;

type ErrorKind = components["schemas"]["ErrorKind"];

/** A message sent from this screen, and the job processing it. */
interface SentMessage {
  /** The job processing it. */
  readonly jobId: string;
  /** The athlete's words. */
  readonly text: string;
}

/**
 * Show the conversation and the box to write in.
 *
 * @returns The screen.
 */
export function ChatScreen() {
  const [sent, setSent] = useState<readonly SentMessage[]>([]);
  const messages = useMessages(SCREEN_MESSAGES);
  return (
    <section
      aria-labelledby="chat-title"
      className="flex min-h-[560px] min-w-0 flex-col rounded-lg border border-border bg-card"
    >
      <div className="border-b border-border px-4 py-3.5">
        <h2 id="chat-title" className="m-0 text-[15px] font-semibold">
          {messages.chat}
        </h2>
      </div>
      <div className="flex grow flex-col gap-3.5 overflow-y-auto p-4">
        <DebriefQuestion />
        <LastMessage hiddenJobs={sent.map((message) => message.jobId)} />
        {sent.map((message) => (
          <ScreenBoundary key={message.jobId}>
            <Exchange jobId={message.jobId} sentText={message.text} />
          </ScreenBoundary>
        ))}
      </div>
      <Composer
        onSent={(message) => {
          setSent((earlier) => [...earlier, message]);
        }}
      />
    </section>
  );
}

/**
 * Show the last message sent before this screen opened, so a message still being
 * processed is found again after a reload.
 *
 * @param props - What is already shown.
 * @param props.hiddenJobs - Jobs of the messages sent from this screen, shown apart.
 * @returns The last exchange, or nothing when no message was ever sent.
 */
function LastMessage({ hiddenJobs }: { readonly hiddenJobs: readonly string[] }) {
  const latest = api.useQuery("get", "/api/v1/messages/latest", undefined, {
    staleTime: Infinity,
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  const isNeverSent = isProblem(latest.error) && latest.error.kind === NOT_FOUND;
  const hasFailed = latest.isError && !isNeverSent;
  const job = latest.data;
  const isShownApart = job !== undefined && hiddenJobs.includes(job.job_id);
  const isShown = job !== undefined && !isShownApart;
  return (
    <>
      {hasFailed && <ProblemMessage error={latest.error} />}
      {isShown && (
        <ScreenBoundary>
          <Exchange jobId={job.job_id} sentText={undefined} />
        </ScreenBoundary>
      )}
    </>
  );
}

/**
 * The box the athlete writes in. A message that could not be sent is sent again under
 * the same identifier while its words are the same, so it is never processed twice;
 * other words make a new message. The words cannot change while they are being sent.
 *
 * @param props - What to do once sent.
 * @param props.onSent - Called with the message and its job once the coach has it.
 * @returns The form.
 */
function Composer({ onSent }: { readonly onSent: (message: SentMessage) => void }) {
  const messages = useMessages(SCREEN_MESSAGES);
  const [text, setText] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  const { request } = useChatPrompt();
  const [taken, setTaken] = useState(request?.number ?? 0);
  const [focusAsked, setFocusAsked] = useState(0);
  const isNewRequest = request !== null && request.number !== taken;
  if (isNewRequest) {
    setTaken(request.number);
    setFocusAsked(request.number);
    const hasDraft = text.trim().length > 0;
    const isAlreadyPrefixed = text.startsWith(request.words);
    const prefixed = hasDraft ? `${request.words}${text}` : request.words;
    setText(isAlreadyPrefixed ? text : prefixed);
  }
  useEffect(() => {
    if (focusAsked > 0) {
      box.current?.focus();
    }
  }, [focusAsked]);
  const [failed, setFailed] = useKeptAttempt(FAILED_KEY);
  const [mayHaveArrived, setMayHaveArrived] = useKeptAttempt(MAY_HAVE_ARRIVED_KEY);
  const send = api.useMutation("post", "/api/v1/messages");
  const isSending = useRef(false);
  const words = text.trim();
  const canSend = words.length > 0 && !send.isPending;
  const isSameAsFailed = send.isError && failed !== null && failed.words === words;
  const canSendAgain = isSameAsFailed && failed.isReusable;
  const isEditedAfterLostAnswer =
    mayHaveArrived !== null && words.length > 0 && mayHaveArrived.words !== words;

  /**
   * Send the message: under the identifier of an attempt that may already be with the
   * coach when its words come back, else of the failed attempt when the words are the
   * same, else under a new one.
   *
   * @param event - The form's submission.
   */
  function submit(event: SubmitEvent<HTMLFormElement>): void {
    event.preventDefault();
    const isBlocked = !canSend || isSending.current;
    if (isBlocked) {
      return;
    }
    isSending.current = true;
    const isPossiblyArrived = mayHaveArrived !== null && mayHaveArrived.words === words;
    const isSameAsLastFailure = failed !== null && failed.words === words && failed.isReusable;
    const messageId = isPossiblyArrived
      ? mayHaveArrived.messageId
      : isSameAsLastFailure
        ? failed.messageId
        : newClientId();
    const attempt = { messageId, words };
    send.mutate(
      { body: { message_id: attempt.messageId, text: attempt.words } },
      {
        onSuccess: received,
        onError: notSent,
        onSettled: settled,
      },
    );
  }

  /**
   * Allow the next send once this one is answered, whatever the answer.
   */
  function settled(): void {
    isSending.current = false;
  }

  /**
   * Show the message in the conversation and start a new one.
   *
   * @param job - The job processing the message.
   * @param job.job_id - Its identifier.
   */
  function received(job: { job_id: string }): void {
    onSent({ jobId: job.job_id, text: words });
    setText("");
    setFailed(null);
    setMayHaveArrived(null);
    send.reset();
  }

  /**
   * Keep the attempt, to send it again under the same identifier; an identifier the
   * server already gave to another job is dropped. The first attempt that may have
   * reached the coach is kept until a send succeeds, so its words always go back under
   * its identifier.
   *
   * @param error - What it failed with.
   * @param sent - What was sent.
   * @param sent.body - The message.
   * @param sent.body.message_id - Its identifier.
   * @param sent.body.text - Its words.
   */
  function notSent(error: unknown, sent: { body: { message_id: string; text: string } }): void {
    const isTaken = isProblem(error) && error.kind === CONFLICT;
    const isRefusedBeforeSaving = isProblem(error) && REFUSED_BEFORE_SAVING.has(error.kind);
    const attempt = {
      messageId: sent.body.message_id,
      words: sent.body.text,
      isReusable: !isTaken,
    };
    setFailed(attempt);
    const isTakenPossiblyArrived = isTaken && mayHaveArrived?.messageId === attempt.messageId;
    const isFirstPossiblyArrived = !isRefusedBeforeSaving && mayHaveArrived === null;
    if (isTakenPossiblyArrived) {
      setMayHaveArrived(null);
    } else if (isFirstPossiblyArrived) {
      setMayHaveArrived(attempt);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-2 border-t border-border px-4 py-3">
      <label htmlFor="message" className="sr-only">
        {messages.messageLabel}
      </label>
      <Textarea
        ref={box}
        id="message"
        placeholder={messages.messagePlaceholder}
        value={text}
        readOnly={send.isPending}
        maxLength={MAX_LENGTH}
        rows={3}
        onChange={(event) => {
          setText(event.target.value);
        }}
      />
      {isSameAsFailed && <ProblemMessage error={send.error} />}
      {isEditedAfterLostAnswer && (
        <p role="status" className="m-0 text-xs text-high-ink">
          {messages.mayHaveArrived}
        </p>
      )}
      <Button type="submit" disabled={!canSend} className="self-end">
        {canSendAgain ? messages.sendAgain : messages.send}
      </Button>
    </form>
  );
}
