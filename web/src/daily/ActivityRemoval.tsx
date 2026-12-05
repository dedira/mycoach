/**
 * Removing an activity from the activities table, and undoing it at once: the trash
 * button of a row, and the line that says what was removed with its Undo button. The
 * server sets the activity aside with the efforts given to it, and brings both back on
 * Undo; a fetch of its day imports it again, without them.
 */
import { Trash2 } from "lucide-react";
import { useEffect } from "react";

import { api, REMOVE_ACTIVITY_PATH, RESTORE_ACTIVITY_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";
import { useMessages } from "@/i18n/LanguageProvider";

import { ACTIVITIES_MESSAGES } from "./messages/activities";
import { useReadAgain } from "./tableReads";
import { useIsTableWriting } from "./tableWrites";

type RemovedActivity = components["schemas"]["RemovedActivity"];

/** How long the Undo button stays, after which the removal stands. */
export const UNDO_MS = 10_000;

/** An activity just removed, as the table says it. */
export interface Removed {
  /** Its identifier. */
  readonly activityId: string;
  /** Its name and day, as the table describes it. */
  readonly label: string;
  /** Whether efforts given to it left with it. */
  readonly hasEfforts: boolean;
}

/**
 * The trash button of one activity.
 *
 * @param props - The activity.
 * @param props.activityId - Its identifier.
 * @param props.label - Its name and day, said by the button.
 * @param props.disabled - True while another write of the table is on its way.
 * @param props.onRemoved - Told once the activity is removed, so Undo is offered.
 * @returns The button, and why the removal failed when it did.
 */
export function RemoveActivity({
  activityId,
  label,
  disabled,
  onRemoved,
}: {
  readonly activityId: string;
  readonly label: string;
  readonly disabled: boolean;
  readonly onRemoved: (removed: Removed) => void;
}) {
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const readAgain = useReadAgain();
  const remove = api.useMutation("post", REMOVE_ACTIVITY_PATH, {
    onSuccess: offerUndo,
    onSettled: readAgain,
  });

  /**
   * Tell the table the activity left, so Undo is offered.
   *
   * @param answer - What the removal answered.
   * @param answer.removed_facts - The efforts and reports that left with it.
   */
  function offerUndo(answer: RemovedActivity): void {
    onRemoved({ activityId, label, hasEfforts: answer.removed_facts.length > 0 });
  }
  return (
    <span className="flex items-center gap-1">
      <Button
        variant="ghost"
        size="sm"
        aria-label={messages.removeLabel(label)}
        disabled={disabled}
        onClick={() => {
          remove.mutate({ params: { path: { activity_id: activityId } } });
        }}
      >
        <Trash2 aria-hidden className="size-4" />
      </Button>
      {remove.isError && <ProblemMessage error={remove.error} />}
    </span>
  );
}

/**
 * Say which activity was removed, and offer to bring it back for a few seconds.
 *
 * @param props - The removal.
 * @param props.removed - The activity removed.
 * @param props.onDone - Told, with the activity, when its line goes: undone, or once the
 * time passed; a line of another activity shown since stays.
 * @returns The line.
 */
export function UndoRemoval({
  removed,
  onDone,
}: {
  readonly removed: Removed;
  readonly onDone: (activityId: string) => void;
}) {
  const messages = useMessages(ACTIVITIES_MESSAGES);
  const readAgain = useReadAgain();
  const isWriting = useIsTableWriting();
  const { activityId } = removed;
  const restore = api.useMutation("post", RESTORE_ACTIVITY_PATH, {
    onSuccess: close,
    onSettled: readAgain,
  });

  /** Close the line of this activity. */
  function close(): void {
    onDone(activityId);
  }
  const isHeld = isWriting || restore.isError;
  useEffect(() => {
    if (isHeld) {
      return undefined;
    }
    const timer = setTimeout(() => {
      onDone(activityId);
    }, UNDO_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [isHeld, onDone, activityId]);
  return (
    <span role="status" className="flex flex-wrap items-center gap-2 text-xs text-zinc-700">
      {messages.removed(removed.label, removed.hasEfforts)}
      <Button
        variant="outline"
        size="sm"
        disabled={isWriting}
        onClick={() => {
          restore.mutate({ params: { path: { activity_id: activityId } } });
        }}
      >
        {messages.undo}
      </Button>
      {restore.isError && <ProblemMessage error={restore.error} />}
    </span>
  );
}
