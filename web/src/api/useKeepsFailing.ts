/**
 * Whether a read keeps failing for a reason that may pass: asked again and again since
 * its last success, so the athlete is told the coach cannot be reached for now.
 */
import { useState } from "react";

import { isLasting } from "./jobs";

/** Failed reads in a row, since the last success, before the athlete is told. */
export const FAILURES_BEFORE_HINT = 2;

/** A read as the query hooks give it, with the counts of its answers. */
interface CountedRead {
  /** What it last failed with, `null` while it is asked again before any success. */
  readonly error: unknown;
  /** When it last succeeded, `0` before a first success. */
  readonly dataUpdatedAt: number;
  /** How many times it failed since it was created; never reset. */
  readonly errorUpdateCount: number;
}

/** The failures counted when the read last succeeded. */
interface SuccessMark {
  /** When it succeeded. */
  readonly at: number;
  /** Its failures until then. */
  readonly failures: number;
}

/**
 * Tell whether a read failed, for a reason that may pass, several times in a row since
 * its last success. The count of failures at the last success is kept between renders.
 * A read with no answer yet forgets its error while it is asked again, so the streak,
 * not the current error, decides; a lasting failure stops the read and is told instead.
 *
 * @param read - The read.
 * @returns Whether the athlete should be told the coach cannot be reached for now.
 */
export function useKeepsFailing(read: CountedRead): boolean {
  const [mark, setMark] = useState<SuccessMark>({
    at: read.dataUpdatedAt,
    failures: read.errorUpdateCount,
  });
  const hasSucceededSince = mark.at !== read.dataUpdatedAt;
  if (hasSucceededSince) {
    setMark({ at: read.dataUpdatedAt, failures: read.errorUpdateCount });
  }
  const failuresInARow = hasSucceededSince ? 0 : read.errorUpdateCount - mark.failures;
  const isPassing = read.error == null || !isLasting(read.error);
  return isPassing && failuresInARow >= FAILURES_BEFORE_HINT;
}
