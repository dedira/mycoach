/**
 * The card of the app, after shadcn/ui: a white panel with a thin border.
 */
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * Show a card.
 *
 * @param props - Its attributes and content.
 * @param props.className - More classes.
 * @returns The card.
 */
export function Card({ className, ...props }: ComponentProps<"section">) {
  return (
    <section
      className={cn("flex flex-col gap-3 rounded-lg border border-border bg-card p-4", className)}
      {...props}
    />
  );
}

/**
 * Show a card's title, small and in capitals, as the prototype labels its panels.
 *
 * @param props - Its attributes and content.
 * @param props.className - More classes.
 * @returns The title.
 */
export function CardTitle({ className, ...props }: ComponentProps<"h2">) {
  return (
    <h2
      className={cn(
        "m-0 text-xs font-semibold tracking-wide text-muted-foreground uppercase",
        className,
      )}
      {...props}
    />
  );
}
