/**
 * Small helpers shared by the components.
 */
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Join class names, a later Tailwind class overriding an earlier one of the same kind.
 *
 * @param inputs - The class names, conditions and lists to join.
 * @returns The classes, merged.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
