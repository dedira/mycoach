/**
 * The Chat screen: the athlete writes to the coach and sees what it recorded and
 * proposes. It opens on the last message sent, and adds each message sent from it.
 */
import { useState, type SubmitEvent } from "react";

import { api } from "../api/client";
import { isProblem } from "../api/errors";
import { Exchange } from "../chat/Exchange";
import { newMessageId } from "../chat/messageId";
import { ProblemMessage } from "../components/ProblemMessage";

/** Longest message the coach accepts, in characters. */
const MAX_LENGTH = 4_000;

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
  return (
    <section aria-labelledby="chat-title">
      <h2 id="chat-title">Chat</h2>
      <LastMessage hiddenJobs={sent.map((message) => message.jobId)} />
      {sent.map((message) => (
        <Exchange key={message.jobId} jobId={message.jobId} sentText={message.text} />
      ))}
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
  const isNeverSent = isProblem(latest.error) && latest.error.kind === "not_found";
  const hasFailed = latest.isError && !isNeverSent;
  const job = latest.data;
  const isShownApart = job !== undefined && hiddenJobs.includes(job.job_id);
  const isShown = job !== undefined && !isShownApart;
  return (
    <>
      {hasFailed && <ProblemMessage error={latest.error} />}
      {isShown && <Exchange jobId={job.job_id} sentText={undefined} />}
    </>
  );
}

/**
 * The box the athlete writes in. A message that could not be sent keeps its identifier
 * while its words stay the same, so sending it again never processes it twice; changing
 * the words makes it a new message. The words cannot change while they are being sent.
 *
 * @param props - What to do once sent.
 * @param props.onSent - Called with the message and its job once the coach has it.
 * @returns The form.
 */
function Composer({ onSent }: { readonly onSent: (message: SentMessage) => void }) {
  const [text, setText] = useState("");
  const [messageId, setMessageId] = useState(newMessageId);
  const send = api.useMutation("post", "/api/v1/messages");
  const words = text.trim();
  const canSend = words.length > 0 && !send.isPending;

  /**
   * Send the message, and start a new one once the coach has it.
   *
   * @param event - The form's submission.
   */
  function submit(event: SubmitEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (!canSend) {
      return;
    }
    send.mutate({ body: { message_id: messageId, text: words } }, { onSuccess: received });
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
    setMessageId(newMessageId());
    send.reset();
  }

  return (
    <form onSubmit={submit}>
      <label htmlFor="message">Message to the coach</label>
      <textarea
        id="message"
        value={text}
        readOnly={send.isPending}
        maxLength={MAX_LENGTH}
        rows={3}
        onChange={(event) => {
          setText(event.target.value);
          if (send.isError) {
            setMessageId(newMessageId());
            send.reset();
          }
        }}
      />
      {send.isError && <ProblemMessage error={send.error} />}
      <button type="submit" disabled={!canSend}>
        {send.isError ? "Send again" : "Send"}
      </button>
    </form>
  );
}
