/**
 * The lines the activities table says about its water-polo sessions: what was just saved,
 * where a session just added is listed when the page shown does not hold it, and one line
 * per session just removed, each with its own Undo for a few seconds.
 */
import type { components } from "@/api/schema";
import type { ReactNode } from "react";
import { useCallback, useState } from "react";

import { type RemovedWaterPolo, UndoWaterPoloRemoval } from "./WaterPoloRemoval";

type ListedWaterPolo = components["schemas"]["ListedWaterPolo"];

/** The water-polo sessions of the page shown, and when they were read. */
export interface ShownWaterPolo {
  /** The sessions of the page, `undefined` before the first read. */
  readonly sessions: readonly ListedWaterPolo[] | undefined;
  /** When the page was last read, in milliseconds since the epoch. */
  readonly readAt: number;
}

/** A session just added, and when the page was read before it was. */
interface Added {
  /** The identifier drawn for the session. */
  readonly sessionId: string;
  /** When the page shown then had been read. */
  readonly readBefore: number;
}

/** What the table says about its water-polo sessions, and how it is told what happened. */
export interface WaterPoloLines {
  /** The lines, to show above the table. */
  readonly lines: ReactNode;
  /** Say what was saved, in place of what was said before. */
  readonly saved: (said: string) => void;
  /** Say what was added, and where it is listed once the page read again does not hold it. */
  readonly added: (said: string, sessionId: string) => void;
  /** Offer Undo for a session just removed, or say another removal had taken it. */
  readonly removed: (gone: RemovedWaterPolo) => void;
  /** Stop saying what was saved, once something else happened in the table. */
  readonly clear: () => void;
}

/**
 * Keep what the table says about its water-polo sessions.
 *
 * @param shown - The water-polo sessions of the page shown.
 * @returns The lines, and how to tell them what happened.
 */
export function useWaterPoloLines(shown: ShownWaterPolo): WaterPoloLines {
  const [said, setSaid] = useState<string | null>(null);
  const [adding, setAdding] = useState<Added | null>(null);
  const [removals, setRemovals] = useState<readonly RemovedWaterPolo[]>([]);
  const forget = useCallback((gone: RemovedWaterPolo) => {
    setRemovals((kept) => kept.filter((removal) => removal !== gone));
  }, []);
  const say = useCallback((next: string | null) => {
    setSaid(next);
    setAdding(null);
  }, []);
  const removed = useCallback(
    (gone: RemovedWaterPolo) => {
      if (gone.isAlreadyRemoved) {
        say(`${gone.label} was already removed.`);
      } else {
        say(null);
        setRemovals((kept) => [...kept, gone]);
      }
    },
    [say],
  );
  const { sessions, readAt } = shown;
  const added = useCallback(
    (next: string, sessionId: string) => {
      setSaid(next);
      setAdding({ sessionId, readBefore: readAt });
    },
    [readAt],
  );
  const clear = useCallback(() => {
    say(null);
  }, [say]);
  const isAddedElsewhere =
    adding !== null &&
    sessions !== undefined &&
    readAt > adding.readBefore &&
    !sessions.some((session) => session.session_id === adding.sessionId);
  return {
    lines: (
      <>
        {said !== null && (
          <span role="status" className="flex flex-wrap gap-1 text-xs font-medium text-zinc-700">
            <span>{said}</span>
            {isAddedElsewhere && <span>It is listed on another page of the table.</span>}
          </span>
        )}
        {removals.map((removal) => (
          <UndoWaterPoloRemoval key={removal.removalId} removed={removal} onDone={forget} />
        ))}
      </>
    ),
    saved: say,
    added,
    removed,
    clear,
  };
}
