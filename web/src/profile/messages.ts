/**
 * The app's own texts of the profile page, in each language: the sections as they are
 * read, the training zones, and the forms that edit them.
 */
import { catalogue } from "@/i18n/catalogue";

/** The words every form of the profile shares, in each language. */
export const FORM_MESSAGES = catalogue(
  {
    edit: "Edit",
    /**
     * @param title - The title.
     * @returns The text.
     */
    editSection: (title: string) => `Edit ${title}`,
    save: "Save",
    cancel: "Cancel",
    remove: "Remove",
    /**
     * @param title - The title.
     * @returns The text.
     */
    removeItem: (title: string) => `Remove ${title}`,
    notSaid: "not said",
    name: "Name",
    sport: "Sport",
    date: "Date",
  },
  {
    edit: "Modifier",
    /**
     * @param title - The title.
     * @returns The text.
     */
    editSection: (title: string) => `Modifier ${title}`,
    save: "Enregistrer",
    cancel: "Annuler",
    remove: "Supprimer",
    /**
     * @param title - The title.
     * @returns The text.
     */
    removeItem: (title: string) => `Supprimer ${title}`,
    notSaid: "non renseigné",
    name: "Nom",
    sport: "Sport",
    date: "Date",
  },
);

/** The texts of the sections as they are read, in each language. */
export const SECTION_MESSAGES = catalogue(
  {
    /**
     * @param day - The day.
     * @returns The text.
     */
    testedOn: (day: string) => `, tested ${day}`,
    /**
     * @param file - The file.
     * @returns The text.
     */
    unreadableFile: (file: string) => `Could not read ${file}: check the file.`,
    /**
     * @param value - The value.
     * @returns The text.
     */
    missingValue: (value: string) => `${value}: missing.`,
    /**
     * @param value - The value.
     * @returns The text.
     */
    unreadableValue: (value: string) => `${value}: not readable, check how it is written.`,
    weight: "Weight",
    weightSetOn: "Set on",
    /**
     * @param role - The role.
     * @returns The text.
     */
    sportRole: (role: string) => `: ${role}`,
    usualRunningVolume: "Usual running volume",
    /**
     * @param perWeek - The per week.
     * @returns The text.
     */
    runningVolume: (perWeek: string) => `${perWeek} a week, computed from the recorded runs`,
    maxHeartRate: "Maximal heart rate",
    restingHeartRate: "Resting heart rate",
    lactateThresholdHeartRate: "Lactate threshold heart rate",
    coefficients: "Heart rate impulse coefficients",
    /**
     * @param set - The set.
     * @returns The text.
     */
    coefficientSet: (set: string) => `${set} set`,
    thresholdPower: "Threshold power (FTP)",
    maximalAerobicSpeed: "Maximal aerobic speed (VMA)",
    /**
     * @param priority - The priority.
     * @param sport - The sport.
     * @param day - The day.
     * @returns The text.
     */
    race: (priority: string, sport: string, day: string) => `, ${priority} race: ${sport}, ${day}`,
    /**
     * @param clock - The clock.
     * @returns The text.
     */
    at: (clock: string) => ` at ${clock}`,
    /**
     * @param metres - The metres.
     * @returns The text.
     */
    climb: (metres: string) => `, ${metres} m of climbing`,
    noARace: "No A race: the season has no phases until one is added.",
    /**
     * @param name - The name.
     * @param sport - The sport.
     * @param kind - The kind.
     * @param weekdays - The weekdays.
     * @returns The text.
     */
    weeklyCommitment: (name: string, sport: string, kind: string, weekdays: string) =>
      `${name}: ${sport} ${kind}, every ${weekdays}`,
    /**
     * @param name - The name.
     * @param sport - The sport.
     * @param kind - The kind.
     * @param day - The day.
     * @returns The text.
     */
    datedCommitment: (name: string, sport: string, kind: string, day: string) =>
      `${name}: ${sport} ${kind}, ${day}`,
    /**
     * @param days - The days.
     * @returns The text.
     */
    skippedOn: (days: readonly string[]) => `, skipped on ${days.join(", ")}`,
    commitments: "Commitments",
    none: "None.",
    availability: "Availability",
    facilitiesAndPreferences: "Facilities and preferences",
    indoorTrainer: "Indoor trainer",
    treadmill: "Treadmill",
    pool: "Pool",
    hills: "Hills",
    climbPerHillSession: "Climb per hill session",
    longRunOn: "Long run on",
    restOn: "Rest on",
    yes: "Yes",
    no: "No",
    /**
     * @param history - The history.
     * @param status - The status.
     * @returns The text.
     */
    healthArea: (history: string, status: string) => `: ${history}, now ${status}`,
    /**
     * @param day - The day.
     * @returns The text.
     */
    lastEpisode: (day: string) => `, last episode ${day}`,
    answerLength: "Answer length",
    reasons: "Reasons",
  },
  {
    /**
     * @param day - The day.
     * @returns The text.
     */
    testedOn: (day: string) => `, mesurée le ${day}`,
    /**
     * @param file - The file.
     * @returns The text.
     */
    unreadableFile: (file: string) => `Impossible de lire ${file} : vérifiez le fichier.`,
    /**
     * @param value - The value.
     * @returns The text.
     */
    missingValue: (value: string) => `${value} : à renseigner.`,
    /**
     * @param value - The value.
     * @returns The text.
     */
    unreadableValue: (value: string) => `${value} : illisible, vérifiez sa saisie.`,
    weight: "Poids",
    weightSetOn: "Pesée le",
    /**
     * @param role - The role.
     * @returns The text.
     */
    sportRole: (role: string) => ` : ${role}`,
    usualRunningVolume: "Volume de course habituel",
    /**
     * @param perWeek - The per week.
     * @returns The text.
     */
    runningVolume: (perWeek: string) =>
      `${perWeek} par semaine, calculés à partir des sorties enregistrées`,
    maxHeartRate: "Fréquence cardiaque maximale",
    restingHeartRate: "Fréquence cardiaque de repos",
    lactateThresholdHeartRate: "Fréquence cardiaque au seuil lactique",
    coefficients: "Coefficients de la charge cardiaque (TRIMP)",
    /**
     * @param set - The set.
     * @returns The text.
     */
    coefficientSet: (set: string) => `coefficients ${set}`,
    thresholdPower: "Puissance au seuil (FTP)",
    maximalAerobicSpeed: "Vitesse maximale aérobie (VMA)",
    /**
     * @param priority - The priority.
     * @param sport - The sport.
     * @param day - The day.
     * @returns The text.
     */
    race: (priority: string, sport: string, day: string) =>
      `, course ${priority} : ${sport}, ${day}`,
    /**
     * @param clock - The clock.
     * @returns The text.
     */
    at: (clock: string) => ` à ${clock}`,
    /**
     * @param metres - The metres.
     * @returns The text.
     */
    climb: (metres: string) => `, ${metres} m de dénivelé positif`,
    noARace: "Aucune course A : la saison n'a pas de phases tant qu'aucune n'est ajoutée.",
    /**
     * @param name - The name.
     * @param sport - The sport.
     * @param kind - The kind.
     * @param weekdays - The weekdays.
     * @returns The text.
     */
    weeklyCommitment: (name: string, sport: string, kind: string, weekdays: string) =>
      `${name} : ${kind} de ${sport}, chaque ${weekdays}`,
    /**
     * @param name - The name.
     * @param sport - The sport.
     * @param kind - The kind.
     * @param day - The day.
     * @returns The text.
     */
    datedCommitment: (name: string, sport: string, kind: string, day: string) =>
      `${name} : ${kind} de ${sport}, ${day}`,
    /**
     * @param days - The days.
     * @returns The text.
     */
    skippedOn: (days: readonly string[]) => `, sauf le ${days.join(", le ")}`,
    commitments: "Engagements",
    none: "Aucun.",
    availability: "Disponibilités",
    facilitiesAndPreferences: "Équipements et préférences",
    indoorTrainer: "Home trainer",
    treadmill: "Tapis de course",
    pool: "Piscine",
    hills: "Côtes",
    climbPerHillSession: "Dénivelé par séance de côtes",
    longRunOn: "Sortie longue le",
    restOn: "Repos le",
    yes: "Oui",
    no: "Non",
    /**
     * @param history - The history.
     * @param status - The status.
     * @returns The text.
     */
    healthArea: (history: string, status: string) => ` : ${history}, actuellement ${status}`,
    /**
     * @param day - The day.
     * @returns The text.
     */
    lastEpisode: (day: string) => `, dernier épisode le ${day}`,
    answerLength: "Longueur des réponses",
    reasons: "Explications",
  },
);

