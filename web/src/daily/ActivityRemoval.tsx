/**
 * Removing an activity from the activities table, and undoing it at once: the trash
 * button of a row, and the line that says what was removed with its Undo button. The
 * server sets the activity aside with the efforts given to it, and brings both back on
 * Undo; a fetch of its day imports it again, without them.
 */
import { useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useEffect } from "react";

import { ACTIVITIES_PATH, api, FACTS_PATH, TODAY_PATH, WEEK_PATH } from "@/api/client";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";

/** How long the Undo button stays, after which the removal stands. */
export const UNDO_MS = 10_000;

/** What a removal or its undoing changes, read again once it is answered. */
const CHANGED_READS = [ACTIVITIES_PATH, FACTS_PATH, WEEK_PATH, TODAY_PATH];

/** An activity just removed, as the table says it. */
export interface Removed {
  /** Its identifier. */
  readonly activityId: string;
  /** Its name and day, as the table describes it. */
  readonly label: string;
}

/**
 * Read again what a removal or its undoing changes: the activities, the facts, the week,
 * whose checks read them, and the debrief question.
 *
 * @returns The function that reads them again.
 */
function useReadAgain(): () => void {
  const queryClient = useQueryClient();
  return () => {
    for (const path of CHANGED_READS) {
      void queryClient.invalidateQueries({ queryKey: ["get", path] });
    }
  };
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
  const readAgain = useReadAgain();
  const remove = api.useMutation("post", "/api/v1/activities/{activity_id}/removal", {
    onSuccess: offerUndo,
    onSettled: readAgain,
  });

  /** Tell the table the activity left, so Undo is offered. */
  function offerUndo(): void {
    onRemoved({ activityId, label });
  }
  return (
    <span className="flex items-center gap-1">
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Remove ${label}`}
        disabled={disabled || remove.isPending}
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
 * @param props.onDone - Told when the line goes: undone, or once the time passed.
 * @returns The line.
 */
export function UndoRemoval({
  removed,
  onDone,
}: {
  readonly removed: Removed;
  readonly onDone: () => void;
}) {
  const readAgain = useReadAgain();
  const restore = api.useMutation("post", "/api/v1/activities/{activity_id}/restore", {
    onSuccess: onDone,
    onSettled: readAgain,
  });
  const isUndoing = restore.isPending || restore.isError;
  useEffect(() => {
    if (isUndoing) {
      return undefined;
    }
    const timer = setTimeout(onDone, UNDO_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [isUndoing, onDone, removed]);
  return (
    <span role="status" className="flex flex-wrap items-center gap-2 text-xs text-zinc-700">
      Removed {removed.label}, with the effort given to it.
      <Button
        variant="outline"
        size="sm"
        disabled={restore.isPending}
        onClick={() => {
          restore.mutate({ params: { path: { activity_id: removed.activityId } } });
        }}
      >
        Undo
      </Button>
      {restore.isError && <ProblemMessage error={restore.error} />}
    </span>
  );
}
