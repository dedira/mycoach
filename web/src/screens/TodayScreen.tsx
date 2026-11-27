/**
 * The Today screen: what is due when the athlete opens the coach. For now, the debrief
 * of the recent activities whose effort is unknown.
 */
import { Link } from "react-router";

import { api, TODAY_PATH } from "../api/client";
import type { components } from "../api/schema";
import { ProblemMessage } from "../components/ProblemMessage";
import { formatDay, formatKilometres, formatMinutes } from "../format";

type Debrief = components["schemas"]["Debrief"];
type SessionLoad = components["schemas"]["SessionLoad"];

/** Said for an activity whose sport the source did not give. */
const SPORT_UNKNOWN = "sport unknown";

/** The athlete's word for each sport family an answer can reach. */
type AnswerWords = Debrief["answer_words"];

/**
 * Show what is due today, read again each time the screen opens: a message processed
 * meanwhile, even after the chat was left, may have answered the debrief.
 *
 * @returns The screen.
 */
export function TodayScreen() {
  const today = api.useQuery("get", TODAY_PATH, undefined, { staleTime: 0 });
  const { data } = today;
  const hasFailedWithoutData = today.isError && data === undefined;
  return (
    <section aria-labelledby="today-title">
      <h2 id="today-title">Today</h2>
      {today.isPending && <p>Loading what is due.</p>}
      {hasFailedWithoutData && <ProblemMessage error={today.error} />}
      {today.isRefetchError && <p role="status">Could not refresh: this may be out of date.</p>}
      {data !== undefined && <DebriefView debrief={data.debrief} days={data.summary.short.days} />}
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
          <ActivityList sessions={debrief.to_ask} words={debrief.answer_words} />
          <p>{ask.question}, for example:</p>
          <blockquote>{ask.example_answer}</blockquote>
          <p>
            <Link to="/chat">Answer in the chat</Link>
          </p>
        </>
      )}
      {hasUnreachable && (
        <>
          <h3>Not asked yet</h3>
          <p>
            An answer cannot be tied to these yet: the same sport twice that day, a mixed sport, or
            a sport the source did not give.
          </p>
          <ActivityList sessions={debrief.cannot_reach} words={{}} />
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
 * @param props.words - The athlete's word for each sport family an answer can reach.
 * @returns The list.
 */
function ActivityList({
  sessions,
  words,
}: {
  readonly sessions: readonly SessionLoad[];
  readonly words: AnswerWords;
}) {
  return (
    <ul>
      {sessions.map((session, position) => (
        <li key={session.activity_id ?? `${session.day}-${String(position)}`}>
          {describe(session, words)}
        </li>
      ))}
    </ul>
  );
}

/**
 * Describe one activity in a line.
 *
 * @param session - The activity's load.
 * @param words - The athlete's word for each sport family an answer can reach.
 * @returns Its day, sport (after the athlete's word for it, when an answer can reach
 * it), and the duration and distance when known.
 */
function describe(session: SessionLoad, words: AnswerWords): string {
  const { duration_minutes: minutes, distance_km: kilometres } = session;
  const sport = session.sport ?? SPORT_UNKNOWN;
  const word = session.sport_family === null ? undefined : words[session.sport_family];
  const hasWord = word !== undefined;
  const hasDuration = minutes !== null;
  const hasDistance = kilometres !== null;
  const parts = [formatDay(session.day), hasWord ? `${word} (${sport})` : sport];
  if (hasDuration) {
    parts.push(formatMinutes(minutes));
  }
  if (hasDistance) {
    parts.push(formatKilometres(kilometres));
  }
  return parts.join(", ");
}
