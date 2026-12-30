// Numbers and days in words, as more than one app writes them.
import type { KindOut } from "./api/client";

/** How a kind's size is read: its name, its unit and its typical value; null for a kind that has none. */
export type Size = KindOut["size"];

export const sizeOfKind = (kinds: KindOut[], name: unknown): Size => kinds.find((k) => k.name === name)?.size ?? null;

/** What a size is called inside a sentence: "flux", "area", or "size" where no kind says. */
export const sizeName = (size: Size): string => size?.name.toLowerCase() ?? "size";

/** How many times its kind's typical size a value is, which compares kinds of any unit; null if nobody measured it. */
export const relativeSize = (value: unknown, size: Size): number | null => (typeof value === "number" && size ? value / size.typical : null);

/** The one size these all have, or null when they differ and no one unit fits. */
export const sharedSize = (sizes: Size[]): Size => (new Set(sizes).size === 1 ? sizes[0]! : null);

export const inDigits = (value: number, size: Size): string => {
  const digits = size?.digits ?? 0;
  return value.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
};

/** A size with its unit: "1,234 kg/h", "50.25 km²", or `none` for one nobody measured. */
export const sizeText = (value: unknown, size: Size, none = `no ${sizeName(size)}`): string =>
  typeof value === "number" ? `${inDigits(value, size)} ${size?.unit ?? ""}`.trimEnd() : none;

/** "1 source", "4,456 sources"; a noun that takes more than an s gives its plural. */
export const count = (n: number, noun: string, plural = `${noun}s`): string => `${n.toLocaleString()} ${n === 1 ? noun : plural}`;

/** A UTC day, or the day of a moment, as people write it: 23 Dec 2026. */
export const dayText = (day: string): string =>
  new Date(`${day.slice(0, 10)}T00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
