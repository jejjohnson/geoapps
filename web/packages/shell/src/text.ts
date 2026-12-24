// Numbers and days in words, as more than one app writes them.
export const kgh = (q: number | null | undefined, none = "no flux"): string =>
  typeof q === "number" ? `${Math.round(q).toLocaleString()} kg/h` : none;

/** "1 source", "4,456 sources"; a noun that takes more than an s gives its plural. */
export const count = (n: number, noun: string, plural = `${noun}s`): string => `${n.toLocaleString()} ${n === 1 ? noun : plural}`;

/** A UTC day, or the day of a moment, as people write it: 23 Dec 2026. */
export const dayText = (day: string): string =>
  new Date(`${day.slice(0, 10)}T00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
