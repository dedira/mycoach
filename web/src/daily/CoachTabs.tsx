/**
 * The coach's side of the daily view, in three tabs: the chat, the memory with the count
 * of changes waiting for the athlete, and the facts recorded lately. Every tab stays
 * mounted, the others hidden, so a message being written or followed is kept when the
 * athlete looks at another tab.
 */
import type { ReactNode } from "react";
import { useState } from "react";

import { api, MEMORY_PATH } from "@/api/client";
import { cn } from "@/lib/utils";

/** The tabs, in their order. */
const TABS = ["chat", "memory", "recorded"] as const;

/** One tab. */
type Tab = (typeof TABS)[number];

/** The name of each tab, the memory's followed by its count when changes wait. */
const TAB_NAMES: Readonly<Record<Tab, string>> = {
  chat: "Chat",
  memory: "Memory",
  recorded: "Recorded",
};

/**
 * Show the tabs and the panel of the one chosen.
 *
 * @param props - The panels.
 * @param props.chat - The chat.
 * @param props.memory - The memory.
 * @param props.recorded - The facts recorded lately.
 * @returns The tabs.
 */
export function CoachTabs({
  chat,
  memory,
  recorded,
}: {
  readonly chat: ReactNode;
  readonly memory: ReactNode;
  readonly recorded: ReactNode;
}) {
  const [shown, setShown] = useState<Tab>("chat");
  const panels: Readonly<Record<Tab, ReactNode>> = { chat, memory, recorded };
  return (
    <section aria-label="Coach" className="flex min-w-0 flex-col gap-3">
      <div
        role="tablist"
        aria-label="Coach"
        className="grid grid-cols-3 gap-1 rounded-lg bg-muted p-1"
      >
        {TABS.map((tab) => (
          <button
            key={tab}
            id={`coach-tab-${tab}`}
            type="button"
            role="tab"
            aria-selected={shown === tab}
            aria-controls={`coach-panel-${tab}`}
            onClick={() => {
              setShown(tab);
            }}
            className={cn(
              "h-8 rounded-md text-[13px] font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring",
              shown === tab ? "bg-card text-foreground shadow-sm" : "text-muted-foreground",
            )}
          >
            {tab === "memory" ? <MemoryTabName /> : TAB_NAMES[tab]}
          </button>
        ))}
      </div>
      {TABS.map((tab) => (
        <div
          key={tab}
          id={`coach-panel-${tab}`}
          role="tabpanel"
          aria-labelledby={`coach-tab-${tab}`}
          hidden={shown !== tab}
        >
          {panels[tab]}
        </div>
      ))}
    </section>
  );
}

/**
 * Name the memory's tab, with the count of changes waiting for the athlete.
 *
 * @returns The name.
 */
function MemoryTabName() {
  const memory = api.useQuery("get", MEMORY_PATH);
  const waiting = memory.data?.pending.length ?? 0;
  return waiting === 0 ? TAB_NAMES.memory : `${TAB_NAMES.memory} · ${String(waiting)}`;
}
