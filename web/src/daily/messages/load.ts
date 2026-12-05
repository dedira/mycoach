/**
 * The daily view's words for the weekly load chart: its series, legend, table for screen
 * readers and the note on what it leaves out.
 */
import { catalogue } from "@/i18n/catalogue";

/** A series of the chart. */
export type SeriesKey = "systemic" | "onFoot";

/** Which side of the chart an axis stands on. */
export type AxisSide = "left" | "right";

/** The title of each series, in each language. */
export const SERIES_NAMES = catalogue<Readonly<Record<SeriesKey, string>>>(
  { systemic: "Systemic load (duration x effort)", onFoot: "Distance on foot" },
  { systemic: "Charge systémique (durée x effort)", onFoot: "Distance à pied" },
);

/** The name of each side of the chart, in each language. */
export const AXIS_SIDE_NAMES = catalogue<Readonly<Record<AxisSide, string>>>(
  { left: "left", right: "right" },
  { left: "gauche", right: "droit" },
);

/** The texts of the weekly load chart, in each language. */
export const LOAD_MESSAGES = catalogue(
  {
    title: "Weekly load",
    loading: "Loading the load.",
    noWeek: "No week yet.",
    /**
     * @param series - The series, named.
     * @param side - The side of its axis, named.
     * @returns The text.
     */
    legendDone: (series: string, side: string) => `${series} done, ${side} axis,`,
    legendTarget: "and its target",
    inProgress: "This week, in progress",
    caption: "Systemic load and distance on foot, each against its target",
    table: "Weekly load, done and targeted",
    week: "Week",
    unknownSessions: "Sessions of unknown load",
    untargetedCommitments: "Commitments missing from the target",
    /**
     * @param firstDay - The week's Monday, written short.
     * @returns The text.
     */
    weekOf: (firstDay: string) => `Week of ${firstDay}`,
    /**
     * @param week - The week, named.
     * @param value - Its point, written.
     * @returns The title of the point.
     */
    weekPoint: (week: string, value: string) => `${week}: ${value}`,
    inProgressSuffix: ", in progress",
    noPlan: "no plan",
    /**
     * @param done - What was done, written.
     * @param target - The target, written, `null` without plan.
     * @returns The text.
     */
    doneAgainstTarget: (done: string, target: string | null) =>
      `${done} done, ${target === null ? "no plan" : `target ${target}`}`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    unknownGap: (count: number) =>
      `${String(count)} session${count === 1 ? "" : "s"} of unknown effort: their load is missing from the load line.`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    untargetedGap: (count: number) =>
      `${String(count)} commitment${count === 1 ? "" : "s"} without duration or intensity: missing from the targets.`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    doneWithoutDistanceGap: (count: number) =>
      `${String(count)} session${count === 1 ? "" : "s"} on foot done without a distance: missing from the distances done.`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    plannedWithoutDistanceGap: (count: number) =>
      `${String(count)} session${count === 1 ? "" : "s"} on foot planned without a distance: missing from the target distances.`,
  },
  {
    title: "Charge hebdomadaire",
    loading: "Chargement de la charge.",
    noWeek: "Aucune semaine pour l'instant.",
    /**
     * @param series - The series, named.
     * @param side - The side of its axis, named.
     * @returns The text.
     */
    legendDone: (series: string, side: string) => `${series} réalisée, axe ${side},`,
    legendTarget: "et son objectif",
    inProgress: "Cette semaine, en cours",
    caption: "Charge systémique et distance à pied, chacune face à son objectif",
    table: "Charge hebdomadaire, réalisée et visée",
    week: "Semaine",
    unknownSessions: "Séances de charge inconnue",
    untargetedCommitments: "Engagements absents de l'objectif",
    /**
     * @param firstDay - The week's Monday, written short.
     * @returns The text.
     */
    weekOf: (firstDay: string) => `Semaine du ${firstDay}`,
    /**
     * @param week - The week, named.
     * @param value - Its point, written.
     * @returns The title of the point.
     */
    weekPoint: (week: string, value: string) => `${week} : ${value}`,
    inProgressSuffix: ", en cours",
    noPlan: "pas de plan",
    /**
     * @param done - What was done, written.
     * @param target - The target, written, `null` without plan.
     * @returns The text.
     */
    doneAgainstTarget: (done: string, target: string | null) =>
      `${done} réalisé, ${target === null ? "pas de plan" : `objectif ${target}`}`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    unknownGap: (count: number) =>
      count > 1
        ? `${String(count)} séances d'effort inconnu : leur charge manque à la courbe de charge.`
        : `${String(count)} séance d'effort inconnu : sa charge manque à la courbe de charge.`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    untargetedGap: (count: number) =>
      count > 1
        ? `${String(count)} engagements sans durée ni intensité : absents des objectifs.`
        : `${String(count)} engagement sans durée ni intensité : absent des objectifs.`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    doneWithoutDistanceGap: (count: number) =>
      count > 1
        ? `${String(count)} séances à pied réalisées sans distance : absentes des distances réalisées.`
        : `${String(count)} séance à pied réalisée sans distance : absente des distances réalisées.`,
    /**
     * @param count - How many there are.
     * @returns The text.
     */
    plannedWithoutDistanceGap: (count: number) =>
      count > 1
        ? `${String(count)} séances à pied prévues sans distance : absentes des distances visées.`
        : `${String(count)} séance à pied prévue sans distance : absente des distances visées.`,
  },
);
