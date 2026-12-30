// What the Explorer shows, as the page's address keeps it, so a view is sent as a link
// (#99). Pure functions: tests/explore-state.test.ts runs them without a browser.
import type { PassOut, Reach, SourceLooks, SourceRow, WeekOut } from "../../api/client";
import { count, type Size as EventSize } from "../../text";
import { addDays, fromDay, monthsIn, toDay, type Days } from "../../time";

export type Zoom = "globe" | "region" | "source";
/** How large a leak has to be seen: small ones by the finest sensors alone, large ones by every sensor. */
export type Size = "small" | "large";

export type ExplorerState = {
  zoom: Zoom;
  /** What the region routes take: location:<id>, ref:<id>, or west,south,east,north. */
  region?: string;
  source?: number;
  /** The window's first day, UTC. */
  t0: string;
  /** The day the window ends, not counted, UTC. */
  t1: string;
  /** None named: every sensor whose catalogs were searched. */
  sensors: string[];
  /** Which sensors count over a region or at a source, while none are named. */
  size: Size;
  /** The statistic the map draws; one of STATS for the zoom. */
  stat: string;
};

/** The statistics of each zoom's map, the first being its default. */
export const STATS: Record<Zoom, Record<string, string>> = {
  globe: {
    revisit: "clear revisit",
    gap: "longest gap",
    unseen: "share nobody sees",
    limit: "detection limit",
  },
  region: {
    staleness: "days since the last clear look",
    revisit: "clear revisit",
    gap: "longest gap",
    limit: "detection limit",
  },
  source: {},
};

type Scale = { from: number; to: number; unit: string; digits: number };
/** Each statistic's colours run over this range; what lies beyond takes the end's colour. */
const SCALES: Record<string, Scale> = {
  revisit: { from: 3, to: 40, unit: "d", digits: 1 },
  gap: { from: 10, to: 90, unit: "d", digits: 0 },
  staleness: { from: 0, to: 60, unit: "d", digits: 0 },
  unseen: { from: 0, to: 100, unit: "%", digits: 0 },
};
/** A detection limit's range follows the kind: for methane, typically 100 kg/h, 80 to 3,000 kg/h. */
const scaleOf = (stat: string, size: EventSize): Scale => {
  const typical = size?.typical ?? 100;
  return stat === "limit" ? { from: 0.8 * typical, to: 30 * typical, unit: size?.unit ?? "", digits: size?.digits ?? 0 } : SCALES[stat]!;
};
// well seen is dark; the fifth step is the worst, and never is grey
const RAMP = ["#1f6e68", "#3f9a92", "#7fbfb8", "#b9dad6", "#e9f2f1"];
export const NEVER = "#c4bdb4";

const shownValue = (stat: string, value: number) => (stat === "unseen" ? value * 100 : value);

/** The colour of a cell for a statistic; low is good in every one. */
export function colorOf(stat: string, value: number | null, size: EventSize): string {
  if (value === null) return NEVER;
  const { from, to } = scaleOf(stat, size);
  const step = Math.floor(((shownValue(stat, value) - from) / (to - from)) * RAMP.length);
  return RAMP[Math.min(Math.max(step, 0), RAMP.length - 1)]!;
}

/** A statistic's value in words: "11.3 d", "8 %", "never". */
export function valueText(stat: string, value: number | null, size: EventSize): string {
  if (value === null) return stat === "limit" ? "not known" : "never";
  const { unit, digits } = scaleOf(stat, size);
  return `${shownValue(stat, value).toFixed(digits)} ${unit}`.trimEnd();
}

/** The legend: each colour with the value its step starts at. */
export function legend(stat: string, size: EventSize): { color: string; from: string }[] {
  const { from, to, unit, digits } = scaleOf(stat, size);
  const start = (k: number) => (from + ((to - from) * k) / RAMP.length).toFixed(stat === "limit" ? digits : 0);
  return RAMP.map((color, k) => ({ color, from: `${start(k)}${k ? "" : ` ${unit}`}`.trimEnd() }));
}

/** The address parameter the shell reads to open an app's tab. */
export const TAB_PARAM = "tab";
const DATE = /^\d{4}-\d{2}-\d{2}$/;

const defaultStat = (zoom: Zoom): string => Object.keys(STATS[zoom])[0] ?? "";

