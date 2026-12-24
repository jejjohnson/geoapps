// Typed API client. Types come from the generated OpenAPI schema
// (`npm run gen:api` after the backend changes), so a renamed field breaks the
// build instead of the page (gate D1). A plug-in calls its own routes with
// `call("GET", "/api/plugins/<name>/...")`, which sends the same user header.
import type { components } from "./schema";

type S = components["schemas"];
export type Feature = S["Feature"];
export type FeatureCollection = S["FeatureCollection"];
export type VerdictIn = S["VerdictIn"];
export type VerdictOut = S["VerdictOut"];
export type WatchIn = S["WatchIn"];
export type AlertOut = S["AlertOut"];
export type AlertPatch = S["AlertPatch"];
export type EtlOut = S["EtlOut"];
export type JobOut = S["JobOut"];
export type KindOut = S["KindOut"];
export type ClientConfig = S["ClientConfig"];
export type CatalogSource = S["CatalogSource"];
export type Stats = S["Stats"];
export type DatasetOut = S["DatasetOut"];
export type SensorOut = S["SensorOut"];
export type EventOut = S["EventOut"];
export type SourceDetail = S["SourceDetail"];
export type Proposal = S["Proposal"];
export type AttributionLink = S["AttributionLink"];
export type Num = S["Num"];
export type SourceRow = S["SourceRow"];
export type SourceLooks = S["SourceLooks"];
export type Reach = S["Reach"];
export type RegionOut = S["RegionOut"];
export type ExplorerOptions = S["ExplorerOptions"];
export type WeekOut = S["WeekOut"];
export type CoverageMap = S["CoverageMap"];
export type CoverageCell = S["CoverageCell"];
export type RegionCoverage = S["RegionCoverage"];
export type LocationOut = S["LocationOut"];
export type PassOut = S["PassOut"];
export type SatelliteOut = S["SatelliteOut"];
export type SatellitePassOut = S["SatellitePassOut"];
export type FrameSpanOut = S["FrameSpanOut"];
export type AvailableOut = S["AvailableOut"];

export type BBox = [number, number, number, number];

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

const USER_KEY = "geoapps.user";

export function getUser(): string {
  try {
    return localStorage.getItem(USER_KEY) || "local";
  } catch {
    return "local";
  }
}

export function setUser(user: string): void {
  try {
    localStorage.setItem(USER_KEY, user);
  } catch {
    /* storage unavailable: the name lasts for this page only */
  }
}