/** The texts of the training zones table, in each language. */
export const ZONE_MESSAGES = catalogue(
  {
    table: "Training zones",
    zone: "Zone",
    runningHeartRate: "Heart rate, running",
    cyclingHeartRate: "Heart rate, cycling",
    speed: "Speed",
    pace: "Pace",
    power: "Power",
    noRange: "none",
    missing: "missing",
    /**
     * @param low - The low.
     * @param unit - The unit.
     * @returns The text.
     */
    above: (low: string, unit: string) => `above ${low} ${unit}`,
    /**
     * @param high - The high.
     * @param unit - The unit.
     * @returns The text.
     */
    upTo: (high: string, unit: string) => `up to ${high} ${unit}`,
    /**
     * @param low - The low.
     * @param high - The high.
     * @param unit - The unit.
     * @returns The text.
     */
    between: (low: string, high: string, unit: string) => `${low} to ${high} ${unit}`,
    /**
     * @param pace - The pace.
     * @returns The text.
     */
    fasterThan: (pace: string) => `faster than ${pace} /km`,
    /**
     * @param pace - The pace.
     * @returns The text.
     */
    slowerThan: (pace: string) => `slower than ${pace} /km`,
    /**
     * @param fastest - The fastest.
     * @param slowest - The slowest.
     * @returns The text.
     */
    paceBetween: (fastest: string, slowest: string) => `${fastest} to ${slowest} /km`,
    /**
     * @param system - The system.
     * @returns The text.
     */
    systemNeeds: (system: string) => `${system} need: `,
  },
  {
    table: "Zones d'entraînement",
    zone: "Zone",
    runningHeartRate: "Fréquence cardiaque, course",
    cyclingHeartRate: "Fréquence cardiaque, vélo",
    speed: "Vitesse",
    pace: "Allure",
    power: "Puissance",
    noRange: "aucune",
    missing: "à renseigner",
    /**
     * @param low - The low.
     * @param unit - The unit.
     * @returns The text.
     */
    above: (low: string, unit: string) => `au-dessus de ${low} ${unit}`,
    /**
     * @param high - The high.
     * @param unit - The unit.
     * @returns The text.
     */
    upTo: (high: string, unit: string) => `jusqu'à ${high} ${unit}`,
    /**
     * @param low - The low.
     * @param high - The high.
     * @param unit - The unit.
     * @returns The text.
     */
    between: (low: string, high: string, unit: string) => `${low} à ${high} ${unit}`,
    /**
     * @param pace - The pace.
     * @returns The text.
     */
    fasterThan: (pace: string) => `plus rapide que ${pace} /km`,
    /**
     * @param pace - The pace.
     * @returns The text.
     */
    slowerThan: (pace: string) => `plus lente que ${pace} /km`,
    /**
     * @param fastest - The fastest.
     * @param slowest - The slowest.
     * @returns The text.
     */
    paceBetween: (fastest: string, slowest: string) => `${fastest} à ${slowest} /km`,
    /**
     * @param system - The system.
     * @returns The text.
     */
    systemNeeds: (system: string) => `${system} demandent : `,
  },
);

