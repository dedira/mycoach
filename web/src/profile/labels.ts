/**
 * The athlete's words for the values of the profile the API names by key, in each
 * language of the app.
 */
import type { components } from "@/api/schema";
import { catalogue } from "@/i18n/catalogue";
import { useMessages } from "@/i18n/LanguageProvider";

type ProfileValue = components["schemas"]["ProfileValue"];
type CommitmentKind = components["schemas"]["CommitmentKind"];
type Intensity = components["schemas"]["Intensity"];
type Slot = components["schemas"]["Slot"];
type HillAccess = components["schemas"]["HillAccess"];
type PoolLength = components["schemas"]["PoolLength"];
type CoefficientSet = components["schemas"]["CoefficientSet"];
type RacePriority = components["schemas"]["RacePriority"];
type SportRole = components["schemas"]["SportRole"];
type SportLevel = components["schemas"]["SportLevel"];
type BodyArea = components["schemas"]["BodyArea"];
type HealthStatus = components["schemas"]["HealthStatus"];
type AnswerLength = components["schemas"]["AnswerLength"];
type RationaleMode = components["schemas"]["RationaleMode"];
type ZoneName = components["schemas"]["ZoneName"];
type ZoneSystem = components["schemas"]["ZoneSystem"];

/** The name of each value of the profile, in one language. */
export type ValueNames = Readonly<Record<ProfileValue, string>>;

/** The name of each body area, in one language. */
export type BodyAreaNames = Readonly<Record<BodyArea, string>>;

/** The name of each value of the profile, said when it is missing, in each language. */
export const VALUE_NAMES = catalogue<ValueNames>(
  {
    weight: "Weight",
    weight_set_on: "Date of the weight",
    tested_on: "Date of the tests",
    max_heart_rate: "Maximal heart rate",
    resting_heart_rate: "Resting heart rate",
    lactate_threshold_heart_rate: "Lactate threshold heart rate",
    threshold_power: "Threshold power (FTP)",
    maximal_aerobic_speed: "Maximal aerobic speed (VMA)",
    threshold_power_tested_on: "Date of the threshold power test",
    maximal_aerobic_speed_tested_on: "Date of the maximal aerobic speed test",
    sports: "Sports and their roles",
    running_volume: "Usual running volume",
    races: "Target races",
    constraints: "Constraints and availability",
    health: "Body areas at risk",
    interaction: "Answer length and reasons",
  },
  {
    weight: "Poids",
    weight_set_on: "Date de la pesée",
    tested_on: "Date des tests",
    max_heart_rate: "Fréquence cardiaque maximale",
    resting_heart_rate: "Fréquence cardiaque de repos",
    lactate_threshold_heart_rate: "Fréquence cardiaque au seuil lactique",
    threshold_power: "Puissance au seuil (FTP)",
    maximal_aerobic_speed: "Vitesse maximale aérobie (VMA)",
    threshold_power_tested_on: "Date du test de puissance au seuil",
    maximal_aerobic_speed_tested_on: "Date du test de vitesse maximale aérobie",
    sports: "Sports et leurs rôles",
    running_volume: "Volume de course habituel",
    races: "Courses objectifs",
    constraints: "Contraintes et disponibilités",
    health: "Zones corporelles à risque",
    interaction: "Longueur des réponses et explications",
  },
);

/** The name of each kind of commitment, in each language. */
export const COMMITMENT_KIND_NAMES = catalogue<Readonly<Record<CommitmentKind, string>>>(
  { practice: "practice", match: "match", other: "commitment" },
  { practice: "entraînement", match: "match", other: "engagement" },
);

/** The name of each intensity a commitment may have, in each language. */
export const INTENSITY_NAMES = catalogue<Readonly<Record<Intensity, string>>>(
  { easy: "easy", moderate: "moderate", high: "high", maximal: "maximal" },
  { easy: "facile", moderate: "modérée", high: "élevée", maximal: "maximale" },
);

/** The name of each part of the day the athlete is available in, in each language. */
export const SLOT_NAMES = catalogue<Readonly<Record<Slot, string>>>(
  { morning: "morning", midday: "midday", afternoon: "afternoon", evening: "evening" },
  { morning: "matin", midday: "midi", afternoon: "après-midi", evening: "soir" },
);

/** How often each kind of hill access lets the athlete climb, in each language. */
export const HILL_ACCESS_NAMES = catalogue<Readonly<Record<HillAccess, string>>>(
  { daily: "any day", weekend: "at the weekend", none: "none" },
  { daily: "tous les jours", weekend: "le week-end", none: "aucun" },
);

/** How each pool length is written, in the order offered, the same in every language. */
export const POOL_LENGTH_NAMES: Readonly<Record<PoolLength, string>> = {
  "25": "25 m",
  "50": "50 m",
};

