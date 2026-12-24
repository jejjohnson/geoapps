// What the Satellites app works out from the API's answers: which frame or overpass is shown at
// a moment, and how each is written. Pure functions: tests/satellites-view.test.ts runs them.
import type { AvailableOut, BBox, FrameSpanOut, SatelliteOut, SatellitePassOut } from "../../api/client";
import type { TileLayer } from "../../context";
import { count } from "../../text";
import { addDays, type Days } from "../../time";

export type { Days };

/** Wider than this many degrees, a view holds too many scenes to list. */
const WIDEST_DEG = 12;
/** The most scenes of one overpass drawn at once: each is a tile layer of its own. */
export const MOST_DRAWN = 16;

export const tooWide = (box: BBox): boolean => box[2] - box[0] > WIDEST_DEG;

/** Whether a view has left the box searched: a panel that opens beside the map moves its edges a little. */
export function hasMoved(from: BBox, to: BBox): boolean {
  const slack = [0.1 * (from[2] - from[0]), 0.1 * (from[3] - from[1])];
  return from.some((edge, i) => Math.abs(edge - to[i]!) > slack[i % 2]!);
}

/** The windows on offer, the last of their days being today. */
export const presets = (today: string): { label: string; window: Days }[] =>
  [7, 30, 90].map((n) => ({ label: `Last ${n} days`, window: [addDays(today, 1 - n), addDays(today, 1)] }));

// ── frames, by their place in the window ────────────────────────────────────
const countOf = (s: FrameSpanOut) => Math.round((Date.parse(s.end) - Date.parse(s.start)) / 1000 / s.every_s) + 1;
export const frameCount = (spans: FrameSpanOut[]): number => spans.reduce((n, s) => n + countOf(s), 0);

/** The time of the window's frame number `index`, from 0. */
export function frameAt(spans: FrameSpanOut[], index: number): number {
  let left = index;
  for (const s of spans) {
    if (left < countOf(s)) return Date.parse(s.start) + left * s.every_s * 1000;
    left -= countOf(s);
  }
  throw new RangeError(`no frame ${index} of ${frameCount(spans)}`);
}

/** The frame on show at a moment: the last one that had started, or the first there is. */
export function frameIndex(spans: FrameSpanOut[], at: number): number {
  let before = 0;
  let found = 0;
  for (const s of spans) {
    const since = Math.floor((at - Date.parse(s.start)) / 1000 / s.every_s);
    if (since >= 0) found = before + Math.min(since, countOf(s) - 1);
    before += countOf(s);
  }
  return found;
}

/** The overpass nearest a moment. */
export function nearestPass(passes: SatellitePassOut[], at: number): SatellitePassOut | undefined {
  const off = (p: SatellitePassOut) => Math.abs(Date.parse(p.t) - at);
  return passes.reduce<SatellitePassOut | undefined>((best, p) => (best && off(best) <= off(p) ? best : p), undefined);
}

/** The map tiles of an overpass's scenes, of those whose catalog serves any. */
export const sceneTiles = (pass: SatellitePassOut): TileLayer[] =>
  pass.scenes.filter((s) => s.footprint).slice(0, MOST_DRAWN).flatMap((s) => (s.tilejson ? [{ id: s.id, tilejson: s.tilejson, maxzoom: 24 }] : []));

/** A frame's address: its tile template with the time written as the layer wants it. */
export function frameTiles(satellite: SatelliteOut, t: number): string {
  const iso = new Date(t).toISOString();
  return satellite.tiles!.replace("{time}", satellite.whole_days ? iso.slice(0, 10) : `${iso.slice(0, 19)}Z`);
}

// ── words ───────────────────────────────────────────────────────────────────
export function timeText(t: number, wholeDays = false): string {
  const day = new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  return wholeDays ? day : `${day}, ${new Date(t).toISOString().slice(11, 16)} UTC`;
}

/** What a satellite has, in a few words: "12 passes", "4,320 images", "out of sight". */
export function summary(satellite: SatelliteOut, has: AvailableOut): string {
  if (!has.in_view) return "out of sight";
  if (satellite.kind === "scenes") return `${count(has.passes.length, "pass", "passes")}${has.more ? " or more" : ""}`;
  return count(frameCount(has.spans), satellite.whole_days ? "day" : "image");
}

/** The satellites under their group's name, in the order they came. */
export function byGroup(satellites: SatelliteOut[]): [string, SatelliteOut[]][] {
  const groups = new Map<string, SatelliteOut[]>();
  for (const s of satellites) groups.set(s.group, [...(groups.get(s.group) ?? []), s]);
  return [...groups];
}

/** A box around the middle of a view, about as wide as the map shows at `zoom`. */
export function inFocus([w, s, e, n]: BBox, zoom: number): BBox {
  const half = 360 / 2 ** zoom;
  const [x, y] = [(w + e) / 2, (s + n) / 2];
  return [x - half, Math.max(y - half / 2, -85), x + half, Math.min(y + half / 2, 85)];
}
