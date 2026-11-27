/**
 * Today's side of the daily view: the session planned today, and the debrief of the
 * recent activities whose effort is unknown.
 */
import { api, TODAY_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { EffortBadge } from "@/components/EffortBadge";
import { Card, CardTitle } from "@/components/ui/card";
import { formatKilometres, formatMinutes } from "@/format";

import { Debrief } from "./Debrief";
import { isoDay } from "./days";

type PlannedSession = components["schemas"]["PlannedSession"];

/**
 * Show what is due today, read again each time the view opens.
 *
 * @returns The panel.
 */
export function TodayPanel() {
  const today = api.useQuery("get", TODAY_PATH, undefined, { staleTime: 0 });
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <PlannedToday />
      <Card aria-labelledby="debrief-title">
        <CardTitle id="debrief-title">Debrief</CardTitle>
        {today.isPending && (
          <p className="m-0 text-sm text-muted-foreground">Loading what is due.</p>
        )}
        {today.isError && today.data === undefined && <ProblemMessage error={today.error} />}
        {today.isRefetchError && (
          <p role="status" className="m-0 text-xs text-high-ink">
            Could not refresh: this may be out of date.
          </p>
        )}
        {today.data !== undefined && <Debrief due={today.data} />}
      </Card>
    </div>
  );
}

/**
 * Show the sessions planned today, from the current week's plan.
 *
 * @returns The brief.
 */
function PlannedToday() {
  const week = api.useQuery("get", "/api/v1/weeks/{week}", {
    params: { path: { week: "current" } },
  });
  const day = isoDay(new Date());
  const plan = week.data?.checked?.stored.plan;
  const sessions = plan?.sessions.filter((session) => session.day === day) ?? [];
  const bands = new Map(
    (week.data?.zone_bands ?? []).map((zoneBand) => [zoneBand.zone, zoneBand.band]),
  );
  const hasSessions = sessions.length > 0;
  const hasNoPlan = week.data !== undefined && plan === undefined;
  return (
    <Card aria-labelledby="brief-title">
      <CardTitle id="brief-title">Today's brief</CardTitle>
      {week.isPending && (
        <p className="m-0 text-sm text-muted-foreground">Loading today's session.</p>
      )}
      {week.isError && <ProblemMessage error={week.error} />}
      {hasNoPlan && <p className="m-0 text-sm text-muted-foreground">No plan for this week yet.</p>}
      {plan !== undefined && !hasSessions && (
        <p className="m-0 text-sm text-muted-foreground">Nothing planned today: rest.</p>
      )}
      {sessions.map((session, position) => (
        <SessionBrief key={position} session={session} band={bands.get(session.zone)} />
      ))}
    </Card>
  );
}

/**
 * Show one planned session: its title, effort band, length and description.
 *
 * @param props - The session.
 * @param props.session - The planned session.
 * @param props.band - Its zone's band, as the API gives it.
 * @returns The session.
 */
function SessionBrief({
  session,
  band,
}: {
  readonly session: PlannedSession;
  readonly band: components["schemas"]["Intensity"] | undefined;
}) {
  const hasBand = band !== undefined;
  const { distance_km: kilometres } = session;
  const hasDistance = kilometres !== null;
  const length = [formatMinutes(session.duration_minutes)];
  if (hasDistance) {
    length.push(formatKilometres(kilometres));
  }
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <h3 className="m-0 text-lg font-semibold">{session.title}</h3>
        {hasBand && <EffortBadge tone={band} suffix={`zone ${String(session.zone)}`} />}
      </div>
      <span className="text-xs text-muted-foreground">{length.join(" · ")}</span>
      <p className="m-0 text-sm leading-relaxed text-zinc-700">{session.description}</p>
    </div>
  );
}