/** The name of each coefficient set of the heart rate impulse, in each language. */
export const COEFFICIENT_SET_NAMES = catalogue<Readonly<Record<CoefficientSet, string>>>(
  { male: "male", female: "female" },
  { male: "homme", female: "femme" },
);

/** The priorities a race may have, the season's peaks first. */
export const RACE_PRIORITIES: readonly RacePriority[] = ["A", "B", "C"];

/** The athlete's words for each role a sport may have in the season, in each language. */
export const SPORT_ROLE_NAMES = catalogue<Readonly<Record<SportRole, string>>>(
  {
    goal: "goal sport",
    cross_training: "cross-training",
    fixed_commitment: "fixed commitment",
    social: "social",
    not_practised: "not practised",
  },
  {
    goal: "sport objectif",
    cross_training: "entraînement croisé",
    fixed_commitment: "engagement fixe",
    social: "pratique conviviale",
    not_practised: "non pratiqué",
  },
);

/** The athlete's words for each level in a goal sport, in each language. */
export const SPORT_LEVEL_NAMES = catalogue<Readonly<Record<SportLevel, string>>>(
  { beginner: "beginner", intermediate: "intermediate", advanced: "advanced" },
  { beginner: "débutant", intermediate: "intermédiaire", advanced: "confirmé" },
);

/** The role whose sport is given a level: what the season aims at. */
export const GOAL_ROLE: SportRole = "goal";

/**
 * The name of each body area the athlete may record as at risk, in the order offered, in
 * each language.
 */
export const BODY_AREA_NAMES = catalogue<BodyAreaNames>(
  {
    foot: "Foot",
    ankle: "Ankle",
    achilles_tendon: "Achilles tendon",
    calf: "Calf",
    shin: "Shin",
    knee: "Knee",
    hamstring: "Hamstring",
    quadriceps: "Quadriceps",
    hip: "Hip",
    lower_back: "Lower back",
    shoulder: "Shoulder",
    elbow: "Elbow",
    wrist: "Wrist",
    neck: "Neck",
  },
  {
    foot: "Pied",
    ankle: "Cheville",
    achilles_tendon: "Tendon d'Achille",
    calf: "Mollet",
    shin: "Tibia",
    knee: "Genou",
    hamstring: "Ischio-jambiers",
    quadriceps: "Quadriceps",
    hip: "Hanche",
    lower_back: "Bas du dos",
    shoulder: "Épaule",
    elbow: "Coude",
    wrist: "Poignet",
    neck: "Cou",
  },
);

/**
 * Read the names of the body areas in the language of the app.
 *
 * @returns The name of each body area.
 */
export function useBodyAreaNames(): BodyAreaNames {
  return useMessages(BODY_AREA_NAMES);
}

/** The athlete's words for how a body area at risk is now, in each language. */
export const HEALTH_STATUS_NAMES = catalogue<Readonly<Record<HealthStatus, string>>>(
  { fine: "fine", to_watch: "to watch", painful: "painful" },
  { fine: "bien", to_watch: "à surveiller", painful: "douloureuse" },
);

/** The athlete's words for each length of the coach's text, in each language. */
export const ANSWER_LENGTH_NAMES = catalogue<Readonly<Record<AnswerLength, string>>>(
  { short: "short", detailed: "detailed" },
  { short: "courte", detailed: "détaillée" },
);

/** The athlete's words for when the coach gives its reasons at length, in each language. */
export const RATIONALE_NAMES = catalogue<Readonly<Record<RationaleMode, string>>>(
  { always: "always given", on_demand: "on demand" },
  { always: "toujours données", on_demand: "sur demande" },
);

/** The name of each training zone, in each language. */
export const ZONE_NAMES = catalogue<Readonly<Record<ZoneName, string>>>(
  {
    recovery: "Recovery",
    endurance: "Endurance",
    tempo: "Tempo",
    threshold: "Threshold",
    vo2max: "VO2max",
    anaerobic: "Anaerobic",
    sprint: "Sprint",
  },
  {
    recovery: "Récupération",
    endurance: "Endurance",
    tempo: "Tempo",
    threshold: "Seuil",
    vo2max: "VO2max",
    anaerobic: "Anaérobie",
    sprint: "Sprint",
  },
);

/** The name of each system of ranges, said when its references are missing, in each language. */
export const ZONE_SYSTEM_NAMES = catalogue<Readonly<Record<ZoneSystem, string>>>(
  {
    running_heart_rate: "Running heart rate ranges",
    cycling_heart_rate: "Cycling heart rate ranges",
    speed: "Speed and pace ranges",
    power: "Power ranges",
  },
  {
    running_heart_rate: "Les plages de fréquence cardiaque en course",
    cycling_heart_rate: "Les plages de fréquence cardiaque à vélo",
    speed: "Les plages de vitesse et d'allure",
    power: "Les plages de puissance",
  },
);