/** The window's presets, ending today: whole days, so today itself is not counted. */
export function presets(today: string): { label: string; window: Days }[] {
  // the last full meteorological season: they start on 1 March, June, September and December
  const [year, month] = today.split("-").map(Number) as [number, number];
  const sinceStart = month % 3; // months since this season began
  const day1 = (monthsBack: number) => toDay(Date.UTC(year, month - 1 - monthsBack, 1));
  return [
    { label: "90 days", window: [addDays(today, -90), today] },
    { label: "12 months", window: [addDays(today, -365), today] },
    { label: "Last season", window: [day1(sinceStart + 3), day1(sinceStart)] },
  ];
}

export function initialState(today: string): ExplorerState {
  const [t0, t1] = presets(today)[0]!.window;
  return { zoom: "globe", t0, t1, sensors: [], size: "small", stat: defaultStat("globe") };
}

/** Another zoom, region or source, keeping the window and the sensors. */
export function open(state: ExplorerState, to: Pick<ExplorerState, "zoom" | "region" | "source">): ExplorerState {
  const stat = state.stat in STATS[to.zoom] ? state.stat : defaultStat(to.zoom);
  // arriving at another zoom shows that zoom's own default
  return { ...state, ...to, stat: to.zoom === state.zoom ? stat : defaultStat(to.zoom) };
}

export function encode(state: ExplorerState): string {
  const p = new URLSearchParams({ [TAB_PARAM]: "explore", zoom: state.zoom });
  if (state.region) p.set("region", state.region);
  if (state.source !== undefined) p.set("source", String(state.source));
  p.set("t0", state.t0);
  p.set("t1", state.t1);
  if (state.sensors.length) p.set("sensors", state.sensors.join(","));
  if (state.size !== "small") p.set("size", state.size);
  if (state.stat) p.set("stat", state.stat);
  return `?${p.toString()}`;
}

/** The view an address names; whatever it leaves out or gets wrong takes its default. */
export function decode(search: string, today: string): ExplorerState {
  const p = new URLSearchParams(search);
  const base = initialState(today);
  const named = p.get("zoom");
  const source = Number(p.get("source") ?? NaN);
  let zoom: Zoom = named === "region" || named === "source" ? named : "globe";
  if (zoom === "source" && !Number.isInteger(source)) zoom = "globe";
  const [t0, t1] = [p.get("t0") ?? "", p.get("t1") ?? ""];
  const isDay = (d: string) => DATE.test(d) && !Number.isNaN(fromDay(d));
  const valid = isDay(t0) && isDay(t1) && t0 < t1 && t0 < today;
  const stat = p.get("stat") ?? "";
  return {
    zoom,
    region: p.get("region") ?? undefined,
    source: Number.isInteger(source) ? source : undefined,
    t0: valid ? t0 : base.t0,
    t1: valid ? t1 : base.t1,
    sensors: (p.get("sensors") ?? "").split(",").filter(Boolean),
    size: p.get("size") === "large" ? "large" : "small",
    stat: Object.hasOwn(STATS[zoom], stat) ? stat : defaultStat(zoom),
  };
}

// ── which sensors count, and what they say of a source ──────────────────────
/**
 * The sensors a view counts: the ones named, or the ones that see leaks of the size asked for.
 * None is the API's own choice, where nobody knows how weak a leak each one sees.
 */
export function counted({ zoom, sensors, size }: Pick<ExplorerState, "zoom" | "sensors" | "size">, reach: Reach | null, searched: string[]): string[] {
  if (sensors.length || zoom === "globe" || !reach?.sensors.some((r) => r.fine)) return sensors;
  const seen = reach.sensors.filter((r) => size === "large" || r.fine).map((r) => r.sensor);
  return size === "large" ? [...new Set([...seen, ...searched])] : seen;
}

/** How weak a leak the counted sensors see, in a line: of the one whose plumes say most. */
export function reachText(sensors: string[], size: Size, reach: Reach | null, searched: string[], eventSize: EventSize): string {
  const here = (reach?.sensors ?? []).filter((r) => sensors.includes(r.sensor));
  const names = sensors.filter((s) => searched.includes(s) || here.some((r) => r.sensor === s && r.plumes));
  if (!names.length) return "Counting every satellite searched.";
  const told = here.filter((r) => r.plumes && r.fine === (size === "small")).sort((a, b) => b.plumes - a.plumes)[0];
  const list = names.length === 1 ? names[0] : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
  const about = told && Number(told.strength.toPrecision(2)).toLocaleString();
  return `Counting ${list}.${told ? ` Nine in ten of the plumes reported from ${told.sensor} are above ${about}${eventSize ? ` ${eventSize.unit}` : ""}.` : ""}`;
}

type SeenPass = SourceLooks["passes"][number];
const CLEAR: SeenPass["look"][] = ["plume", "clear", "likely_clear"];

