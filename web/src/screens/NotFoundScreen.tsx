/**
 * The screen shown for an address the app does not have.
 */
import { Link } from "react-router";

/**
 * Say the address leads nowhere and offer the way back.
 *
 * @returns The screen.
 */
export function NotFoundScreen() {
  return (
    <section aria-labelledby="not-found-title">
      <h2 id="not-found-title">Nothing here</h2>
      <p>
        This address leads to no screen. <Link to="/">Back to today</Link>
      </p>
    </section>
  );
}
