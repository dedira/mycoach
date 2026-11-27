/**
 * The daily view on the computer: the week on top, then today, the chat and the memory
 * side by side, stacked on a narrow window. A part that cannot show its data says so in
 * its place and leaves the others working.
 */
import { useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useLocation } from "react-router";

import { MockTag } from "@/components/MockTag";
import { ScreenBoundary } from "@/components/ScreenBoundary";
import { MemoryPanel } from "@/daily/MemoryPanel";
import { TodayPanel } from "@/daily/TodayPanel";
import { WeekStrip } from "@/daily/WeekStrip";

import { ChatScreen } from "./ChatScreen";

/** How today is written in the header, such as "Thursday 26 November". */
const TODAY_LABEL = new Intl.DateTimeFormat("en-GB", {
  weekday: "long",
  day: "numeric",
  month: "long",
});

/**
 * Show everything of the day in one view.
 *
 * @returns The view.
 */
export function DailyScreen() {
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-5 px-6 pt-5 pb-7">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-sm text-muted-foreground">{TODAY_LABEL.format(new Date())}</span>
        <span className="flex items-center gap-2 text-xs text-muted-foreground">
          Weeks before the race and build phase
          <MockTag missing="no route gives the season outline yet" />
        </span>
      </div>
      <PanelBoundary>
        <WeekStrip />
      </PanelBoundary>
      <div className="flex flex-wrap items-start gap-5">
        <div className="max-w-[420px] min-w-0 flex-[1_1_340px]">
          <PanelBoundary>
            <TodayPanel />
          </PanelBoundary>
        </div>
        <div className="min-w-0 flex-[999_1_460px]">
          <PanelBoundary>
            <ChatScreen />
          </PanelBoundary>
        </div>
        <div className="max-w-[360px] min-w-0 flex-[1_1_300px]">
          <PanelBoundary>
            <MemoryPanel />
          </PanelBoundary>
        </div>
      </div>
    </div>
  );
}

/**
 * Keep a failure of one part of the view to that part: after a failure, what was read is
 * forgotten, and following a link, even to this view, starts the part afresh.
 *
 * @param props - The part.
 * @param props.children - The part of the view.
 * @returns The part, or why it failed.
 */
function PanelBoundary({ children }: { readonly children: ReactNode }) {
  const location = useLocation();
  const queryClient = useQueryClient();
  return (
    <ScreenBoundary
      visit={location.key}
      onFailure={() => {
        queryClient.removeQueries();
      }}
    >
      {children}
    </ScreenBoundary>
  );
}