export async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: {
      "Content-Type": "application/json",
      // identity until auth exists (deferred); the API defaults to "local"
      "X-Geoapps-User": getUser(),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = await res.json();
      detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

/** The Explorer's window, [t0, t1) in UTC days, and its sensors (none named: every one searched). */
export type ExplorerQuery = { t0: string; t1: string; sensors?: string[] };

const bboxParam = (b?: BBox) => (b ? b.map((x) => x.toFixed(5)).join(",") : undefined);

export const api = {
  config: () => call<ClientConfig>("GET", "/api/config"),
  stats: () => call<Stats>("GET", "/api/stats"),
  kinds: () => call<KindOut[]>("GET", "/api/kinds"),

  // Labeller (label): the queue and verdicts
  detections: (o: { status?: string; kind?: string; source_id?: number; bbox?: BBox; limit?: number } = {}) =>
    call<FeatureCollection>("GET", `/api/detections${qs({ ...o, bbox: bboxParam(o.bbox) })}`),
  queue: (o: { kind?: string; limit?: number } = {}) => call<FeatureCollection>("GET", `/api/queue${qs(o)}`),
  verdict: (id: number, body: VerdictIn) => call<VerdictOut>("POST", `/api/detections/${id}/verdict`, body),
  sources: () => call<FeatureCollection>("GET", "/api/sources"),
  source: (id: number) => call<SourceDetail>("GET", `/api/sources/${id}`),
  facilities: () => call<FeatureCollection>("GET", "/api/facilities"),
  sensors: () => call<SensorOut[]>("GET", "/api/sensors"),
  events: (o: { status?: string; limit?: number } = {}) => call<EventOut[]>("GET", `/api/events${qs(o)}`),
  datasets: () => call<DatasetOut[]>("GET", "/api/datasets"),

  // Attribution (attribute): proposals and decisions
  propose: (sourceId: number, radiusM = 2000) =>
    call<Proposal[]>("POST", `/api/sources/${sourceId}/propose${qs({ radius_m: radiusM })}`),
  decide: (linkId: number, confirm: boolean, validFrom?: string) =>
    call<AttributionLink>("POST", `/api/attributions/${linkId}`, { confirm, valid_from: validFrom ?? null }),

  // Watchlist (watch): watches and alerts
  watches: () => call<FeatureCollection>("GET", "/api/watches"),
  createWatch: (body: WatchIn) => call<{ id: number }>("POST", "/api/watches", body),
  alerts: () => call<AlertOut[]>("GET", "/api/alerts"),
  patchAlert: (id: number, body: AlertPatch) => call<AlertOut>("PATCH", `/api/alerts/${id}`, body),

  // jobs (shell) and the Explorer (explore)
  etls: () => call<EtlOut[]>("GET", "/api/etl"),
  submitJob: (name: string, params: Record<string, unknown>) =>
    call<JobOut>("POST", `/api/etl/${encodeURIComponent(name)}/jobs`, { params }),
  job: (id: number) => call<JobOut>("GET", `/api/jobs/${id}`),
  explorerOptions: () => call<ExplorerOptions>("GET", "/api/explore/options"),
  explorerWeeks: ({ sensors, ...o }: ExplorerQuery & { area?: string; source?: number }) =>
    call<WeekOut[]>("GET", `/api/explore/weeks${qs({ ...o, sensors: sensors?.join(",") })}`),
  explorerCoverage: ({ sensors, ...o }: ExplorerQuery & { stat: string }) =>
    call<CoverageMap>("GET", `/api/explore/coverage${qs({ ...o, sensors: sensors?.join(",") })}`),
  regionCoverage: ({ sensors, ...o }: ExplorerQuery & { area: string; stat: string }) =>
    call<RegionCoverage>("GET", `/api/explore/region${qs({ ...o, sensors: sensors?.join(",") })}`),
  regionPasses: ({ sensors, ...o }: ExplorerQuery & { area: string }) =>
    call<PassOut[]>("GET", `/api/explore/region/passes${qs({ ...o, sensors: sensors?.join(",") })}`),
  monitorRegion: (area: string, name: string) => call<LocationOut>("POST", "/api/locations", { area, name }),
  switchSensor: (location: number, sensor: string, on: boolean) =>
    call<LocationOut>("POST", `/api/locations/${location}/sensors`, { sensor, on }),
  regionSources: ({ sensors, ...o }: ExplorerQuery & { area: string }) =>
    call<SourceRow[]>("GET", `/api/explore/region/sources${qs({ ...o, sensors: sensors?.join(",") })}`),

  explorerSource: (id: number, { sensors, ...o }: ExplorerQuery & { area?: string }) =>
    call<SourceLooks>("GET", `/api/explore/source/${id}${qs({ ...o, sensors: sensors?.join(",") })}`),
  reach: (area: string) => call<Reach>("GET", `/api/explore/reach${qs({ area })}`),

  // Satellites (satellites): what each one has over a view, from its catalog
  satellites: () => call<SatelliteOut[]>("GET", "/api/satellites"),
  available: (name: string, o: { bbox: BBox; t0: string; t1: string }) =>
    call<AvailableOut>("GET", `/api/satellites/${encodeURIComponent(name)}/available${qs({ ...o, bbox: bboxParam(o.bbox) })}`),

  search: (o: { source: string; bbox: BBox; collection?: string; start?: string; end?: string; limit?: number }) =>
    call<FeatureCollection>("GET", `/api/explore/search${qs({ ...o, bbox: bboxParam(o.bbox) })}`),
};

/** XYZ tile template for previewing one COG through titiler, never copying it. */
export function cogTileUrl(titiler: string, href: string, opts: { rescale?: string; bidx?: string } = {}): string {
  const p = new URLSearchParams({ url: href });
  if (opts.rescale) p.set("rescale", opts.rescale);
  if (opts.bidx) for (const b of opts.bidx.split(",")) p.append("bidx", b.trim());
  return `${titiler.replace(/\/$/, "")}/cog/tiles/WebMercatorQuad/{z}/{x}/{y}.png?${p.toString()}`;
}
