/**
 * The lines the activities table says about its water-polo sessions: what was just saved,
 * and one line per session just removed, each with its own Undo for a few seconds.
 */
import type { ReactNode } from "react";
import { useCallback, useState } from "react";

import { type RemovedWaterPolo, UndoWaterPoloRemoval } from "./WaterPoloRemoval";

/** What the table says about its water-polo sessions, and how it is told what happened. */
export interface WaterPoloLines {
  /** The lines, to show above the table. */
  readonly lines: ReactNode;
  /** Say what was saved, in place of what was said before. */
  readonly saved: (said: string) => void;
  /** Offer Undo for a session just removed, beside the other removals still undoable. */
  readonly removed: (gone: RemovedWaterPolo) => void;
  /** Stop saying what was saved, once something else happened in the table. */
  readonly clear: () => void;
}

/**
 * Keep what the table says about its water-polo sessions.
 *
 * @returns The lines, and how to tell them what happened.
 */
export function useWaterPoloLines(): WaterPoloLines {
  const [said, setSaid] = useState<string | null>(null);
  const [removals, setRemovals] = useState<readonly RemovedWaterPolo[]>([]);
  const forget = useCallback((gone: RemovedWaterPolo) => {
    setRemovals((shown) => shown.filter((removal) => removal !== gone));
  }, []);
  const removed = useCallback((gone: RemovedWaterPolo) => {
    setSaid(null);
    setRemovals((shown) => [...shown, gone]);
  }, []);
  const clear = useCallback(() => {
    setSaid(null);
  }, []);
  return {
    lines: (
      <>
        {said !== null && (
          <span role="status" className="text-xs font-medium text-zinc-700">
            {said}
          </span>
        )}
        {removals.map((removal) => (
          <UndoWaterPoloRemoval key={removal.removalId} removed={removal} onDone={forget} />
        ))}
      </>
    ),
    saved: setSaid,
    removed,
    clear,
  };
}
