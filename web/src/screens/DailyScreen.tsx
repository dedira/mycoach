/**
 * The daily view on the computer: the week on top, with the brief of each session from
 * today on, then the recorded activities beside the coach's tabs (the chat, the memory
 * and the facts recorded lately), stacked on a narrow window. A part that cannot
 * show its data says so in its place and leaves the others working.
 */
import { useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useLocation } from "react-router";

import {
  ACTIVITIES_PATH,
  FACTS_PATH,
  FETCH_JOB_PATH,
  FETCHES_LATEST_PATH,
  MEMORY_PATH,
  TODAY_PATH,
  WEEKLY_LOAD_PATH,
  WEEK_PATH,
} from "@/api/client";
import { MockTag } from "@/components/MockTag";
import { ScreenBoundary } from "@/components/ScreenBoundary";
import { ActivitiesPanel, ActivitiesTable } from "@/daily/ActivitiesTable";
import { FetchActivities } from "@/daily/FetchActivities";
import { CoachTabs } from "@/daily/CoachTabs";
import { MemoryPanel, RecentFacts } from "@/daily/MemoryPanel";
import { ChatPromptProvider } from "@/chat/ChatPrompt";
import { TodayBrief } from "@/daily/TodayBrief";
import { WeeklyLoadChart } from "@/daily/WeeklyLoadChart";
import { WeekStrip } from "@/daily/WeekStrip";
import { DISPLAY_LOCALE } from "@/format";

import { ChatScreen } from "./ChatScreen";

/** How today is written in the header, such as "Thursday 26 November". */
const TODAY_LABEL = new Intl.DateTimeFormat(DISPLAY_LOCALE, {
  weekday: "long",
  day: "numeric",
  month: "long",
});

/** What the activities table reads. */
const ACTIVITIES_READS = [ACTIVITIES_PATH];

/** What the fetch of activities reads. */
const FETCH_READS = [FETCHES_LATEST_PATH, FETCH_JOB_PATH];

/** What the weekly load chart reads. */
const LOAD_READS = [WEEKLY_LOAD_PATH];

/** What the brief of the day reads. */
const TODAY_READS = [TODAY_PATH];

/** What the week strip reads. */
const WEEK_READS = [WEEK_PATH, "/api/v1/week-proposals/{job_id}"];

/** What the chat reads. */
const CHAT_READS = [TODAY_PATH, "/api/v1/messages/latest", "/api/v1/messages/{job_id}"];

/** What the memory panel reads. */
const MEMORY_READS = [MEMORY_PATH];

/** What the recorded facts read. */
const FACTS_READS = [FACTS_PATH];

/**
 * Show everything of the day in one view.
 *
 * @returns The view.
 */
export function DailyScreen() {
  return (
    <ChatPromptProvider>
      <div className="mx-auto flex max-w-[1400px] flex-col gap-5 px-6 pt-5 pb-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-sm text-muted-foreground">{TODAY_LABEL.format(new Date())}</span>
          <span className="flex items-center gap-2 text-xs text-muted-foreground">
            Weeks before the race and build phase
            <MockTag missing="no route gives the season outline yet" />
          </span>
        </div>
        <PanelBoundary reads={LOAD_READS}>
          <WeeklyLoadChart />
        </PanelBoundary>
        <PanelBoundary reads={TODAY_READS}>
          <TodayBrief />
        </PanelBoundary>
        <PanelBoundary reads={WEEK_READS}>
          <WeekStrip />
        </PanelBoundary>
        <div className="flex flex-wrap items-start gap-5">
          <div className="min-w-0 flex-[999_1_620px]">
            <ActivitiesPanel
              fetch={
                <PanelBoundary reads={FETCH_READS}>
                  <FetchActivities />
                </PanelBoundary>
              }
            >
              <PanelBoundary reads={ACTIVITIES_READS}>
                <ActivitiesTable />
              </PanelBoundary>
            </ActivitiesPanel>
          </div>
          <div className="max-w-[520px] min-w-0 flex-[1_1_380px]">
            <CoachTabs
              chat={
                <PanelBoundary reads={CHAT_READS}>
                  <ChatScreen />
                </PanelBoundary>
              }
              memory={
                <PanelBoundary reads={MEMORY_READS}>
                  <MemoryPanel />
                </PanelBoundary>
              }
              recorded={
                <PanelBoundary reads={FACTS_READS}>
                  <RecentFacts />
                </PanelBoundary>
              }
            />
          </div>
        </div>
      </div>
    </ChatPromptProvider>
  );
}

/**
 * Keep a failure of one part of the view to that part: after a failure, what that part
 * read is reset, and following a link, even to this view, starts the part afresh. The
 * reads are reset rather than removed, so the other parts that share one keep following
 * it and are still read again when a message or a decision changes it.
 *
 * @param props - The part.
 * @param props.reads - The addresses the part reads.
 * @param props.children - The part of the view.
 * @returns The part, or why it failed.
 */
function PanelBoundary({
  reads,
  children,
}: {
  readonly reads: readonly string[];
  readonly children: ReactNode;
}) {
  const location = useLocation();
  const queryClient = useQueryClient();
  return (
    <ScreenBoundary
      visit={location.key}
      onFailure={() => {
        for (const path of reads) {
          void queryClient.resetQueries({ queryKey: ["get", path] });
        }
      }}
    >
      {children}
    </ScreenBoundary>
  );
}
