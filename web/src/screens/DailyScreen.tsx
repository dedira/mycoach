/**
 * The daily view on the computer: the week on top, then today, the chat and the memory
 * side by side, stacked on a narrow window.
 */
import { MockTag } from "@/components/MockTag";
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
      <WeekStrip />
      <div className="flex flex-wrap items-start gap-5">
        <div className="max-w-[420px] min-w-0 flex-[1_1_340px]">
          <TodayPanel />
        </div>
        <div className="min-w-0 flex-[999_1_460px]">
          <ChatScreen />
        </div>
        <div className="max-w-[360px] min-w-0 flex-[1_1_300px]">
          <MemoryPanel />
        </div>
      </div>
    </div>
  );
}
