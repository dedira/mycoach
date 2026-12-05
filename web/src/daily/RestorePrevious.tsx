/**
 * The button that brings the previous version of this week back, as the athlete's own
 * decision: the days to come of that version return, the days past stay as they are. A
 * version that breaks a rule now is refused, and the rules it breaks are listed, each with
 * the session and the day concerned, without the figures the server gives.
 */
import { useQueryClient } from "@tanstack/react-query";

import { api, CURRENT_WEEK, WEEK_PATH, WEEK_RESTORE_PATH } from "@/api/client";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";
import { useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";

import { CHECK_NAMES, PLANNING_MESSAGES } from "./messages/week";

/**
 * Restore the previous version of this week.
 *
 * @param props - What the restore replaces.
 * @param props.replaces - The version shown as the plan, named so a restore sent twice is
 * made once.
 * @param props.onRestored - Called once a version is restored, so the strip stops showing
 * what the coach's last replanning changed.
 * @returns The button and what came of it.
 */
export function RestorePrevious({
  replaces,
  onRestored,
}: {
  readonly replaces: number;
  readonly onRestored: () => void;
}) {
  const messages = useMessages(PLANNING_MESSAGES);
  const checkNames = useMessages(CHECK_NAMES);
  const { formatDay } = useFormat();
  const queryClient = useQueryClient();
  const restore = api.useMutation("post", WEEK_RESTORE_PATH, {
    onSuccess: tellRestored,
    onSettled: readWeekAgain,
  });

  /**
   * Tell the strip once a version is restored.
   *
   * @param answer - What the restore answered.
   * @param answer.refused - The rules the version breaks, `null` when it was restored.
   */
  function tellRestored(answer: { readonly refused: unknown }): void {
    if (answer.refused === null) {
      onRestored();
    }
  }

  /** Read the week again, refused too: a refusal may come from a week changed meanwhile. */
  function readWeekAgain(): void {
    void queryClient.invalidateQueries({ queryKey: ["get", WEEK_PATH] });
  }
  const answer = restore.data;
  const refused = answer?.refused ?? null;
  const hasRestored = answer !== undefined && refused === null;
  const isAwaitingNewVersion = hasRestored && restore.variables.body.replaces === replaces;
  return (
    <div className="flex flex-wrap items-center gap-2">
      {hasRestored && (
        <span className="text-xs text-moderate-ink">
          {messages.restored(answer.restored_version)}
        </span>
      )}
      {refused !== null && (
        <span role="alert" className="text-xs text-maximal-ink">
          {messages.restoreRefused(
            refused.violations
              .map((finding) =>
                messages.ruleBroken(
                  checkNames[finding.check],
                  finding.subject ?? null,
                  finding.day === null ? null : formatDay(finding.day),
                ),
              )
              .join("; "),
          )}
        </span>
      )}
      {restore.isError && <ProblemMessage error={restore.error} />}
      <Button
        variant="outline"
        size="sm"
        disabled={restore.isPending || isAwaitingNewVersion}
        onClick={() => {
          restore.mutate({ params: { path: { week: CURRENT_WEEK } }, body: { replaces } });
        }}
      >
        {messages.restorePrevious}
      </Button>
    </div>
  );
}
