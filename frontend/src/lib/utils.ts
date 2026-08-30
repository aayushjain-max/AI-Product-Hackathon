import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * Ensures that a URL string has an explicit protocol scheme (defaulting to https://).
 * Prevents relative navigation errors (e.g. 'meet.google.com/xyz' resolving to 'http://localhost:5173/meet.google.com/xyz').
 */
export function ensureAbsoluteUrl(url?: string | null): string {
  if (!url) return '#';
  const trimmed = url.trim();
  if (/^[a-zA-Z][a-zA-Z\d+\-.]*?:/.test(trimmed)) {
    return trimmed;
  }
  return `https://${trimmed}`;
}

