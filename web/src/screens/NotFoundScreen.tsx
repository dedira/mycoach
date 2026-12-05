/**
 * The screen shown for an address the app does not have.
 */
import { Link } from "react-router";

import { useMessages } from "../i18n/LanguageProvider";
import { SCREEN_MESSAGES } from "./messages";

/**
 * Say the address leads nowhere and offer the way back.
 *
 * @returns The screen.
 */
export function NotFoundScreen() {
  const messages = useMessages(SCREEN_MESSAGES);
  return (
    <section aria-labelledby="not-found-title">
      <h2 id="not-found-title">{messages.nothingHere}</h2>
      <p>
        {messages.noScreen} <Link to="/">{messages.backToToday}</Link>
      </p>
    </section>
  );
}
