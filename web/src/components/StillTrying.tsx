/**
 * The line that tells the athlete the coach cannot be reached for now, while the app
 * keeps asking.
 */
import { useMessages } from "../i18n/LanguageProvider";
import { COMPONENT_MESSAGES } from "./messages";

/**
 * Say the coach cannot be reached for now and the app keeps trying.
 *
 * @returns The line.
 */
export function StillTrying() {
  const { stillTrying } = useMessages(COMPONENT_MESSAGES);
  return (
    <span role="status" className="text-xs text-high-ink">
      {stillTrying}
    </span>
  );
}
