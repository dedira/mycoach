/**
 * The form of the Morphology section: the weight, saved with today's date.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_MORPHOLOGY_PATH, PROFILE_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { useMessages } from "@/i18n/LanguageProvider";

import { SaveOrCancel } from "./EditableSection";
import { MORPHOLOGY_FORM_MESSAGES } from "./messages";

type MorphologySection = components["schemas"]["MorphologySection"];

/** Step of the weight field, in kilograms. */
const WEIGHT_STEP_KG = 0.1;

/**
 * Edit the weight.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function MorphologyForm({
  section,
  onClose,
}: {
  readonly section: MorphologySection;
  readonly onClose: () => void;
}) {
  const messages = useMessages(MORPHOLOGY_FORM_MESSAGES);
  const queryClient = useQueryClient();
  const [weight, setWeight] = useState(section.weight_kg === null ? "" : String(section.weight_kg));
  const save = api.useMutation("put", PROFILE_MORPHOLOGY_PATH, {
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
  const isNumber = weight.trim() !== "" && Number.isFinite(Number(weight));
  return (
    <form
      aria-label={messages.form}
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ body: { weight_kg: Number(weight) } });
      }}
    >
      <label className="flex items-center gap-2 text-sm">
        {messages.weight}
        <input
          type="number"
          inputMode="decimal"
          step={WEIGHT_STEP_KG}
          value={weight}
          disabled={save.isPending}
          onChange={(event) => {
            setWeight(event.target.value);
          }}
          className="h-8 w-24 rounded-md border border-border bg-card px-2 text-sm"
        />
      </label>
      <SaveOrCancel canSave={isNumber} isSaving={save.isPending} onCancel={onClose} />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
