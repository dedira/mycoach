/**
 * The Health section of the profile page: each body area at risk with its history, how it
 * is now and when it last flared up.
 */
import type { components } from "@/api/schema";
import { useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";

import { HEALTH_STATUS_NAMES, useBodyAreaNames } from "./labels";
import { SECTION_MESSAGES } from "./messages";
import { Shortfalls } from "./ProfileSections";

type HealthSection = components["schemas"]["HealthSection"];

/**
 * Show the Health section.
 *
 * @param props - The section.
 * @param props.section - As the API gives it.
 * @returns The content.
 */
export function Health({ section }: { readonly section: HealthSection }) {
  const { formatDay } = useFormat();
  const messages = useMessages(SECTION_MESSAGES);
  const bodyAreaNames = useBodyAreaNames();
  const statusNames = useMessages(HEALTH_STATUS_NAMES);
  return (
    <>
      {section.areas.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
          {section.areas.map((entry) => (
            <li key={entry.area}>
              <span className="font-medium">{bodyAreaNames[entry.area]}</span>
              {messages.healthArea(entry.history, statusNames[entry.status])}
              {entry.last_episode === null
                ? ""
                : messages.lastEpisode(formatDay(entry.last_episode))}
            </li>
          ))}
        </ul>
      )}
      <Shortfalls reading={section} />
    </>
  );
}
