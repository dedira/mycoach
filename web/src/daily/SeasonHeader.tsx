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

/** A phase of the season, as the API names it. */
type PhaseKind = components["schemas"]["PhaseKind"];

/** A race ahead, as the API gives it. */
type RaceAhead = components["schemas"]["RaceAhead"];

/** How each phase of the season is written. */
const PHASE_LABELS: Record<PhaseKind, string> = {
  base: "Base",
  build: "Specific build",
  taper: "Taper",
  recovery: "Recovery",
  transition: "Transition",
};

/**
 * Say how far the next race is.
 *
 * @param race - The next A race.
 * @returns That it is race day, the days left in its last week, or the weeks left.
 */
function timeBefore(race: RaceAhead): string {
  if (race.days_until === 0) {
    return `Race day: ${race.name}`;
  }
  if (race.weeks_until < 1) {
    const days = race.days_until === 1 ? "1 day" : `${String(race.days_until)} days`;
    return `${days} before ${race.name}`;
  }
  const weeks = race.weeks_until === 1 ? "1 week" : `${String(race.weeks_until)} weeks`;
  return `${weeks} before ${race.name}`;
}

/**
 * Show how far the next race is and the phase of the season.
 *
 * @returns The line of the header.
 */
export function SeasonHeader() {
  const { formatShortDay } = useFormat();
  const season = api.useQuery("get", SEASON_PATH);
  const outline = season.data;
  const isRaceDay = outline?.next_race?.days_until === 0;
  return (
    <span className="flex items-center gap-2 text-xs text-muted-foreground">
      <ReadProblem read={season} />
      {outline !== undefined && (
        <span>
          {outline.next_race === null ? "No A race ahead" : timeBefore(outline.next_race)}
        </span>
      )}
      {outline?.current != null && !isRaceDay && (
        <span>
          {PHASE_LABELS[outline.current.kind]} until {formatShortDay(outline.current.end)}
        </span>
      )}
    </span>
  );
}
