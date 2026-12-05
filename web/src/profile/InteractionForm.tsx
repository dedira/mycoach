/**
 * The form of the Interaction preferences section: the length of the coach's text and
 * when it gives its reasons at length. Saving plans nothing again: the next text follows.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_INTERACTION_PATH, PROFILE_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";

import { SaveOrCancel } from "./EditableSection";
import { ANSWER_LENGTH_NAMES, RATIONALE_NAMES } from "./labels";

type InteractionSection = components["schemas"]["InteractionSection"];
type AnswerLength = components["schemas"]["AnswerLength"];
type RationaleMode = components["schemas"]["RationaleMode"];

/** The choice of a preference the athlete has not said yet. */
const NOT_SAID = "";

/** Said when a preference is still to choose. */
const BOTH_NEEDED = "Choose an answer length and when the reasons are given.";

/** Classes of a select of the form. */
const INPUT_CLASS = "h-8 rounded-md border border-border bg-card px-2 text-sm";

/**
 * Tell whether a value of a select names an answer length.
 *
 * @param value - The value chosen.
 * @returns True for a length.
 */
function isLength(value: string): value is AnswerLength {
  return Object.hasOwn(ANSWER_LENGTH_NAMES, value);
}

/**
 * Tell whether a value of a select names a rationale mode.
 *
 * @param value - The value chosen.
 * @returns True for a mode.
 */
function isRationale(value: string): value is RationaleMode {
  return Object.hasOwn(RATIONALE_NAMES, value);
}

/**
 * Edit how the athlete likes the coach to talk to them.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function InteractionForm({
  section,
  onClose,
}: {
  readonly section: InteractionSection;
  readonly onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [length, setLength] = useState<AnswerLength | null>(
    section.preferences?.answer_length ?? null,
  );
  const [rationale, setRationale] = useState<RationaleMode | null>(
    section.preferences?.rationale ?? null,
  );
  const save = api.useMutation("put", PROFILE_INTERACTION_PATH, {
    /**
     * Show the profile the API answers, and close the form.
     *
     * @param profile - The profile read again after the save.
     */
    onSuccess: (profile) => {
      queryClient.setQueryData(api.queryOptions("get", PROFILE_PATH).queryKey, profile);
      onClose();
    },
  });
  const body = length !== null && rationale !== null ? { answer_length: length, rationale } : null;
  const isComplete = body !== null;
  return (
    <form
      aria-label="Interaction preferences"
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (body !== null) {
          save.mutate({ body });
        }
      }}
    >
      <fieldset
        disabled={save.isPending}
        className="m-0 flex flex-wrap items-center gap-3 border-0 p-0 text-sm"
      >
        <label className="flex items-center gap-1">
          Answer length
          <select
            value={length ?? NOT_SAID}
            onChange={(event) => {
              const chosen = event.target.value;
              setLength(isLength(chosen) ? chosen : null);
            }}
            className={INPUT_CLASS}
          >
            <option value={NOT_SAID}>not said</option>
            {Object.entries(ANSWER_LENGTH_NAMES).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1">
          Reasons
          <select
            value={rationale ?? NOT_SAID}
            onChange={(event) => {
              const chosen = event.target.value;
              setRationale(isRationale(chosen) ? chosen : null);
            }}
            className={INPUT_CLASS}
          >
            <option value={NOT_SAID}>not said</option>
            {Object.entries(RATIONALE_NAMES).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </fieldset>
      {!isComplete && <p className="m-0 text-sm text-muted-foreground">{BOTH_NEEDED}</p>}
      <SaveOrCancel canSave={isComplete} isSaving={save.isPending} onCancel={onClose} />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
