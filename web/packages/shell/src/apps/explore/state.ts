// What the Explorer shows, as the page's address keeps it, so a view is sent as a link
// (#99). Pure functions: tests/explore-state.test.ts runs them without a browser.

export type Zoom = "globe" | "region" | "source";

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

/** The address parameter the shell reads to open an app's tab. */
export const TAB_PARAM = "tab";
const DAY = 86_400_000;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

export const toDay = (t: number): string => new Date(t).toISOString().slice(0, 10);
export const fromDay = (day: string): number => Date.parse(`${day}T00:00:00Z`);
export const addDays = (day: string, n: number): string => toDay(fromDay(day) + n * DAY);
export const daysBetween = (a: string, b: string): number => Math.round((fromDay(b) - fromDay(a)) / DAY);

const defaultStat = (zoom: Zoom): string => Object.keys(STATS[zoom])[0] ?? "";

/** The window's presets, ending today: whole days, so today itself is not counted. */
export function presets(today: string): { label: string; t0: string; t1: string }[] {
  // the last full meteorological season: they start on 1 March, June, September and December
  const [year, month] = today.split("-").map(Number) as [number, number];
  const sinceStart = month % 3; // months since this season began
  const day1 = (monthsBack: number) => toDay(Date.UTC(year, month - 1 - monthsBack, 1));
  return [
    { label: "Last 90 days", t0: addDays(today, -90), t1: today },
    { label: "Last 12 months", t0: addDays(today, -365), t1: today },
    { label: "Last season", t0: day1(sinceStart + 3), t1: day1(sinceStart) },
  ];
}

export function initialState(today: string): ExplorerState {
  const { t0, t1 } = presets(today)[0]!;
  return { zoom: "globe", t0, t1, sensors: [], stat: defaultStat("globe") };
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
    stat: Object.hasOwn(STATS[zoom], stat) ? stat : defaultStat(zoom),
  };
}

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
