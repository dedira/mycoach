/**
 * The coach's side of the daily view, in three tabs: the chat, the memory with the count
 * of changes waiting for the athlete, and the facts recorded lately. Every tab stays
 * mounted, the others hidden, so a message being written or followed is kept when the
 * athlete looks at another tab.
 */
import type { KeyboardEvent, ReactNode } from "react";
import { useState } from "react";

import { api, MEMORY_PATH } from "@/api/client";
import { useChatPrompt } from "@/chat/ChatPrompt";
import { useMessages } from "@/i18n/LanguageProvider";
import { cn } from "@/lib/utils";

import { COACH_MESSAGES, type CoachTab, TAB_NAMES } from "./messages/coach";

/** Said in the memory's tab when the memory could not be read. */
const UNREAD = "?";

/** The tabs, in their order. */
const TABS: readonly CoachTab[] = ["chat", "memory", "recorded"];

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
  const names = useMessages(TAB_NAMES);
  const messages = useMessages(COACH_MESSAGES);
  const [shown, setShown] = useState<CoachTab>("chat");
  const { request } = useChatPrompt();
  const [answered, setAnswered] = useState(request?.number ?? 0);
  const isNewRequest = request !== null && request.number !== answered;
  if (isNewRequest) {
    setAnswered(request.number);
    setShown("chat");
  }
  const panels: Readonly<Record<CoachTab, ReactNode>> = { chat, memory, recorded };

  /**
   * Move to another tab with the arrow keys, Home or End, as a tab list does, and
   * focus it.
   *
   * @param event - The key pressed on a tab.
   */
  function move(event: KeyboardEvent<HTMLDivElement>): void {
    const place = nextPlace(event.key, TABS.indexOf(shown), TABS.length);
    if (place === null) {
      return;
    }
    event.preventDefault();
    const tab = TABS[place];
    if (tab === undefined) {
      throw new RangeError(`No tab at place ${String(place)}`);
    }
    setShown(tab);
    document.getElementById(`coach-tab-${tab}`)?.focus();
  }
  return (
    <section aria-label={messages.coach} className="flex min-w-0 flex-col gap-3">
      <div
        role="tablist"
        aria-label={messages.coach}
        onKeyDown={move}
        className="grid grid-cols-3 gap-1 rounded-lg bg-muted p-1"
      >
        {TABS.map((tab) => (
          <button
            key={tab}
            id={`coach-tab-${tab}`}
            type="button"
            role="tab"
            aria-selected={shown === tab}
            tabIndex={shown === tab ? 0 : -1}
            aria-controls={`coach-panel-${tab}`}
            onClick={() => {
              setShown(tab);
            }}
            className={cn(
              "h-8 rounded-md text-[13px] font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring",
              shown === tab ? "bg-card text-foreground shadow-sm" : "text-muted-foreground",
            )}
          >
            {tab === "memory" ? <MemoryTabName /> : names[tab]}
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
          tabIndex={0}
        >
          {panels[tab]}
        </div>
      ))}
    </section>
  );
}

/**
 * Name the memory's tab, with the count of changes waiting for the athlete, or a sign
 * that the memory could not be read, so a failure shows while another tab is open.
 *
 * @returns The name.
 */
function MemoryTabName() {
  const { memory: name } = useMessages(TAB_NAMES);
  const memory = api.useQuery("get", MEMORY_PATH);
  if (memory.data === undefined) {
    return memory.isError ? `${name} · ${UNREAD}` : name;
  }
  const waiting = memory.data.pending.length;
  return waiting === 0 ? name : `${name} · ${String(waiting)}`;
}

/**
 * Find where a key moves from a tab: the next or previous one, round the list, the
 * first or the last.
 *
 * @param key - The key pressed.
 * @param place - The place of the tab shown.
 * @param count - How many tabs there are.
 * @returns The place to move to, or `null` for a key that moves nowhere.
 */
function nextPlace(key: string, place: number, count: number): number | null {
  switch (key) {
    case "ArrowRight":
      return (place + 1) % count;
    case "ArrowLeft":
      return (place - 1 + count) % count;
    case "Home":
      return 0;
    case "End":
      return count - 1;
    default:
      return null;
  }
}
