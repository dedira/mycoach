/**
 * The athlete's words for sports: the sports the coach names, and the sport keys of
 * recorded activities, which the activity platform names in its own words.
 */
import type { components } from "./api/schema";
import { catalogue } from "./i18n/catalogue";
import { useMessages } from "./i18n/LanguageProvider";

type Sport = components["schemas"]["Sport"];

/** The name of each sport, in one language. */
export type SportNames = Readonly<Record<Sport, string>>;

/** Every sport the coach names, in the coach's order. */
export const SPORTS: readonly Sport[] = [
  "running",
  "trail_running",
  "hiking",
  "road_cycling",
  "mountain_biking",
  "indoor_cycling",
  "swimming",
  "water_polo",
  "strength",
  "other",
];

/** The athlete's word for each sport the coach names, in each language. */
export const SPORT_NAMES = catalogue<SportNames>(
  {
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
  },
  {
    running: "Course à pied",
    trail_running: "Trail",
    hiking: "Randonnée",
    road_cycling: "Vélo de route",
    mountain_biking: "VTT",
    indoor_cycling: "Home trainer",
    swimming: "Natation",
    water_polo: "Water-polo",
    strength: "Renforcement musculaire",
    other: "Autre sport",
  },
);

/** Joins the words of a sport key of the activity platform. */
const KEY_SEPARATOR = "_";

/**
 * Tell whether a value names a sport the coach names.
 *
 * @param value - The value, such as one chosen in a select.
 * @returns True for a sport.
 */
export function isSport(value: string): value is Sport {
  return (SPORTS as readonly string[]).includes(value);
}

/**
 * Read the names of the sports in the language of the app.
 *
 * @returns The name of each sport.
 */
export function useSportNames(): SportNames {
  return useMessages(SPORT_NAMES);
}

/**
 * Name a sport key: in the athlete's words when the coach names that sport, else the
 * platform's key with its words apart, such as "open water swimming".
 *
 * @param key - The sport key.
 * @param names - The name of each sport, in the language of the app.
 * @returns The name.
 */
export function sportName(key: string, names: SportNames): string {
  return isSport(key) ? names[key] : key.split(KEY_SEPARATOR).join(" ");
}
