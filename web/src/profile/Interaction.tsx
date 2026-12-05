/**
 * The Interaction preferences section of the profile page: how long the coach's text is
 * and when it gives its reasons at length.
 */
import type { components } from "@/api/schema";

import { ANSWER_LENGTH_NAMES, RATIONALE_NAMES } from "./labels";
import { Shortfalls } from "./ProfileSections";

type InteractionSection = components["schemas"]["InteractionSection"];

/**
 * Show the Interaction preferences section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Interaction({ section }: { readonly section: InteractionSection }) {
  const { preferences } = section;
  return (
    <>
      {preferences !== null && (
        <dl className="m-0 grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-muted-foreground">Answer length</dt>
          <dd className="m-0 font-medium">{ANSWER_LENGTH_NAMES[preferences.answer_length]}</dd>
          <dt className="text-muted-foreground">Reasons</dt>
          <dd className="m-0 font-medium">{RATIONALE_NAMES[preferences.rationale]}</dd>
        </dl>
      )}
      <Shortfalls reading={section} />
    </>
  );
}
