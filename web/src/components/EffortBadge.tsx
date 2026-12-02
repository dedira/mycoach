/**
 * The colours of the effort bands, and the badge that names a band. The band itself
 * always comes from the API, never from the app.
 */
import type { components } from "@/api/schema";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

/** An effort band, as the API names it. */
export type Band = components["schemas"]["Intensity"];

/** The tone of a day without training. */
export const REST = "rest";

/** What a badge or a button shows: a band, or a day without training. */
export type Tone = Band | typeof REST;

/** The athlete's word for each band. */
export const TONE_LABELS: Readonly<Record<Tone, string>> = {
  rest: "Rest",
  easy: "Easy",
  moderate: "Moderate",
  high: "High",
  maximal: "Maximal",
};

/** The tinted look of each band: a light background and dark text. */
export const TINTS: Readonly<Record<Tone, string>> = {
  rest: "bg-rest-tint text-rest-ink",
  easy: "bg-easy-tint text-easy-ink",
  moderate: "bg-moderate-tint text-moderate-ink",
  high: "bg-high-tint text-high-ink",
  maximal: "bg-maximal-tint text-maximal-ink",
};

/** The outline of the effort that counts, in its band's colour, beside one that does not. */
export const OUTLINES: Readonly<Record<Tone, string>> = {
  rest: "ring-2 ring-inset ring-rest-solid",
  easy: "ring-2 ring-inset ring-easy-solid",
  moderate: "ring-2 ring-inset ring-moderate-solid",
  high: "ring-2 ring-inset ring-high-solid",
  maximal: "ring-2 ring-inset ring-maximal-solid",
};

/** The solid look of each band, for a chosen value: a dark background and white text. */
export const SOLIDS: Readonly<Record<Tone, string>> = {
  rest: "bg-rest-solid text-white",
  easy: "bg-easy-solid text-white",
  moderate: "bg-moderate-solid text-white",
  high: "bg-high-solid text-white",
  maximal: "bg-maximal-solid text-white",
};

/**
 * Show a band as a badge.
 *
 * @param props - The band.
 * @param props.tone - The band, or a rest.
 * @param props.suffix - Text after the band's name, such as a zone.
 * @param props.className - More classes.
 * @returns The badge.
 */
export function EffortBadge({
  tone,
  suffix,
  className,
}: {
  readonly tone: Tone;
  readonly suffix?: string;
  readonly className?: string;
}) {
  const hasSuffix = suffix !== undefined;
  return (
    <Badge className={cn(TINTS[tone], className)}>
      {TONE_LABELS[tone]}
      {hasSuffix && ` · ${suffix}`}
    </Badge>
  );
}
