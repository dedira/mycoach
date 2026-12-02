/**
 * A request, from anywhere in the daily view, to open the chat with words to complete:
 * the coach's tabs show the chat, and its box takes the words, focused, for the athlete
 * to finish and send. Nothing is sent without them.
 */
import { createContext, useContext, useState, type ReactNode } from "react";

/** One request to open the chat with words. */
export interface PromptRequest {
  /** The words the box starts with. */
  readonly words: string;
  /** Its number, one more for each request, so the same words asked twice open it twice. */
  readonly number: number;
}

/** What the daily view shares to open the chat. */
interface ChatPrompt {
  /** The last request, `null` before any. */
  readonly request: PromptRequest | null;
  /** Ask for the chat to open with these words. */
  readonly ask: (words: string) => void;
}

/**
 * Ask for nothing: outside its provider, the chat is never asked to open.
 */
function askNothing(): void {
  return;
}

/** The shared request; outside its provider, the chat is never asked to open. */
const ChatPromptContext = createContext<ChatPrompt>({ request: null, ask: askNothing });

/**
 * Share the requests to open the chat with the parts of the daily view.
 *
 * @param props - The daily view.
 * @param props.children - Its parts.
 * @returns The provider.
 */
export function ChatPromptProvider({ children }: { readonly children: ReactNode }) {
  const [request, setRequest] = useState<PromptRequest | null>(null);

  /**
   * Ask for the chat to open with these words.
   *
   * @param words - The words the box starts with.
   */
  function ask(words: string): void {
    setRequest((last) => ({ words, number: (last?.number ?? 0) + 1 }));
  }
  return <ChatPromptContext value={{ request, ask }}>{children}</ChatPromptContext>;
}

/**
 * Read the requests to open the chat.
 *
 * @returns The last request and how to make one.
 */
export function useChatPrompt(): ChatPrompt {
  return useContext(ChatPromptContext);
}
