/**
 * The daily view's words for the current week: the strip, its goal and its days, and the
 * buttons that plan next week, replan this one and restore its previous version.
 */
import type { components } from "@/api/schema";
import { catalogue } from "@/i18n/catalogue";

type PlanAuthor = components["schemas"]["PlanAuthor"];
type EnergySystem = components["schemas"]["WeekGoal"]["energy_system"];

/** Who made a version, as the strip says it, in each language. */
export const AUTHOR_NAMES = catalogue<Readonly<Record<PlanAuthor, string>>>(
  { coach: "the coach", athlete: "you" },
  { coach: "le coach", athlete: "vous" },
);

/** The athlete's word for each energy system a week can be built around, in each language. */
export const ENERGY_SYSTEM_NAMES = catalogue<Readonly<Record<EnergySystem, string>>>(
  {
    aerobic: "Aerobic",
    anaerobic_lactic: "Anaerobic lactic",
    anaerobic_alactic: "Anaerobic alactic",
  },
  {
    aerobic: "Aérobie",
    anaerobic_lactic: "Anaérobie lactique",
    anaerobic_alactic: "Anaérobie alactique",
  },
);

/** The texts of the strip of the week, in each language. */
export const WEEK_MESSAGES = catalogue(
  {
    thisWeek: "This week",
    /**
     * @param day - The day, written.
     * @returns The text.
     */
    thisWeekFrom: (day: string) => `This week, from ${day}`,
    loading: "Loading the week.",
    /**
     * @param version - The version.
     * @param author - Who made the version, named.
     * @returns The text.
     */
    version: (version: number, author: string) => `Version ${String(version)}, by ${author}`,
    passes: "Passes every rule",
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    breaks: (count: number) => `Breaks ${String(count)} rule${count === 1 ? "" : "s"}`,
    noGoal: "No goal for this week: its plan was made before the coach stated one.",
    general: "General",
    /**
     * @param sport - The sport, named.
     * @returns The text.
     */
    sportOnly: (sport: string) => `${sport} only`,
    goal: "Goal of the week",
    noDayChanged: "No day changed.",
    /**
     * @param changed - The days changed, written.
     * @returns The text.
     */
    changedDays: (changed: string) => `Changed: ${changed}.`,
    changed: "Changed",
    today: "Today",
    fixed: "fixed",
    noPlan: "No plan for this week yet.",
  },
  {
    thisWeek: "Cette semaine",
    /**
     * @param day - The day, written.
     * @returns The text.
     */
    thisWeekFrom: (day: string) => `Cette semaine, à partir du ${day}`,
    loading: "Chargement de la semaine.",
    /**
     * @param version - The version.
     * @param author - Who made the version, named.
     * @returns The text.
     */
    version: (version: number, author: string) => `Version ${String(version)}, par ${author}`,
    passes: "Respecte toutes les règles",
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    breaks: (count: number) => `Enfreint ${String(count)} règle${count > 1 ? "s" : ""}`,
    noGoal:
      "Pas d'objectif pour cette semaine : son plan a été fait avant que le coach en fixe un.",
    general: "Général",
    /**
     * @param sport - The sport, named.
     * @returns The text.
     */
    sportOnly: (sport: string) => `${sport} uniquement`,
    goal: "Objectif de la semaine",
    noDayChanged: "Aucun jour modifié.",
    /**
     * @param changed - The days changed, written.
     * @returns The text.
     */
    changedDays: (changed: string) => `Modifiés : ${changed}.`,
    changed: "Modifié",
    today: "Aujourd'hui",
    fixed: "fixe",
    noPlan: "Pas encore de plan pour cette semaine.",
  },
);

/** The texts of the buttons that plan, replan and restore a week, in each language. */
export const PLANNING_MESSAGES = catalogue(
  {
    planning: "The coach is planning next week.",
    planned: "Next week is planned.",
    notPlanned:
      "The coach proposed a week that breaks the rules or your inputs changed meanwhile: nothing was stored. Ask again.",
    planNextWeek: "Plan next week",
    replanningByItself: "Your change departs from the plan: the coach is replanning this week.",
    replanning: "The coach is replanning this week.",
    replanned: "This week is replanned.",
    notReplanned:
      "The coach found no version within the rules, or your inputs changed meanwhile: the week stays as it was. Ask again.",
    replanThisWeek: "Replan this week",
    /**
     * @param version - The version.
     * @returns The text.
     */
    restored: (version: number) => `Version ${String(version)} is the plan again.`,
    /**
     * @param reasons - The rules broken, in the API's words.
     * @returns The text.
     */
    restoreRefused: (reasons: string) =>
      `The previous version breaks a rule now, so it stays aside: ${reasons}.`,
    restorePrevious: "Restore previous version",
  },
  {
    planning: "Le coach prépare la semaine prochaine.",
    planned: "La semaine prochaine est planifiée.",
    notPlanned:
      "Le coach a proposé une semaine qui enfreint les règles, ou vos données ont changé entre-temps : rien n'a été enregistré. Redemandez.",
    planNextWeek: "Planifier la semaine prochaine",
    replanningByItself: "Votre changement s'écarte du plan : le coach replanifie cette semaine.",
    replanning: "Le coach replanifie cette semaine.",
    replanned: "Cette semaine est replanifiée.",
    notReplanned:
      "Le coach n'a trouvé aucune version conforme aux règles, ou vos données ont changé entre-temps : la semaine reste telle quelle. Redemandez.",
    replanThisWeek: "Replanifier cette semaine",
    /**
     * @param version - The version.
     * @returns The text.
     */
    restored: (version: number) => `La version ${String(version)} est de nouveau le plan.`,
    /**
     * @param reasons - The rules broken, in the API's words.
     * @returns The text.
     */
    restoreRefused: (reasons: string) =>
      `La version précédente enfreint désormais une règle, elle reste donc de côté : ${reasons}.`,
    restorePrevious: "Restaurer la version précédente",
  },
);
