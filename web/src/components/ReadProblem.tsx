/**
 * What the athlete sees when a read of the API failed: why, when nothing could be read,
 * or that what is shown may be out of date, when an earlier read still shows.
 */
import { useMessages } from "../i18n/LanguageProvider";
import { COMPONENT_MESSAGES } from "./messages";
import { ProblemMessage } from "./ProblemMessage";

/** A read as the app follows it: what it holds and how its last attempt ended. */
interface Read {
  /** What it read last, `undefined` before a first success. */
  readonly data: unknown;
  /** Whether its last attempt failed. */
  readonly isError: boolean;
  /** Whether its last attempt failed while earlier data is still shown. */
  readonly isRefetchError: boolean;
  /** What its last attempt failed with. */
  readonly error: unknown;
}

/**
 * Say how a failed read leaves what is shown, once per read.
 *
 * @param props - The read.
 * @param props.read - The read.
 * @returns The message, or nothing when the read did not fail.
 */
export function ReadProblem({ read }: { readonly read: Read }) {
  const { stale } = useMessages(COMPONENT_MESSAGES);
  const isNothingRead = read.isError && read.data === undefined;
  if (isNothingRead) {
    return <ProblemMessage error={read.error} />;
  }
  if (read.isRefetchError) {
    return (
      <p role="status" className="m-0 text-xs text-high-ink">
        {stale}
      </p>
    );
  }
  return null;
}
