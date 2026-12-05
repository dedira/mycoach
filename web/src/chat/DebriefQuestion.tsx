/**
 * The coach's debrief question, opening the conversation while recent activities wait
 * for their effort: the single question and an example answer the coach understands, as
 * what is due today gives them. The athlete answers in the chat, or taps the badges of
 * the activities table.
 */
import { api, TODAY_PATH } from "../api/client";
import { ReadProblem } from "../components/ReadProblem";
import { useMessages } from "../i18n/LanguageProvider";
import { CHAT_MESSAGES } from "./messages";

/**
 * Ask how hard the recent activities without an effort felt, when any waits.
 *
 * @returns The question, why it could not be read, or nothing when none is asked.
 */
export function DebriefQuestion() {
  const messages = useMessages(CHAT_MESSAGES);
  const due = api.useQuery("get", TODAY_PATH);
  const ask = due.data?.debrief.ask ?? null;
  return (
    <>
      <ReadProblem read={due} />
      {ask !== null && (
        <article
          aria-label={messages.coachQuestion}
          className="flex max-w-[85%] flex-col gap-1.5 self-start rounded-2xl rounded-bl-sm border border-border bg-background px-3.5 py-3 text-sm"
        >
          <p className="m-0">{ask.question}.</p>
          <p className="m-0 text-xs text-muted-foreground">
            {messages.forExample} <q>{ask.example_answer}</q>
          </p>
        </article>
      )}
    </>
  );
}
