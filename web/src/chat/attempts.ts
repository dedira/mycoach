/**
 * The attempts at sending a message that did not succeed, kept for the browser tab's
 * session, so leaving the chat or reloading the page never loses the identifier a
 * message was sent under: sending its words again then reuses it, and the coach never
 * processes the message twice.
 */
import { useState } from "react";

/** A message sent once under an identifier, kept to send it again under the same one. */
export interface Attempt {
  /** The identifier it was sent under. */
  readonly messageId: string;
  /** The words sent, trimmed. */
  readonly words: string;
  /** Whether sending it again may reuse its identifier: not when another job holds it. */
  readonly isReusable: boolean;
}

/** Where the last attempt that failed is kept. */
export const FAILED_KEY = "mycoach.chat.failed";

/** Where the first attempt that may have reached the coach is kept. */
export const MAY_HAVE_ARRIVED_KEY = "mycoach.chat.mayHaveArrived";

/**
 * Tell whether a stored value is an attempt.
 *
 * @param value - What was read back.
 * @returns Whether it has every field of an attempt, with its type.
 */
function isAttempt(value: unknown): value is Attempt {
  return (
    typeof value === "object" &&
    value !== null &&
    "messageId" in value &&
    typeof value.messageId === "string" &&
    "words" in value &&
    typeof value.words === "string" &&
    "isReusable" in value &&
    typeof value.isReusable === "boolean"
  );
}

/**
 * Read an attempt kept for this session.
 *
 * @param key - Where it is kept.
 * @returns The attempt, or `null` when none is kept; a value that is not an attempt is
 * dropped and said in the console.
 */
export function readAttempt(key: string): Attempt | null {
  const stored = sessionStorage.getItem(key);
  if (stored === null) {
    return null;
  }
  let value: unknown;
  try {
    value = JSON.parse(stored);
  } catch (error) {
    console.error(`Dropped an unreadable ${key}`, error);
    sessionStorage.removeItem(key);
    return null;
  }
  if (!isAttempt(value)) {
    console.error(`Dropped a ${key} that is not an attempt`, value);
    sessionStorage.removeItem(key);
    return null;
  }
  return value;
}

/**
 * Keep an attempt for this session, or forget it.
 *
 * @param key - Where it is kept.
 * @param attempt - The attempt, or `null` to forget it.
 */
export function writeAttempt(key: string, attempt: Attempt | null): void {
  if (attempt === null) {
    sessionStorage.removeItem(key);
    return;
  }
  sessionStorage.setItem(key, JSON.stringify(attempt));
}

/**
 * Hold an attempt kept for this session, as state of a component.
 *
 * @param key - Where it is kept.
 * @returns The attempt, and the function that keeps or forgets it.
 */
export function useKeptAttempt(
  key: string,
): readonly [Attempt | null, (attempt: Attempt | null) => void] {
  const [attempt, setAttempt] = useState(() => readAttempt(key));

  /**
   * Keep or forget the attempt, in the session and in the component.
   *
   * @param next - The attempt, or `null` to forget it.
   */
  function keep(next: Attempt | null): void {
    writeAttempt(key, next);
    setAttempt(next);
  }

  return [attempt, keep] as const;
}
