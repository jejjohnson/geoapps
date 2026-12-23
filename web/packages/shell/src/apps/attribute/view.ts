// What the Sources app shows at each level (the world, a country or a basin, a source), under
// one time window. Pure functions: tests/sources-view.test.ts runs them without a browser.
import type { Feature } from "../../api/client";
import { addDays, fromDay, nextMonth, toDay } from "../../time";

/** How the world is divided: every source is in one country, and in one basin or in none. */
export type Grouping = "country" | "basin";
export type Order = "flux" | "plumes";
export type Days = [string, string];

export type Plume = {
  id: number;
  source: number | null;
  /** When it was observed, ms since 1970. */
  t: number;
  q: number | null;
  sigma: number | null;
  sensor: string;
  status: string;
  geometry: Feature["geometry"];
};

export type Source = {
  id: number;
  name: string;
  type: string;
  sector: string;
  country: string;
  basin: string;
  at: [number, number];
};

/** The group of the sources that have none: a landfill outside every basin, a site at sea. */
export const NO_GROUP = "";
export const groupLabel = (by: Grouping, group: string): string =>
  group !== NO_GROUP ? group : by === "basin" ? "Outside a basin" : "No country given";

export const kgh = (q: number | null | undefined, none = "no flux"): string =>
  typeof q === "number" ? `${Math.round(q).toLocaleString()} kg/h` : none;

const number = (x: unknown): number | null => (typeof x === "number" ? x : null);
const words = (x: unknown, none: string): string => (typeof x === "string" && x ? x : none);

/** The shell's detections as plumes, oldest first. */
export function plumesOf(features: Feature[]): Plume[] {
  return features
    .map((f) => ({
      id: f.id as number,
      source: number(f.properties?.source_id),
      t: Date.parse(String(f.properties?.observed_at)),
      q: number(f.properties?.q_kg_h),
      sigma: number(f.properties?.q_sigma_kg_h),
      sensor: words(f.properties?.sensor, "unknown"),
      status: String(f.properties?.status),
      geometry: f.geometry,
    }))
    .sort((a, b) => a.t - b.t);
}

export function sourcesOf(features: Feature[]): Map<number, Source> {
  const out = new Map<number, Source>();
  for (const f of features) {
    if (f.geometry?.type !== "Point") continue;
    const id = f.id as number;
    const type = words(f.properties?.source_type, "unknown");
    out.set(id, {
      id,
      name: words(f.properties?.name, `Source ${id}`),
      type: type === "unknown" ? "Source" : type,
      sector: words(f.properties?.sector, "unknown"),
      country: words(f.properties?.country, NO_GROUP),
      basin: words(f.properties?.basin, NO_GROUP),
      at: f.geometry.coordinates as [number, number],
    });
  }
  return out;
}

/** What is left out; a sector is its source's, so it says nothing of a plume with no source. */
export type Hidden = { statuses: string[]; sectors: string[]; sensors: string[] };

export function kept(plumes: Plume[], sources: Map<number, Source>, hidden: Hidden): Plume[] {
  return plumes.filter((p) => {
    if (hidden.statuses.includes(p.status) || hidden.sensors.includes(p.sensor)) return false;
    const source = p.source === null ? undefined : sources.get(p.source);
    return !source || !hidden.sectors.includes(source.sector);
  });
}

/** The plumes observed in [from, to), whole UTC days. */
export function within(plumes: Plume[], [from, to]: Days): Plume[] {
  const [a, b] = [fromDay(from), fromDay(to)];
  return plumes.filter((p) => p.t >= a && p.t < b);
}

/** The filters, without those that leave this plume out. */
export function showing(hidden: Hidden, plume: Plume, source: Source): Hidden {
  return {
    statuses: hidden.statuses.filter((s) => s !== plume.status),
    sectors: hidden.sectors.filter((s) => s !== source.sector),
    sensors: hidden.sensors.filter((s) => s !== plume.sensor),
  };
}

/** The window, widened if it has to be to hold this moment. */
export function around(window: Days, t: number): Days {
  const day = toDay(t);
  if (day < window[0]) return [day, window[1]];
  return day < window[1] ? window : [window[0], addDays(day, 1)];
}

/** A source over the window: its plumes, and their mean flux if any was quantified. */
export type Active = { source: Source; plumes: Plume[]; q: number | null };

export function activeSources(plumes: Plume[], sources: Map<number, Source>): Active[] {
  const found = new Map<number, Plume[]>();
  for (const p of plumes) {
    if (p.source === null || !sources.has(p.source)) continue;
    const list = found.get(p.source);
    if (list) list.push(p);
    else found.set(p.source, [p]);
  }
  return [...found].map(([id, list]) => {
    const fluxes = list.flatMap((p) => (p.q === null ? [] : [p.q]));
    const q = fluxes.length ? fluxes.reduce((a, b) => a + b, 0) / fluxes.length : null;
    return { source: sources.get(id)!, plumes: list, q };
  });
}

