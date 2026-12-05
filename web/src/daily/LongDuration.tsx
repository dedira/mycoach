/**
 * The question a water-polo form asks before it saves an unusually long duration, so a
 * typo such as 900 for 90 minutes does not count in the load unnoticed. Only its button
 * saves such a duration: the athlete confirms it or changes it; nothing is ever refused.
 */
import { useEffect, useId, useRef } from "react";

import { useFormat } from "@/format";
import { Button } from "@/components/ui/button";
import { useMessages } from "@/i18n/LanguageProvider";

import { WATER_POLO_MESSAGES } from "./messages/waterPolo";

/** Longest duration saved without a question: three hours, above a long practice or a match with its warm-up. */
export const UNUSUAL_MINUTES = 180;

/**
 * Tell whether a duration is long enough to be confirmed before it is saved.
 *
 * @param minutes - The duration typed, `null` when none is.
 * @returns True above three hours.
 */
export function isUnusualDuration(minutes: number | null): boolean {
  return minutes !== null && minutes > UNUSUAL_MINUTES;
}

/**
 * Ask the athlete to confirm a long duration. The question takes the focus, so a keyboard or
 * a screen reader meets it at once, while confirming still takes a deliberate tap: an Enter
 * pressed again never saves the duration.
 *
 * @param props - The question.
 * @param props.minutes - The duration asked about.
 * @param props.disabled - True while the session is sent.
 * @param props.onConfirm - Told the athlete saves it anyway.
 * @returns The question and its button.
 */
export function LongDurationQuestion({
  minutes,
  disabled,
  onConfirm,
}: {
  readonly minutes: number;
  readonly disabled: boolean;
  readonly onConfirm: () => void;
}) {
  const { formatMinutes } = useFormat();
  const messages = useMessages(WATER_POLO_MESSAGES);
  const question = useRef<HTMLDivElement>(null);
  const sentence = useId();
  useEffect(() => {
    question.current?.focus();
  }, []);
  return (
    <div
      ref={question}
      tabIndex={-1}
      role="group"
      aria-label={messages.confirmDuration}
      aria-describedby={sentence}
      className="flex flex-wrap items-center gap-2 text-xs text-zinc-700"
    >
      <span id={sentence}>{messages.longSession(formatMinutes(minutes))}</span>
      <Button type="button" variant="outline" size="sm" disabled={disabled} onClick={onConfirm}>
        {messages.saveAnyway}
      </Button>
    </div>
  );
}
