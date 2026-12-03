/**
 * Removing an activity from the activities table, and undoing it at once: the trash
 * button of a row, and the line that says what was removed with its Undo button. The
 * server sets the activity aside with the efforts given to it, and brings both back on
 * Undo; a fetch of its day imports it again, without them.
 */
import { type Mutation, useIsMutating, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useEffect } from "react";

import {
  ACTIVITIES_PATH,
  api,
  FACTS_PATH,
  TODAY_PATH,
  WATER_POLO_RESTORES_PATH,
  WEEK_PATH,
} from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";

type RemovedActivity = components["schemas"]["RemovedActivity"];

/** Address that brings a removed activity back, which names its Undo while on its way. */
export const RESTORE_ACTIVITY_PATH = "/api/v1/activities/{activity_id}/restore";

/** Addresses of every Undo of the activities table, of an activity or a water-polo session. */
const UNDO_PATHS: ReadonlySet<unknown> = new Set([RESTORE_ACTIVITY_PATH, WATER_POLO_RESTORES_PATH]);

/**
 * Tell whether an Undo of the table is on its way, so no row is removed meanwhile.
 *
 * @returns True while a removed activity or water-polo session is being brought back.
 */
export function useIsUndoing(): boolean {
  return useIsMutating({ predicate: isUndo }) > 0;
}

/**
 * Tell whether a write of the app is an Undo of the activities table.
 *
 * @param mutation - The write.
 * @returns True for the Undo of an activity or of a water-polo session.
 */
function isUndo(mutation: Mutation): boolean {
  return UNDO_PATHS.has(mutation.options.mutationKey?.[1]);
}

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
  /** Whether efforts given to it left with it. */
  readonly hasEfforts: boolean;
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
  const readAgain = useReadAgain();
  const { activityId } = removed;
  const restore = api.useMutation("post", RESTORE_ACTIVITY_PATH, {
    onSuccess: close,
    onSettled: readAgain,
  });

  /** Close the line of this activity. */
  function close(): void {
    onDone(activityId);
  }
  const isUndoing = restore.isPending || restore.isError;
  useEffect(() => {
    if (isUndoing) {
      return undefined;
    }
    const timer = setTimeout(() => {
      onDone(activityId);
    }, UNDO_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [isUndoing, onDone, activityId]);
  return (
    <span role="status" className="flex flex-wrap items-center gap-2 text-xs text-zinc-700">
      {removed.hasEfforts
        ? `Removed ${removed.label}, with the effort given to it.`
        : `Removed ${removed.label}.`}
      <Button
        variant="outline"
        size="sm"
        disabled={restore.isPending}
        onClick={() => {
          restore.mutate({ params: { path: { activity_id: activityId } } });
        }}
      >
        Undo
      </Button>
      {restore.isError && <ProblemMessage error={restore.error} />}
    </span>
  );
}
