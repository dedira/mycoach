/**
 * The text area of the app, after shadcn/ui.
 */
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * Show a text area.
 *
 * @param props - Its attributes.
 * @param props.className - More classes.
 * @returns The text area.
 */
export function Textarea({ className, ...props }: ComponentProps<"textarea">) {
  return (
    <textarea
      className={cn(
        "w-full resize-none rounded-md border border-border bg-card px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring read-only:bg-muted",
        className,
      )}
      {...props}
    />
  );
}
