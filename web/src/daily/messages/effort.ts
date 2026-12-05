/**
 * The daily view's words for an effort, shared by the activities table, the water-polo
 * sessions and the brief of the day.
 */
import { catalogue } from "@/i18n/catalogue";

/** The words for an effort, in each language. */
export const EFFORT_MESSAGES = catalogue(
  {
    unknown: "Unknown",
    unknownSaid: "effort unknown",
    scaleQuestion: "How hard did it feel, from 1 to 10?",
    /**
     * @param effort - The effort, from 1 to 10.
     * @param band - The effort band, named.
     * @returns The text.
     */
    scaleEffort: (effort: number, band: string) => `Effort ${String(effort)} of 10, ${band}`,
    /**
     * @param band - The effort band, named.
     * @param effort - The effort, from 1 to 10.
     * @param source - Where the effort comes from, named.
     * @returns The text.
     */
    counted: (band: string, effort: number, source: string) =>
      `${band} ${String(effort)} of 10, ${source}, counts`,
    /**
     * @param zone - The zone.
     * @returns The text.
     */
    zone: (zone: number) => `zone ${String(zone)}`,
  },
  {
    unknown: "Inconnu",
    unknownSaid: "effort inconnu",
    scaleQuestion: "Quel effort avez-vous ressenti, de 1 à 10 ?",
    /**
     * @param effort - The effort, from 1 to 10.
     * @param band - The effort band, named.
     * @returns The text.
     */
    scaleEffort: (effort: number, band: string) => `Effort ${String(effort)} sur 10, ${band}`,
    /**
     * @param band - The effort band, named.
     * @param effort - The effort, from 1 to 10.
     * @param source - Where the effort comes from, named.
     * @returns The text.
     */
    counted: (band: string, effort: number, source: string) =>
      `${band} ${String(effort)} sur 10, ${source}, retenu`,
    /**
     * @param zone - The zone.
     * @returns The text.
     */
    zone: (zone: number) => `zone ${String(zone)}`,
  },
);
