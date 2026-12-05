/**
 * The check-ins on the body areas the athlete said painful, at the top of today. The API
 * says which areas are due today; the line asks how each feels and where to say it eased.
 */
import { Link } from "react-router";

import type { components } from "@/api/schema";
import { useFormat } from "@/format";
import { BODY_AREA_NAMES } from "@/profile/labels";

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
  if (checkIns.length === 0) {
    return null;
  }
  return (
    <section aria-label="Pain check-ins" className="flex flex-col gap-1">
      {checkIns.map((checkIn) => (
        <p key={checkIn.area} role="status" className="m-0 text-sm">
          {`Check-in on your ${BODY_AREA_NAMES[checkIn.area]}, said painful, ${
            checkIn.since === null
              ? "its last episode not given"
              : `last episode ${formatDay(checkIn.since)}`
          }: how does it feel today? Once it eases, set it to watch or fine in the `}
          <Link to="/profile">Health section</Link>
          {
            ". Pain at rest, at night or getting worse calls for a health professional; while it is set to painful, hard sessions that load it stay out of the plan."
          }
        </p>
      ))}
    </section>
  );
}
