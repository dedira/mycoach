/**
 * A section of the profile page that the athlete can edit in place: its values, with an
 * Edit button, or its form, with Save and Cancel.
 */
import type { ReactNode } from "react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { useMessages } from "@/i18n/LanguageProvider";

import { FORM_MESSAGES } from "./messages";
import { ProfileSection } from "./ProfileSections";

/**
 * Show a section, and its form in place of its values while the athlete edits it.
 *
 * @param props - The section.
 * @param props.title - Its title.
 * @param props.view - Its values.
 * @param props.form - Its form, given how to close it.
 * @returns The card.
 */
export function EditableSection({
  title,
  view,
  form,
}: {
  readonly title: string;
  readonly view: ReactNode;
  readonly form: (close: () => void) => ReactNode;
}) {
  const messages = useMessages(FORM_MESSAGES);
  const [isEditing, setIsEditing] = useState(false);
  const edit = (
    <Button
      type="button"
      variant="outline"
      size="sm"
      aria-label={messages.editSection(title)}
      onClick={() => {
        setIsEditing(true);
      }}
    >
      {messages.edit}
    </Button>
  );
  return (
    <ProfileSection title={title} action={isEditing ? null : edit}>
      {isEditing
        ? form(() => {
            setIsEditing(false);
          })
        : view}
    </ProfileSection>
  );
}

/**
 * The buttons closing a section's form.
 *
 * @param props - What they act on.
 * @param props.canSave - True when the form can be sent.
 * @param props.isSaving - True while it is on its way.
 * @param props.onCancel - Closes the form without saving.
 * @returns The buttons.
 */
export function SaveOrCancel({
  canSave,
  isSaving,
  onCancel,
}: {
  readonly canSave: boolean;
  readonly isSaving: boolean;
  readonly onCancel: () => void;
}) {
  const messages = useMessages(FORM_MESSAGES);
  return (
    <div className="flex items-center gap-2">
      <Button type="submit" size="sm" disabled={!canSave || isSaving}>
        {messages.save}
      </Button>
      <Button type="button" variant="ghost" size="sm" disabled={isSaving} onClick={onCancel}>
        {messages.cancel}
      </Button>
    </div>
  );
}