/** The texts of the Morphology form, in each language. */
export const MORPHOLOGY_FORM_MESSAGES = catalogue(
  { form: "Morphology", weight: "Weight (kg)" },
  { form: "Morphologie", weight: "Poids (kg)" },
);

/** The texts of the Profile form, the role and level of each sport, in each language. */
export const SPORTS_FORM_MESSAGES = catalogue(
  {
    form: "Profile",
    /**
     * @param sport - The sport.
     * @returns The text.
     */
    roleOf: (sport: string) => `Role of ${sport}`,
    /**
     * @param sport - The sport.
     * @returns The text.
     */
    levelIn: (sport: string) => `Level in ${sport}`,
    levelNotSaid: "level not said",
    goalWithoutLevel: "Each goal sport needs a level.",
  },
  {
    form: "Profil",
    /**
     * @param sport - The sport.
     * @returns The text.
     */
    roleOf: (sport: string) => `Rôle : ${sport}`,
    /**
     * @param sport - The sport.
     * @returns The text.
     */
    levelIn: (sport: string) => `Niveau : ${sport}`,
    levelNotSaid: "niveau non renseigné",
    goalWithoutLevel: "Chaque sport objectif a besoin d'un niveau.",
  },
);

/** The texts of the Performance form, in each language. */
export const PERFORMANCE_FORM_MESSAGES = catalogue(
  {
    form: "Performance",
    thresholdPower: "Threshold power",
    maximalAerobicSpeed: "Maximal aerobic speed",
    /**
     * @param reference - The reference.
     * @returns The text.
     */
    testedOn: (reference: string) => `${reference} tested on`,
    noSet: "none",
    heartRatesTogether:
      "The maximal and resting heart rates and the coefficient set are saved together, and a lactate threshold needs them.",
  },
  {
    form: "Performances",
    thresholdPower: "Puissance au seuil",
    maximalAerobicSpeed: "Vitesse maximale aérobie",
    /**
     * @param reference - The reference.
     * @returns The text.
     */
    testedOn: (reference: string) => `${reference}, date du test`,
    noSet: "aucun",
    heartRatesTogether:
      "Les fréquences cardiaques maximale et de repos et le jeu de coefficients s'enregistrent ensemble, et un seuil lactique en a besoin.",
  },
);

