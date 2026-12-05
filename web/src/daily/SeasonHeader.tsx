/**
 * Where today sits in the season, in the header of the daily view: the weeks left before
 * the next A race, or the days in its last week, or that it is race day, and the phase of
 * the season today is in, until when, except on race day. The phases are
 * counted by the API around the races; the app only writes them.
 */
import { api, SEASON_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ReadProblem } from "@/components/ReadProblem";
import { useFormat } from "@/format";
import { useMessages } from "@/i18n/LanguageProvider";

import { PHASE_NAMES, SEASON_MESSAGES } from "./messages/season";

/** A race ahead, as the API gives it. */
type RaceAhead = components["schemas"]["RaceAhead"];

/** The texts of the season's line, in one language. */
type SeasonMessages = (typeof SEASON_MESSAGES)["en"];

/**
 * Say how far the next race is.
 *
 * @param race - The next A race.
 * @param messages - The texts of the season's line, in the app's language.
 * @returns That it is race day, the days left in its last week, or the weeks left.
 */
function timeBefore(race: RaceAhead, messages: SeasonMessages): string {
  if (race.days_until === 0) {
    return messages.raceDay(race.name);
  }
  if (race.weeks_until < 1) {
    return messages.daysBefore(race.days_until, race.name);
  }
  return messages.weeksBefore(race.weeks_until, race.name);
}

/**
 * Show how far the next race is and the phase of the season.
 *
 * @returns The line of the header.
 */
export function SeasonHeader() {
  const { formatShortDay } = useFormat();
  const messages = useMessages(SEASON_MESSAGES);
  const phaseNames = useMessages(PHASE_NAMES);
  const season = api.useQuery("get", SEASON_PATH);
  const outline = season.data;
  const isRaceDay = outline?.next_race?.days_until === 0;
  return (
    <span className="flex items-center gap-2 text-xs text-muted-foreground">
      <ReadProblem read={season} />
      {outline !== undefined && (
        <span>
          {outline.next_race === null ? messages.noRace : timeBefore(outline.next_race, messages)}
        </span>
      )}
      {outline?.current != null && !isRaceDay && (
        <span>
          {messages.phaseUntil(
            phaseNames[outline.current.kind],
            formatShortDay(outline.current.end),
          )}
        </span>
      )}
    </span>
  );
}