/** Largest first; a source whose flux was never quantified comes after those with one. */
export function ranked(active: Active[], order: Order): Active[] {
  const byFlux = (a: Active, b: Active) => (b.q ?? -1) - (a.q ?? -1);
  const byCount = (a: Active, b: Active) => b.plumes.length - a.plumes.length;
  const [first, then] = order === "flux" ? [byFlux, byCount] : [byCount, byFlux];
  return [...active].sort((a, b) => first(a, b) || then(a, b) || a.source.id - b.source.id);
}

/** How many sources each group has, most first, with the sources that have no group last. */
export function groups(active: Active[], by: Grouping): { group: string; n: number }[] {
  const n = new Map<string, number>();
  for (const { source } of active) n.set(source[by], (n.get(source[by]) ?? 0) + 1);
  return [...n]
    .map(([group, count]) => ({ group, n: count }))
    .sort((a, b) => Number(a.group === NO_GROUP) - Number(b.group === NO_GROUP) || b.n - a.n || a.group.localeCompare(b.group));
}

// ── the time bar ────────────────────────────────────────────────────────────
/** From the month of the first plume through today, or none without plumes. */
export function barRange(plumes: Plume[], today: string): Days | null {
  const first = plumes[0];
  return first ? [`${toDay(first.t).slice(0, 7)}-01`, addDays(today, 1)] : null;
}

/** Windows that end with the newest plume: a provider publishes weeks late, and counting back from today would leave them empty. */
export function presets(plumes: Plume[], range: Days): { label: string; window: Days }[] {
  const newest = plumes.at(-1);
  const end = newest ? addDays(toDay(newest.t), 1) : range[1];
  const last = (days: number): Days => {
    const from = addDays(end, -days);
    return [from < range[0] ? range[0] : from, end];
  };
  return [
    { label: "90 days", window: last(90) },
    { label: "12 months", window: last(365) },
    { label: "All", window: range },
  ];
}

/** The plumes of each calendar month (UTC) the range touches. */
export function perMonth(plumes: Plume[], [from, to]: Days): { month: string; n: number }[] {
  const n = new Map<string, number>();
  for (let day = `${from.slice(0, 7)}-01`; day < to; ) {
    n.set(day.slice(0, 7), 0);
    day = nextMonth(day);
  }
  for (const p of plumes) {
    const month = toDay(p.t).slice(0, 7);
    if (n.has(month)) n.set(month, n.get(month)! + 1);
  }
  return [...n].map(([month, count]) => ({ month, n: count }));
}

// ── the world's hexagons ────────────────────────────────────────────────────
// Web Mercator, the world one unit wide, so a hexagon has the same size on the screen everywhere
const toX = (lon: number) => (lon + 180) / 360;
const toY = (lat: number) => 0.5 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / (2 * Math.PI);
const toLon = (x: number) => x * 360 - 180;
const toLat = (y: number) => (Math.atan(Math.exp((0.5 - y) * 2 * Math.PI)) * 360) / Math.PI - 90;

export type Hexagon = { ring: [number, number][]; active: Active[] };

/** The active sources binned in hexagons about `radius` pixels in radius at this zoom (in half steps). */
export function hexagons(active: Active[], zoom: number, radius: number): Hexagon[] {
  const r = radius / (512 * 2 ** (Math.floor(zoom * 2) / 2));
  const width = r * Math.sqrt(3);
  const height = 1.5 * r;
  const cells = new Map<string, { x: number; y: number; active: Active[] }>();
  for (const a of active) {
    const [x, y] = [toX(a.source.at[0]), toY(a.source.at[1])];
    // odd rows are shifted by half a hexagon; the centre is the nearer of the two rows' around y
    const [near] = [Math.floor(y / height), Math.floor(y / height) + 1]
      .map((row) => {
        const shift = (row & 1) / 2;
        const cx = (Math.round(x / width - shift) + shift) * width;
        return { x: cx, y: row * height, far: Math.hypot(x - cx, y - row * height) };
      })
      .sort((p, q) => p.far - q.far);
    const key = `${near!.x} ${near!.y}`;
    const cell = cells.get(key);
    if (cell) cell.active.push(a);
    else cells.set(key, { x: near!.x, y: near!.y, active: [a] });
  }
  return [...cells.values()].map(({ x, y, active: inside }) => ({
    active: inside,
    ring: [0, 1, 2, 3, 4, 5, 0].map((k): [number, number] => [
      toLon(x + 0.96 * r * Math.sin((k * Math.PI) / 3)),
      toLat(y + 0.96 * r * Math.cos((k * Math.PI) / 3)),
    ]),
  }));
}

/** The source nearest a point on the map: a hexagon over two countries opens the one under the pointer. */
export function nearest(active: Active[], [lon, lat]: [number, number]): Active | undefined {
  const far = ({ source }: Active) => Math.hypot(toX(source.at[0]) - toX(lon), toY(source.at[1]) - toY(lat));
  return active.reduce<Active | undefined>((best, a) => (best && far(best) <= far(a) ? best : a), undefined);
}