/** The texts of the Goals form, in each language. */
export const GOALS_FORM_MESSAGES = catalogue(
  {
    form: "Goals",
    /**
     * @param index - The index.
     * @returns The text.
     */
    race: (index: number) => `Race ${String(index)}`,
    start: "Start",
    distance: "Distance (km)",
    climb: "Climb (m)",
    priority: "Priority",
    addRace: "Add a race",
    raceIncomplete:
      "Each race needs a name, a date and a distance above zero; the climb is a whole number of metres.",
  },
  {
    form: "Objectifs",
    /**
     * @param index - The index.
     * @returns The text.
     */
    race: (index: number) => `Course ${String(index)}`,
    start: "Départ",
    distance: "Distance (km)",
    climb: "Dénivelé positif (m)",
    priority: "Priorité",
    addRace: "Ajouter une course",
    raceIncomplete:
      "Chaque course a besoin d'un nom, d'une date et d'une distance supérieure à zéro ; le dénivelé est un nombre entier de mètres.",
  },
);

/** The texts of the Constraints and availability form, in each language. */
export const CONSTRAINTS_FORM_MESSAGES = catalogue(
  {
    form: "Constraints and availability",
    weeklyCommitments: "Weekly commitments",
    /**
     * @param index - The index.
     * @returns The text.
     */
    weeklyCommitment: (index: number) => `Weekly commitment ${String(index)}`,
    days: "Days",
    /**
     * @param index - The index.
     * @returns The text.
     */
    skippedDate: (index: number) => `Skipped date ${String(index)}`,
    /**
     * @param index - The index.
     * @returns The text.
     */
    removeSkippedDate: (index: number) => `Remove skipped date ${String(index)}`,
    addSkippedDate: "Add a skipped date",
    addWeeklyCommitment: "Add a weekly commitment",
    datedCommitments: "Dated commitments",
    /**
     * @param index - The index.
     * @returns The text.
     */
    datedCommitment: (index: number) => `Dated commitment ${String(index)}`,
    addDatedCommitment: "Add a dated commitment",
    kind: "Kind",
    start: "Start",
    duration: "Duration (min)",
    intensity: "Intensity",
    yes: "yes",
    no: "no",
    poolDays: "Pool days",
    poolLength: "Pool length",
    climbPerHillSession: "Climb per hill session (m)",
    commitmentIncomplete:
      "Each commitment needs a name and a duration above zero when one is given; a weekly one needs a weekday and a date for each day skipped, a dated one its date.",
    notACount: "Available minutes and climb per session are whole numbers of zero or more.",
    timeWithoutParts:
      "A day with minutes above zero needs a part of the day, and a day with zero minutes none.",
    skippedOffItsDays:
      "Each date a weekly commitment is skipped falls on one of its weekdays, and is listed once.",
    longRunAndRest: "A day cannot be both a long-run day and a rest day.",
  },
  {
    form: "Contraintes et disponibilités",
    weeklyCommitments: "Engagements hebdomadaires",
    /**
     * @param index - The index.
     * @returns The text.
     */
    weeklyCommitment: (index: number) => `Engagement hebdomadaire ${String(index)}`,
    days: "Jours",
    /**
     * @param index - The index.
     * @returns The text.
     */
    skippedDate: (index: number) => `Date annulée ${String(index)}`,
    /**
     * @param index - The index.
     * @returns The text.
     */
    removeSkippedDate: (index: number) => `Supprimer la date annulée ${String(index)}`,
    addSkippedDate: "Ajouter une date annulée",
    addWeeklyCommitment: "Ajouter un engagement hebdomadaire",
    datedCommitments: "Engagements ponctuels",
    /**
     * @param index - The index.
     * @returns The text.
     */
    datedCommitment: (index: number) => `Engagement ponctuel ${String(index)}`,
    addDatedCommitment: "Ajouter un engagement ponctuel",
    kind: "Type",
    start: "Début",
    duration: "Durée (min)",
    intensity: "Intensité",
    yes: "oui",
    no: "non",
    poolDays: "Jours de piscine",
    poolLength: "Longueur du bassin",
    climbPerHillSession: "Dénivelé par séance de côtes (m)",
    commitmentIncomplete:
      "Chaque engagement a besoin d'un nom et, si elle est donnée, d'une durée supérieure à zéro ; un engagement hebdomadaire a besoin d'un jour de la semaine et d'une date pour chaque séance annulée, un engagement ponctuel de sa date.",
    notACount:
      "Les minutes disponibles et le dénivelé par séance sont des nombres entiers supérieurs ou égaux à zéro.",
    timeWithoutParts:
      "Un jour avec des minutes au-dessus de zéro a besoin d'un moment de la journée, et un jour à zéro minute d'aucun.",
    skippedOffItsDays:
      "Chaque date annulée d'un engagement hebdomadaire tombe l'un de ses jours de la semaine, et n'apparaît qu'une fois.",
    longRunAndRest:
      "Un jour ne peut pas être à la fois un jour de sortie longue et un jour de repos.",
  },
);

