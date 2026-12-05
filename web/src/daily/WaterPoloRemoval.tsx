/**
 * Removing a water-polo session from the activities table, and undoing it at once: the
 * trash button of its row, and the line that says what was removed with its Undo button.
 * The server moves every report of the session to the removed facts under the identifier
 * of the removal, and Undo names that removal to record them again, in their order.
 */
import { Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { api, WATER_POLO_REMOVALS_PATH, WATER_POLO_RESTORES_PATH } from "@/api/client";
import { newClientId } from "@/api/clientId";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";
import { useMessages } from "@/i18n/LanguageProvider";

import { UNDO_MS } from "./ActivityRemoval";
import { ACTIVITIES_MESSAGES } from "./messages/activities";
import { WATER_POLO_MESSAGES } from "./messages/waterPolo";
import { useReadAgain } from "./tableReads";
import { useIsTableWriting } from "./tableWrites";

type ListedWaterPolo = components["schemas"]["ListedWaterPolo"];

/** A water-polo session just removed, as the table says it. */
export interface RemovedWaterPolo {
  /** The removal, as the server named it, which Undo names to bring the session back. */
  readonly removalId: string;
  /** Its name and day, as the table describes it. */
  readonly label: string;
}

/**
 * The trash button of one water-polo session.
 *
 * @param props - The session.
 * @param props.session - The session, as listed.
 * @param props.label - Its name and day, said by the button.
 * @param props.disabled - True while another write of the table is on its way.
 * @param props.onRemoved - Told once the session is removed, so Undo is offered.
 * @param props.onAlreadyRemoved - Told, with its label, that another removal had already
 * taken the session, so there is nothing to undo.
 * @returns The button, and why the removal failed when it did.
 */
export function RemoveWaterPolo({
  session,
  label,
  disabled,
  onRemoved,
  onAlreadyRemoved,
}: {
  readonly session: ListedWaterPolo;
  readonly label: string;
  readonly disabled: boolean;
  readonly onRemoved: (removed: RemovedWaterPolo) => void;
  readonly onAlreadyRemoved: (label: string) => void;
}) {
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const readAgain = useReadAgain();
  const [removalId, setRemovalId] = useState(newClientId);
  const remove = api.useMutation("post", WATER_POLO_REMOVALS_PATH, {
    /**
     * Tell the table the session left, or that another removal had taken it, and draw the
     * identifier of the next removal.
     *
     * @param answer - The removal, without reports when another one had taken them.
     */
    onSuccess: (answer) => {
      setRemovalId(newClientId());
      if (answer.facts.length > 0) {
        onRemoved({ removalId: answer.removal_id, label });
      } else {
        onAlreadyRemoved(label);
      }
    },
    onSettled: readAgain,
  });
  return (
    <span className="flex items-center gap-1">
      <Button
        variant="ghost"
        size="sm"
        aria-label={messages.removeLabel(label)}
        disabled={disabled}
        onClick={() => {
          remove.mutate({
            body: {
              removal_id: removalId,
              session: { session_id: session.session_id, day: session.day },
            },
          });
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
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const { undoRemoval } = useMessages(WATER_POLO_MESSAGES);
  const readAgain = useReadAgain();
  const isWriting = useIsTableWriting();
  const restore = api.useMutation("post", WATER_POLO_RESTORES_PATH, {
    /** Close the Undo line once the reports are back. */
    onSuccess: () => {
      onDone(removed);
    },
    onSettled: readAgain,
  });
  const isHeld = isWriting;
  useEffect(() => {
    if (isHeld) {
      return undefined;
    }
    const timer = setTimeout(() => {
      onDone(removed);
    }, UNDO_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [isHeld, onDone, removed]);
  return (
    <span role="status" className="flex flex-wrap items-center gap-2 text-xs text-zinc-700">
      {messages.removed(removed.label, false)}
      <Button
        variant="outline"
        size="sm"
        aria-label={undoRemoval(removed.label)}
        disabled={isWriting}
        onClick={() => {
          restore.mutate({ body: { removal_id: removed.removalId } });
        }}
      >
        {messages.undo}
      </Button>
      {restore.isError && <ProblemMessage error={restore.error} />}
    </span>
  );
}