/** The passes that show the ground on a map, by their place in the list: clear, and of a sensor with images. */
export const clearShots = (passes: SeenPass[], onMap: Set<string>): number[] =>
  passes.flatMap((p, i) => (onMap.has(p.sensor) && CLEAR.includes(p.look) ? [i] : []));

/** The pass to show: the one picked if its sensor has images, or else the clear one nearest it, or the newest. */
export function shotOf(passes: SeenPass[], picked: number | null, onMap: Set<string>): number | null {
  if (picked !== null && onMap.has(passes[picked]!.sensor)) return picked;
  const at = picked === null ? Infinity : Date.parse(passes[picked]!.t);
  const off = (i: number) => Math.abs(Date.parse(passes[i]!.t) - at);
  const shots = clearShots(passes, onMap);
  if (picked === null) return shots.at(-1) ?? null;
  return shots.reduce<number | null>((best, i) => (best !== null && off(best) <= off(i) ? best : i), null);
}

/** What a pass showed at a source, in words. */
export const LOOKS: Record<PassOut["looks"][number]["look"], string> = {
  plume: "a plume",
  undecided: "a plume to review",
  clear: "clear",
  cloudy: "cloudy over the source",
  likely_clear: "likely clear",
  likely_cloudy: "likely cloudy",
  dark: "in the dark",
  unknown: "cloud not known",
};

export type Seen = SourceRow["seen"];
/** What the window says of a source, as its group's name and its colour on the map. */
export const SEEN: Record<Seen, { label: string; color: string; hollow?: boolean }> = {
  plume: { label: "Plume reported", color: "#a81e57" },
  clear: { label: "Looked, no plume reported", color: "#2a78d6" },
  unseen: { label: "No clear look", color: "#5b6470", hollow: true },
  not_searched: { label: "Nobody searched here", color: "#b3b9c1", hollow: true },
};

export type UnseenBecause = NonNullable<SourceRow["unseen_because"]>;
/** Why a source had no clear look, in words. */
export const UNSEEN_BECAUSE: Record<UnseenBecause, string> = {
  no_pass: "No pass in the catalogs",
  dark: "Only passes in the dark",
  cloudy: "Too cloudy",
  unknown: "Cloud not known",
};

/** The unseen sources by why, the commonest first. */
export function unseenCounts(rows: Pick<SourceRow, "unseen_because">[]): [UnseenBecause, number][] {
  const n = new Map<UnseenBecause, number>();
  for (const { unseen_because: why } of rows) if (why) n.set(why, (n.get(why) ?? 0) + 1);
  return [...n].sort((a, b) => b[1] - a[1]);
}

/** Days since a clear look, light to dark; a source never seen keeps the ring of `SEEN.unseen`. */
export const SINCE = [
  { from: 0, label: "under 30", color: "#9dc8f7" },
  { from: 30, label: "30–89", color: "#519ced" },
  { from: 90, label: "90–179", color: "#1b64be" },
  { from: 180, label: "180+", color: "#0e3d7e" },
];
export const sinceColor = (days: number): string => SINCE.filter((s) => days >= s.from).at(-1)!.color;

/** Whole days, as a wait: "never", "under a day", "1 day", "412 days". */
export function waited(days: number | null | undefined): string {
  if (days === null || days === undefined) return "never";
  if (days < 1) return "under a day";
  return count(Math.floor(days), "day");
}

/** The sources longest without a clear look first: before all, the ones that never had one. */
export const longestFirst = (rows: SourceRow[]): SourceRow[] => {
  const wait = (r: SourceRow) => r.since_clear?.value ?? Number.MAX_VALUE;
  return [...rows].sort((a, b) => wait(b) - wait(a) || a.id - b.id);
};

/** The middle wait of the sources, or null when half of them were never seen. */
export function medianWait(rows: SourceRow[]): number | null {
  return longestFirst(rows)[Math.floor((rows.length - 1) / 2)]?.since_clear?.value ?? null;
}

/** Clear looks per month over the bar: each week's go to the month of its Monday. */
export function looksPerMonth(weeks: WeekOut[], [from, to]: Days): { month: string; n: number }[] {
  const n = new Map(monthsIn([from, to]).map((month) => [month, 0]));
  for (const w of weeks) {
    const month = (w.week < from ? from : w.week).slice(0, 7);
    if (n.has(month)) n.set(month, n.get(month)! + w.looks.value);
  }
  return [...n].map(([month, looks]) => ({ month, n: looks }));
}
