/**
 * The memory's tabs of the daily view: the changes waiting for the athlete and what the
 * coach remembers; and apart, the facts it recorded lately, each one removable.
 */
import { useQueryClient } from "@tanstack/react-query";

import {
  ACTIVITIES_PATH,
  api,
  FACTS_PATH,
  MEMORY_PATH,
  TODAY_PATH,
  WEEK_PATH,
  WEEK_REPLANS_LATEST_PATH,
} from "@/api/client";
import type { components } from "@/api/schema";
import { describeFact, SESSION_FACT } from "@/chat/describeFact";
import { useFormat } from "@/format";
import { ProblemMessage } from "@/components/ProblemMessage";
import { ReadProblem } from "@/components/ReadProblem";
import { EffortBadge } from "@/components/EffortBadge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";

type MemoryView = components["schemas"]["MemoryView"];
type ReferencedFact = components["schemas"]["ReferencedFact"];

/** Facts shown, the most recent ones. */
const RECENT_FACTS = 6;

/**
 * Show the changes waiting for the athlete and what the coach remembers.
 *
 * @returns The panel.
 */
export function MemoryPanel() {
  const memory = api.useQuery("get", MEMORY_PATH);
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <Card aria-labelledby="waiting-title">
        <CardTitle id="waiting-title">Waiting for you</CardTitle>
        <ReadProblem read={memory} />
        {memory.data !== undefined && <Pending memory={memory.data} />}
      </Card>
      <Card aria-labelledby="remembered-title">
        <CardTitle id="remembered-title">Remembered</CardTitle>
        {memory.isPending && (
          <span className="text-sm text-muted-foreground">Loading the memory.</span>
        )}
        {memory.isLoadingError && (
          <span className="text-sm text-muted-foreground">
            Not available: the memory could not be read.
          </span>
        )}
        {memory.data !== undefined && <Remembered memory={memory.data} />}
      </Card>
    </div>
  );
}

/**
 * Show the changes the coach proposes to remember, to accept or reject.
 *
 * @param props - The memory.
 * @param props.memory - What the coach remembers and proposes.
 * @returns The proposals.
 */
function Pending({ memory }: { readonly memory: MemoryView }) {
  const queryClient = useQueryClient();
  const refresh = { onSettled: refreshMemory };

  /**
   * Read the memory again once a decision is answered, refused too: a refusal means the
   * proposal was decided elsewhere, and only a fresh memory shows what still waits.
   */
  function refreshMemory(): void {
    for (const path of [MEMORY_PATH, WEEK_PATH, WEEK_REPLANS_LATEST_PATH]) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  }
  const accept = api.useMutation("post", "/api/v1/memory/proposals/{proposal_id}/accept", refresh);
  const reject = api.useMutation("post", "/api/v1/memory/proposals/{proposal_id}/reject", refresh);
  const isDeciding = accept.isPending || reject.isPending;
  const hasNone = memory.pending.length === 0;
  return (
    <>
      {hasNone && <span className="text-sm text-muted-foreground">Nothing waits for you.</span>}
      {accept.isError && <ProblemMessage error={accept.error} />}
      {reject.isError && <ProblemMessage error={reject.error} />}
      {memory.pending.map((proposal) => {
        const path = { params: { path: { proposal_id: proposal.proposal_id } } };
        return (
          <div
            key={proposal.proposal_id}
            className="flex flex-col gap-2 rounded-lg border border-primary p-3"
          >
            <span className="text-sm">{proposal.description}</span>
            <div className="flex gap-2">
              <Button
                size="sm"
                className="grow"
                disabled={isDeciding}
                onClick={() => {
                  accept.mutate(path);
                }}
              >
                Remember it
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="grow"
                disabled={isDeciding}
                onClick={() => {
                  reject.mutate(path);
                }}
              >
                Not now
              </Button>
            </div>
          </div>
        );
      })}
    </>
  );
}

/**
 * Show what the coach remembers of the athlete's week.
 *
 * @param props - The memory.
 * @param props.memory - What the coach remembers.
 * @returns The list.
 */
function Remembered({ memory }: { readonly memory: MemoryView }) {
  const { formatDay, formatWeekdays } = useFormat();
  const { weekly_commitments: weekly, preferences } = memory.constraints;
  const items = [
    ...weekly.map((commitment) => ({
      kind: "Every week",
      text: `${commitment.name}, ${formatWeekdays(commitment.weekdays)}`,
    })),
    ...(preferences.rest_weekdays.length > 0
      ? [{ kind: "Rest days", text: formatWeekdays(preferences.rest_weekdays) }]
      : []),
    ...(preferences.long_run_weekdays.length > 0
      ? [{ kind: "Long runs", text: formatWeekdays(preferences.long_run_weekdays) }]
      : []),
    ...memory.upcoming_dated_commitments.map((commitment) => ({
      kind: formatDay(commitment.date),
      text: commitment.name,
    })),
  ];
  const hasNone = items.length === 0;
  return (
    <ul className="m-0 flex list-none flex-col gap-2 p-0">
      {hasNone && <li className="text-sm text-muted-foreground">Nothing remembered yet.</li>}
      {items.map((item, position) => (
        <li key={position} className="flex flex-col">
          <span className="text-xs text-muted-foreground">{item.kind}</span>
          <span className="text-[13px]">{item.text}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * Show the facts recorded lately, each one removable as listed.
 *
 * @returns The card.
 */
export function RecentFacts() {
  const formats = useFormat();
  const queryClient = useQueryClient();
  const facts = api.useQuery("get", FACTS_PATH);
  const remove = api.useMutation("post", "/api/v1/facts/removals", { onSettled: refreshFacts });

  /**
   * Read the facts again once a removal is answered, refused too: a refusal means the
   * list changed, and only a fresh list can be removed from. The activities are read
   * again as well, since a removed effort changes the one an activity counts, and so are
   * the week, whose checks read the facts, and the debrief question, which may ask about
   * that activity again.
   */
  function refreshFacts(): void {
    for (const path of [FACTS_PATH, ACTIVITIES_PATH, WEEK_PATH, TODAY_PATH]) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  }
  const recent: ReferencedFact[] = (facts.data?.facts ?? []).slice(-RECENT_FACTS).reverse();
  const hasNone = facts.data !== undefined && recent.length === 0;
  return (
    <Card aria-labelledby="facts-title">
      <CardTitle id="facts-title">Recorded lately</CardTitle>
      <ReadProblem read={facts} />
      {remove.isError && <ProblemMessage error={remove.error} />}
      {hasNone && <span className="text-sm text-muted-foreground">Nothing recorded yet.</span>}
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {recent.map((listed) => {
          const { fact } = listed;
          const intensity = fact.kind === SESSION_FACT ? fact.intensity : null;
          return (
            <li key={listed.reference} className="flex items-center justify-between gap-2">
              <div className="flex min-w-0 flex-col gap-1">
                <span className="text-[13px]">{describeFact(fact, formats)}</span>
                {intensity !== null && <EffortBadge tone={intensity} />}
              </div>
              <Button
                size="sm"
                variant="destructive"
                aria-label={`Remove: ${describeFact(fact, formats)}`}
                disabled={remove.isPending}
                onClick={() => {
                  remove.mutate({ body: { facts: [{ index: listed.index, fact }] } });
                }}
              >
                Remove
              </Button>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
