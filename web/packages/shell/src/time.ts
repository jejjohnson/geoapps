// Whole UTC days as "2026-12-16", and windows of them that run up to a day not counted: what
// the Explorer's and the Sources app's time windows share.
const DAY = 86_400_000;

/** A window: its first day, and the day it ends, not counted. */
export type Days = [string, string];

export const toDay = (t: number): string => new Date(t).toISOString().slice(0, 10);
export const fromDay = (day: string): number => Date.parse(`${day}T00:00:00Z`);
export const addDays = (day: string, n: number): string => toDay(fromDay(day) + n * DAY);
/** The first day of the month after this day's. */
export const nextMonth = (day: string): string => `${addDays(`${day.slice(0, 7)}-01`, 31).slice(0, 7)}-01`;
/** The calendar months a window touches, as "2026-12". */
export function monthsIn([from, to]: Days): string[] {
  const months: string[] = [];
  for (let day = `${from.slice(0, 7)}-01`; day < to; day = nextMonth(day)) months.push(day.slice(0, 7));
  return months;
}
export const daysBetween = (a: string, b: string): number => Math.round((fromDay(b) - fromDay(a)) / DAY);

/** Move an end of the window, or all of it, keeping it inside [from, to] and at least a day long. */
export function moveWindow(
  [t0, t1]: [string, string],
  move: "start" | "end" | "both",
  days: number,
  [from, to]: [string, string],
): [string, string] {
  const clamp = (x: number, lo: number, hi: number) => Math.min(Math.max(x, lo), hi);
  const a = daysBetween(from, t0);
  const b = daysBetween(from, t1);
  const span = daysBetween(from, to);
  if (move === "start") return [addDays(from, clamp(a + days, 0, b - 1)), t1];
  if (move === "end") return [t0, addDays(from, clamp(b + days, a + 1, span))];
  const shift = clamp(days, -a, span - b);
  return [addDays(t0, shift), addDays(t1, shift)];
}
