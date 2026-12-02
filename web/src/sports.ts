/**
 * The athlete's words for sports: the sports the coach names, and the sport keys of
 * recorded activities, which the activity platform names in its own words.
 */
import type { components } from "./api/schema";

type Sport = components["schemas"]["Sport"];

/** The athlete's word for each sport the coach names. */
export const SPORT_NAMES: Readonly<Record<Sport, string>> = {
  running: "Running",
  trail_running: "Trail running",
  hiking: "Hiking",
  road_cycling: "Road cycling",
  mountain_biking: "Mountain biking",
  indoor_cycling: "Indoor cycling",
  swimming: "Swimming",
  water_polo: "Water-polo",
  strength: "Strength",
  other: "Other sport",
};

/** Joins the words of a sport key of the activity platform. */
const KEY_SEPARATOR = "_";

/**
 * Name a sport key: in the athlete's words when the coach names that sport, else the
 * platform's key with its words apart, such as "open water swimming".
 *
 * @param key - The sport key.
 * @returns The name.
 */
export function sportName(key: string): string {
  const isCoachSport = Object.hasOwn(SPORT_NAMES, key);
  return isCoachSport ? SPORT_NAMES[key as Sport] : key.split(KEY_SEPARATOR).join(" ");
}
