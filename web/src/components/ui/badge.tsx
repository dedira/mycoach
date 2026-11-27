/**
 * The badge of the app, after shadcn/ui: a small label with a tinted background.
 */
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * Show a badge.
 *
 * @param props - Its attributes and content; its colours come from the class name.
 * @param props.className - More classes.
 * @returns The badge.
 */
export function Badge({ className, ...props }: ComponentProps<"span">) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center rounded-md px-2 py-0.5 text-[11px] font-semibold",
        className,
      )}
      {...props}
    />
  );
}
