/**
 * The check-ins on the body areas the athlete said painful, at the top of today. The API
 * says which areas are due today; the line asks how each feels and where to say it eased.
 */
import { Link } from "react-router";

import type { components } from "@/api/schema";
import { useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";
import { useBodyAreaNames } from "@/profile/labels";

import { PAIN_CHECK_IN_MESSAGES } from "./messages/today";

type PainCheckIn = components["schemas"]["PainCheckIn"];

/**
 * Show one line per painful area the coach asks about today.
 *
 * @param props - The check-ins.
 * @param props.checkIns - The painful areas due today, in the order of the Health section.
 * @returns The lines, or nothing when none is due.
 */
export function PainCheckIns({ checkIns }: { checkIns: readonly PainCheckIn[] }) {
  const { formatDay } = useFormat();
  const messages = useMessages(PAIN_CHECK_IN_MESSAGES);
  const areaNames = useBodyAreaNames();
  if (checkIns.length === 0) {
    return null;
  }
  return (
    <section aria-label={messages.label} className="flex flex-col gap-1">
      {checkIns.map((checkIn) => (
        <p key={checkIn.area} role="status" className="m-0 text-sm">
          {messages.checkIn(
            areaNames[checkIn.area],
            checkIn.since === null ? null : formatDay(checkIn.since),
          )}
          <Link to="/profile">{messages.healthSection}</Link>
          {messages.advice}
        </p>
      ))}
    </section>
  );
}
