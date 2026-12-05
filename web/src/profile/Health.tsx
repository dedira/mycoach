/**
 * The Health section of the profile page: each body area at risk with its history, how it
 * is now and when it last flared up.
 */
import type { components } from "@/api/schema";
import { useFormat } from "@/format";

import { BODY_AREA_NAMES, HEALTH_STATUS_NAMES } from "./labels";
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
  return (
    <>
      {section.areas.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
          {section.areas.map((entry) => (
            <li key={entry.area}>
              <span className="font-medium">{BODY_AREA_NAMES[entry.area]}</span>
              {`: ${entry.history}, now ${HEALTH_STATUS_NAMES[entry.status]}`}
              {entry.last_episode === null ? "" : `, last episode ${formatDay(entry.last_episode)}`}
            </li>
          ))}
        </ul>
      )}
      <Shortfalls reading={section} />
    </>
  );
}