/** The texts of the Health form, in each language. */
export const HEALTH_FORM_MESSAGES = catalogue(
  {
    form: "Health",
    /**
     * @param index - The index.
     * @returns The text.
     */
    bodyArea: (index: number) => `Body area ${String(index)}`,
    area: "Area",
    history: "History",
    status: "Status",
    lastEpisode: "Last episode",
    addBodyArea: "Add a body area",
    areaWithoutHistory: "Each body area needs its history.",
    areaTwice: "Each body area is listed once.",
  },
  {
    form: "Santé",
    /**
     * @param index - The index.
     * @returns The text.
     */
    bodyArea: (index: number) => `Zone corporelle ${String(index)}`,
    area: "Zone",
    history: "Antécédents",
    status: "État",
    lastEpisode: "Dernier épisode",
    addBodyArea: "Ajouter une zone corporelle",
    areaWithoutHistory: "Chaque zone corporelle a besoin de ses antécédents.",
    areaTwice: "Chaque zone corporelle n'apparaît qu'une fois.",
  },
);

/** The texts of the Interaction preferences form, in each language. */
export const INTERACTION_FORM_MESSAGES = catalogue(
  {
    form: "Interaction preferences",
    bothNeeded: "Choose an answer length and when the reasons are given.",
  },
  {
    form: "Préférences d'échange",
    bothNeeded: "Choisissez une longueur de réponse et quand les explications sont données.",
  },
);
