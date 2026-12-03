/**
 * Removing a water-polo session from the activities table, and undoing it at once: the
 * trash button of its row, and the line that says what was removed with its Undo button.
 * The server moves every report of the session to the removed facts, and Undo sends them
 * back to be recorded again, in their order.
 */
import { useIsMutating } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useEffect } from "react";

import { api, WATER_POLO_REMOVALS_PATH, WATER_POLO_RESTORES_PATH } from "@/api/client";
import { newClientId } from "@/api/clientId";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";

import { UNDO_MS } from "./ActivityRemoval";
import { useReadAgainAfterWaterPolo } from "./waterPoloReads";

type ListedWaterPolo = components["schemas"]["ListedWaterPolo"];
type SessionFact = components["schemas"]["SessionFact"];

/** A water-polo session just removed, as the table says it. */
export interface RemovedWaterPolo {
  /** Names this removal among the others, so its Undo line starts afresh. */
  readonly key: string;
  /** Its name and day, as the table describes it. */
  readonly label: string;
  /** The reports that left with it, sent back on Undo. */
  readonly facts: readonly SessionFact[];
}

/**
 * Tell whether an Undo of a water-polo session is on its way, so no other row is removed
 * meanwhile.
 *
 * @returns True while a removed session is being brought back.
 */
export function useIsUndoingWaterPolo(): boolean {
  return useIsMutating({ mutationKey: ["post", WATER_POLO_RESTORES_PATH] }) > 0;
}

/**
 * The trash button of one water-polo session.
 *
 * @param props - The session.
 * @param props.session - The session, as listed.
 * @param props.label - Its name and day, said by the button.
 * @param props.disabled - True while another write of the table is on its way.
 * @param props.onRemoved - Told once the session is removed, so Undo is offered.
 * @returns The button, and why the removal failed when it did.
 */
export function RemoveWaterPolo({
  session,
  label,
  disabled,
  onRemoved,
}: {
  readonly session: ListedWaterPolo;
  readonly label: string;
  readonly disabled: boolean;
  readonly onRemoved: (removed: RemovedWaterPolo) => void;
}) {
  const readAgain = useReadAgainAfterWaterPolo();
  const isUndoing = useIsUndoingWaterPolo();
  const remove = api.useMutation("post", WATER_POLO_REMOVALS_PATH, {
    /**
     * Offer Undo for the reports that left with the session.
     *
     * @param answer - The reports removed, none when they had left already.
     */
    onSuccess: (answer) => {
      if (answer.facts.length > 0) {
        onRemoved({ key: newClientId(), label, facts: answer.facts });
      }
    },
    onSettled: readAgain,
  });
  return (
    <span className="flex items-center gap-1">
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Remove ${label}`}
        disabled={disabled || isUndoing || remove.isPending}
        onClick={() => {
          remove.mutate({ body: { session_id: session.session_id, day: session.day } });
        }}
      >
        <Trash2 aria-hidden className="size-4" />
      </Button>
      {remove.isError && <ProblemMessage error={remove.error} />}
    </span>
  );
}

/**
 * Say which water-polo session was removed, and offer to bring it back for a few seconds.
 *
 * @param props - The removal.
 * @param props.removed - The session removed.
 * @param props.onDone - Told which removal's line goes: undone, or once the time passed.
 * @returns The line.
 */
export function UndoWaterPoloRemoval({
  removed,
  onDone,
}: {
  readonly removed: RemovedWaterPolo;
  readonly onDone: (removed: RemovedWaterPolo) => void;
}) {
  const readAgain = useReadAgainAfterWaterPolo();
  const restore = api.useMutation("post", WATER_POLO_RESTORES_PATH, {
    /** Close the Undo line once the reports are back. */
    onSuccess: () => {
      onDone(removed);
    },
    onSettled: readAgain,
  });
  const isUndoing = restore.isPending || restore.isError;
  useEffect(() => {
    if (isUndoing) {
      return undefined;
    }
    const timer = setTimeout(() => {
      onDone(removed);
    }, UNDO_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [isUndoing, onDone, removed]);
  return (
    <span role="status" className="flex flex-wrap items-center gap-2 text-xs text-zinc-700">
      {`Removed ${removed.label}.`}
      <Button
        variant="outline"
        size="sm"
        disabled={restore.isPending}
        onClick={() => {
          restore.mutate({ body: { facts: [...removed.facts] } });
        }}
      >
        Undo
      </Button>
      {restore.isError && <ProblemMessage error={restore.error} />}
    </span>
  );
}
