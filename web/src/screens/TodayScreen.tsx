/**
 * The Today screen: what is due when the athlete opens the coach. For now, the debrief
 * of the recent activities whose effort is unknown.
 */
import { api } from "../api/client";
import type { components } from "../api/schema";
import { ProblemMessage } from "../components/ProblemMessage";
import { formatDay, formatKilometres, formatMinutes } from "../format";

type Debrief = components["schemas"]["Debrief"];
type SessionLoad = components["schemas"]["SessionLoad"];

/** Said for an activity whose sport the source did not give. */
const SPORT_UNKNOWN = "sport unknown";

/**
 * Show what is due today.
 *
 * @returns The screen.
 */
export function TodayScreen() {
  const today = api.useQuery("get", "/api/v1/today");
  return (
    <section aria-labelledby="today-title">
      <h2 id="today-title">Today</h2>
      {today.isPending && <p>Loading what is due.</p>}
      {today.isError && <ProblemMessage error={today.error} />}
      {today.data !== undefined && (
        <DebriefView debrief={today.data.debrief} days={today.data.summary.short.days} />
      )}
    </section>
  );
}

/**
 * Show the activities waiting for an effort and the single question asking them.
 *
 * @param props - The debrief.
 * @param props.debrief - The activities waiting for an effort, and the question.
 * @param props.days - Days of the window the debrief covers.
 * @returns The debrief.
 */
function DebriefView({ debrief, days }: { readonly debrief: Debrief; readonly days: number }) {
  const { ask } = debrief;
  const hasUnreachable = debrief.cannot_reach.length > 0;
  const hasNothingToDebrief = ask === null && !hasUnreachable;
  return (
    <>
      {hasNothingToDebrief && (
        <p>Nothing to debrief: no activity of the last {days} days to ask about.</p>
      )}
      {ask !== null && (
        <>
          <h3>Activities of the last {days} days without effort</h3>
          <ActivityList sessions={debrief.to_ask} />
          <p>{ask.question}, for example:</p>
          <blockquote>{ask.example_answer}</blockquote>
        </>
      )}
      {hasUnreachable && (
        <>
          <h3>Not asked yet</h3>
          <p>
            An answer cannot be tied to these yet: the same sport twice that day, or a mixed sport.
          </p>
          <ActivityList sessions={debrief.cannot_reach} />
        </>
      )}
    </>
  );
}

/**
 * List activities with their day, sport, duration and distance.
 *
 * @param props - The activities.
 * @param props.sessions - Their loads, in the order to show.
 * @returns The list.
 */
function ActivityList({ sessions }: { readonly sessions: readonly SessionLoad[] }) {
  return (
    <ul>
      {sessions.map((session, position) => (
        <li key={session.activity_id ?? `${session.day}-${String(position)}`}>
          {describe(session)}
        </li>
      ))}
    </ul>
  );
}

/**
 * Describe one activity in a line.
 *
 * @param session - The activity's load.
 * @returns Its day, sport, and the duration and distance when known.
 */
function describe(session: SessionLoad): string {
  const { duration_minutes: minutes, distance_km: kilometres } = session;
  const parts = [formatDay(session.day), session.sport ?? SPORT_UNKNOWN];
  if (minutes !== null) {
    parts.push(formatMinutes(minutes));
  }
  if (kilometres !== null) {
    parts.push(formatKilometres(kilometres));
  }
  return parts.join(", ");
}
