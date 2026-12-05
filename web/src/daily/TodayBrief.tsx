/**
 * The brief of the day, on top of the daily view: today's sessions in the latest version
 * of the week, why each is there and how to run it, what was already done or announced
 * today, and the week's intent. Each session still planned can be said done, with its
 * effort in one tap, skipped, or replaced by something else told to the coach in the
 * chat. Whatever departs from the plan makes the coach plan the rest of the week again.
 */
import { useState } from "react";

import { api, TODAY_PATH } from "@/api/client";
import { newClientId } from "@/api/clientId";
import type { components } from "@/api/schema";
import { useChatPrompt } from "@/chat/ChatPrompt";
import { EffortBadge } from "@/components/EffortBadge";
import { useToneNames } from "@/components/messages";
import { ProblemMessage } from "@/components/ProblemMessage";
import { ReadProblem } from "@/components/ReadProblem";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatClock, useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";
import { sportName, useSportNames } from "@/sports";

import { effortsOf } from "./effortBands";
import { EFFORT_MESSAGES } from "./messages/effort";
import { TODAY_MESSAGES } from "./messages/today";
import { PainCheckIns } from "./PainCheckIns";
import { useReadAgain } from "./tableReads";

type Brief = components["schemas"]["TodayBrief"];
type BriefSession = components["schemas"]["BriefSession"];
type EffortRange = components["schemas"]["EffortRange"];

/** What a session the athlete did is said to be. */
const DONE: BriefSession["state"] = "done";

/** What a session the athlete skipped is said to be. */
const SKIPPED: BriefSession["state"] = "skipped";

/**
 * The words the chat starts with when the athlete does something else today, in English,
 * the language of the tests.
 */
export const INSTEAD_WORDS = TODAY_MESSAGES.en.insteadWords;

/**
 * Show the brief of the day.
 *
 * @returns The card.
 */
export function TodayBrief() {
  const { formatDay } = useFormat();
  const messages = useMessages(TODAY_MESSAGES);
  const due = api.useQuery("get", TODAY_PATH);
  const brief = due.data?.brief ?? null;
  return (
    <Card aria-labelledby="today-title">
      <h2 id="today-title" className="m-0 text-[15px] font-semibold">
        {brief === null ? messages.today : messages.todayOf(formatDay(brief.day))}
      </h2>
      {due.isPending && <p className="m-0 text-sm text-muted-foreground">{messages.loading}</p>}
      <ReadProblem read={due} />
      {due.data !== undefined && <PainCheckIns checkIns={due.data.pain_check_ins} />}
      {due.data !== undefined && brief === null && (
        <p className="m-0 text-sm text-muted-foreground">{messages.noPlan}</p>
      )}
      {brief !== null && due.data !== undefined && (
        <BriefBody brief={brief} ranges={due.data.effort_bands} />
      )}
    </Card>
  );
}

/**
 * Show the sessions, commitments, what was done and announced, and the week's intent.
 *
 * @param props - The brief.
 * @param props.brief - The brief of the day.
 * @param props.ranges - The efforts each band covers.
 * @returns The body of the card.
 */
function BriefBody({
  brief,
  ranges,
}: {
  readonly brief: Brief;
  readonly ranges: readonly EffortRange[];
}) {
  const sportNames = useSportNames();
  const { formatMinutes } = useFormat();
  const messages = useMessages(TODAY_MESSAGES);
  const isRestDay = brief.sessions.length === 0 && brief.commitments.length === 0;
  return (
    <div className="flex flex-col gap-3">
      {isRestDay && <p className="m-0 text-sm">{messages.restDay}</p>}
      {brief.sessions.map((session) => (
        <SessionBrief
          key={`${String(brief.plan_version)}-${String(session.index)}`}
          session={session}
          version={brief.plan_version}
          ranges={ranges}
        />
      ))}
      {brief.commitments.map((commitment) => (
        <p key={commitment.name} className="m-0 text-sm">
          <span className="font-semibold">{commitment.name}</span>
          {commitment.start !== null && `, ${messages.atClock(formatClock(commitment.start))}`}
          {commitment.duration_minutes !== null &&
            `, ${formatMinutes(commitment.duration_minutes)}`}
        </p>
      ))}
      {brief.done.length > 0 && (
        <p className="m-0 text-sm">
          {messages.doneToday(
            brief.done
              .map(
                (done) =>
                  `${done.sport === null ? messages.aSession : sportName(done.sport, sportNames)}${
                    done.duration_minutes === null
                      ? ""
                      : `, ${formatMinutes(done.duration_minutes)}`
                  }${done.effort === null ? "" : `, ${messages.effortOutOf(done.effort)}`}`,
              )
              .join("; "),
          )}
        </p>
      )}
      {brief.announced.length > 0 && (
        <p className="m-0 text-sm">
          {messages.announcedToday(
            brief.announced
              .map(
                (announced) =>
                  `${announced.sport === null ? messages.aSession : sportNames[announced.sport]}${
                    announced.duration_minutes === null
                      ? ""
                      : `, ${formatMinutes(announced.duration_minutes)}`
                  }`,
              )
              .join("; "),
          )}
        </p>
      )}
      <p className="m-0 text-xs leading-relaxed text-muted-foreground">
        {messages.thisWeek(brief.rationale)}
      </p>
    </div>
  );
}

