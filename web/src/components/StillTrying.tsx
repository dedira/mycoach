/**
 * The line that tells the athlete the coach cannot be reached for now, while the app
 * keeps asking.
 */

/**
 * Say the coach cannot be reached for now and the app keeps trying.
 *
 * @returns The line.
 */
export function StillTrying() {
  return (
    <span role="status" className="text-xs text-high-ink">
      The coach cannot be reached for now; still trying.
    </span>
  );
}
