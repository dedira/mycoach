/**
 * The identifier a form sends its values under: the same while it sends the same values
 * again, as a retry after a lost answer does, and a new one once a value changed.
 */
import { useRef } from "react";

import { newClientId } from "@/api/clientId";

/** The values last sent, written as one key, and the identifier they went under. */
interface LastSend {
  /** The values sent, as JSON. */
  readonly values: string;
  /** The identifier drawn for them. */
  readonly identifier: string;
}

/**
 * Keep the identifier of the values a form sends.
 *
 * @returns Gives the identifier to send values under: the last one for the same values,
 *   a new one otherwise.
 */
export function useSendIdentifier(): (values: unknown) => string {
  const last = useRef<LastSend | null>(null);
  return (values) => {
    const written = JSON.stringify(values);
    if (last.current?.values !== written) {
      last.current = { values: written, identifier: newClientId() };
    }
    return last.current.identifier;
  };
}