/**
 * Show one session of today, and let the athlete say done, skipped or something else.
 *
 * @param props - The session.
 * @param props.session - The session, as the brief gives it.
 * @param props.version - The version of the week the brief comes from.
 * @param props.ranges - The efforts each band covers.
 * @returns The session.
 */
function SessionBrief({
  session,
  version,
  ranges,
}: {
  readonly session: BriefSession;
  readonly version: number;
  readonly ranges: readonly EffortRange[];
}) {
  const { formatKilometres, formatMinutes } = useFormat();
  const messages = useMessages(TODAY_MESSAGES);
  const efforts = useMessages(EFFORT_MESSAGES);
  const toneNames = useToneNames();
  const readChangesAgain = useReadAgain();
  const { ask } = useChatPrompt();
  const [tapId, setTapId] = useState<string | null>(null);
  const readAgain = { onSettled: readChangesAgain };
  const done = api.useMutation("post", "/api/v1/today/sessions/done", {
    ...readAgain,
    onSuccess: closeScale,
  });

  /** Close the scale once the effort is recorded, so a later tap draws a new tap id. */
  function closeScale(): void {
    setTapId(null);
  }
  const skip = api.useMutation("post", "/api/v1/today/sessions/skip", readAgain);
  const isSending = done.isPending || skip.isPending;
  const isPlanned = session.state !== DONE && session.state !== SKIPPED;
  const isScaleOpen = tapId !== null && isPlanned;
  const length = [
    formatMinutes(session.duration_minutes),
    ...(session.distance_km === null ? [] : [formatKilometres(session.distance_km)]),
  ].join(", ");
  return (
    <article
      aria-label={session.title}
      className="flex flex-col gap-1.5 rounded-lg border border-border bg-muted/50 px-3 py-2.5"
    >
      <div className="flex flex-wrap items-center gap-2">
        <EffortBadge tone={session.band} suffix={efforts.zone(session.zone)} />
        <span className="text-sm font-semibold">{session.title}</span>
        <span className="text-xs text-zinc-700">{length}</span>
        {session.is_key && (
          <Badge className="bg-primary text-primary-foreground">{messages.key}</Badge>
        )}
        {session.state === DONE && (
          <Badge className="bg-moderate-solid text-white">{messages.done}</Badge>
        )}
        {session.state === SKIPPED && (
          <Badge className="border border-border bg-card text-zinc-700">{messages.skipped}</Badge>
        )}
      </div>
      <p className="m-0 text-sm">{messages.whyToday(session.purpose)}</p>
      <p className="m-0 text-xs leading-relaxed text-zinc-700">{session.description}</p>
      {isPlanned && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            aria-expanded={isScaleOpen}
            disabled={isSending}
            onClick={() => {
              setTapId(isScaleOpen ? null : newClientId());
            }}
          >
            {messages.done}
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={isSending}
            onClick={() => {
              skip.mutate({ body: { tap_id: newClientId(), version, index: session.index } });
            }}
          >
            {messages.skipped}
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={isSending}
            onClick={() => {
              ask(messages.insteadWords);
            }}
          >
            {messages.somethingElse}
          </Button>
        </div>
      )}
      {tapId !== null && isPlanned && (
        <div role="group" aria-label={messages.howHard} className="flex flex-wrap gap-1">
          {effortsOf(ranges).map(({ value, band }) => (
            <Button
              key={value}
              variant="outline"
              size="sm"
              aria-label={efforts.scaleEffort(value, toneNames[band])}
              disabled={isSending}
              onClick={() => {
                done.mutate({
                  body: { tap_id: tapId, version, index: session.index, effort: value },
                });
              }}
            >
              {value}
            </Button>
          ))}
        </div>
      )}
      {done.isError && <ProblemMessage error={done.error} />}
      {skip.isError && <ProblemMessage error={skip.error} />}
    </article>
  );
}
