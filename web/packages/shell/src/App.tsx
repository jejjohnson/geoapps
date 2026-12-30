import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  getUser,
  setUser,
  type AlertOut,
  type BBox,
  type ClientConfig,
  type DatasetOut,
  type Feature,
  type FeatureCollection,
  type KindOut,
  type Stats,
} from "./api/client";
import type { CellLayer, MapStage, ShellContext } from "./context";
import { JobsPanel } from "./JobsPanel";
import { BASEMAPS, type BasemapId } from "./map/basemaps";
import { geometryBounds, MapView, STATUS_COLOR } from "./map/MapView";
import { registeredApps, type AppSpec } from "./registry";

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
type Status = keyof typeof STATUS_COLOR;
// Jobs belongs to the shell: every app's steps run as jobs
const JOBS: Pick<AppSpec, "id" | "label" | "badge"> = { id: "jobs", label: "Jobs" };

const BASEMAP_KEY = "geoapps.basemap";

function savedBasemap(): BasemapId {
  try {
    const v = localStorage.getItem(BASEMAP_KEY);
    if (v === "streets" || v === "satellite" || v === "offline") return v;
  } catch {
    /* storage unavailable */
  }
  return "streets";
}

/** The app a link to a view names, if we have it. */
function tabInAddress(): string | undefined {
  const named = new URLSearchParams(window.location.search).get("tab");
  return registeredApps().find((a) => a.id === named)?.id;
}

/** The shell: the map, the shared layers, and one tab per registered app (`registerApp`), then Jobs. */
export function App() {
  const apps = registeredApps();
  const [tab, setTab] = useState<string>(() => tabInAddress() ?? apps[0]?.id ?? JOBS.id);
  const [config, setConfig] = useState<ClientConfig | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [detections, setDetections] = useState<FeatureCollection>(EMPTY);
  const [queue, setQueue] = useState<Feature[]>([]);
  const [sources, setSources] = useState<FeatureCollection>(EMPTY);
  const [facilities, setFacilities] = useState<FeatureCollection>(EMPTY);
  const [watches, setWatches] = useState<FeatureCollection>(EMPTY);
  const [alerts, setAlerts] = useState<AlertOut[]>([]);
  const [datasets, setDatasets] = useState<DatasetOut[]>([]);
  const [kinds, setKinds] = useState<KindOut[]>([]);
  const [scenes, setScenes] = useState<FeatureCollection>(EMPTY);
  const [cells, setCells] = useState<CellLayer | null>(null);
  const [stage, setStage] = useState<MapStage | null>(null);
  const [mapSlot, setMapSlot] = useState<HTMLElement | null>(null);
  const [bottomSlot, setBottomSlot] = useState<HTMLElement | null>(null);
  const [cogTiles, setCogTiles] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [selectedSourceId, setSelectedSourceId] = useState<number | null>(null);
  const [sourcePick, setSourcePick] = useState<{ id: number } | null>(null);
  const [bounds, setBounds] = useState<BBox | null>(null);
  const [zoom, setZoom] = useState<number | null>(null);
  const [focus, setFocus] = useState<[number, number, number, number] | null>(null);
  const [shown, setShown] = useState<Record<Status, boolean>>({ predicted: true, validated: true, rejected: false });
  const [basemap, setBasemap] = useState<BasemapId>(savedBasemap);
  const [toast, setToast] = useState("");
  const [offline, setOffline] = useState<string | null>(null);
  const [user, setUserState] = useState(getUser());
  const fitted = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const [st, det, q, src, fac, w, al, ds, ks] = await Promise.all([
        api.stats(),
        api.detections({ limit: 50000 }),
        api.queue({ limit: 200 }),
        api.sources(),
        api.facilities(),
        api.watches(),
        api.alerts(),
        api.datasets(),
        api.kinds(),
      ]);
      setStats(st);
      setDetections(det);
      setQueue(q.features);
      setSources(src);
      setFacilities(fac);
      setWatches(w);
      setAlerts(al);
      setDatasets(ds);
      setKinds(ks);
      setOffline(null);
      // the first time there is data, show all of it, unless a link names a view
      if (!fitted.current && det.features.length) {
        const b = geometryBounds(det.features.map((f) => f.geometry));
        if (b && !tabInAddress()) setFocus(b);
        fitted.current = true;
      }
    } catch (e) {
      setOffline(String(e));
    }
  }, []);

  useEffect(() => {
    api.config().then(setConfig, () => undefined);
    void refresh();
  }, [refresh]);

  useEffect(() => {
    // back to a view of an app we have left opens that app
    const back = () => setTab((t) => tabInAddress() ?? t);
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  const say = useCallback((message: string) => {
    setToast(message);
    setTimeout(() => setToast(""), 3500);
  }, []);

  const changed = useCallback(
    (message: string) => {
      if (message) say(message);
      void refresh();
    },
    [refresh, say],
  );

  const chooseBasemap = (id: BasemapId) => {
    setBasemap(id);
    try {
      localStorage.setItem(BASEMAP_KEY, id);
    } catch {
      /* storage unavailable */
    }
  };

  const visible = useMemo<FeatureCollection>(
    () => ({ ...detections, features: detections.features.filter((f) => shown[f.properties?.status as Status]) }),
    [detections, shown],
  );

  const select = useCallback(
    (id: number) => {
      setSelectedId(id);
      const f = detections.features.find((d) => d.id === id);
      if (f?.properties?.source_id) setSelectedSourceId(f.properties.source_id as number);
      const b = f && geometryBounds(f.geometry);
      if (b) setFocus(b);
    },
    [detections],
  );

  const selectSource = useCallback(
    (id: number | null) => {
      setSelectedSourceId(id);
      if (id == null) return;
      const s = sources.features.find((f) => f.id === id);
      const b = s && geometryBounds(s.geometry);
      if (b) setFocus(b);
    },
    [sources],
  );

  const has = (id: string) => apps.some((a) => a.id === id);
  const shell: ShellContext = {
    config,
    user,
    bounds,
    zoom,
    mapSlot,
    bottomSlot,
    detections,
    queue,
    sources,
    facilities,
    watches,
    alerts,
    datasets,
    kinds,
    selectedId,
    selectedSourceId,
    sourcePick,
    activeTab: tab,
    select,
    setSelected: setSelectedId,
    selectSource,
    focus: setFocus,
    setTab,
    changed,
    say,
    setScenes,
    setCogTiles,
    setCells,
    setStage,
  };
  const active = apps.find((a) => a.id === tab);

  const credits = datasets.filter((d) => d.n_detections > 0);

  return (
    <div className={stage ? "app staged" : "app"}>
      <header className="top">
        <div className="brand">{config?.name ?? "geoapps"}</div>
        {stats && (
          <div className="stats">
            <span>
              <i style={{ background: STATUS_COLOR.predicted }} /> {stats.predicted.toLocaleString()} to validate
            </span>
            <span>
              <i style={{ background: STATUS_COLOR.validated }} /> {stats.validated.toLocaleString()} validated
            </span>
            <span>
              <i style={{ background: STATUS_COLOR.rejected }} /> {stats.rejected.toLocaleString()} rejected
            </span>
            <span>{stats.sources.toLocaleString()} sources</span>
            <span>{stats.alerts} alerts</span>
            {stats.queued_jobs > 0 && <span>{stats.queued_jobs} jobs queued</span>}
          </div>
        )}
        <label className="user">
          as
          <input
            className="input input-small"
            value={user}
            onChange={(e) => setUserState(e.target.value)}
            onBlur={() => {
              setUser(user || "local");
              void refresh();
            }}
          />
        </label>
      </header>
      {offline && (
        <div className="banner">
          Can't reach the API ({offline}). Start it with <code>uv run geoapps-api</code> or <code>docker compose up</code>.
        </div>
      )}
      <main className="body">
        <aside className="side">
          <nav className="tabs" role="tablist">
            {[...apps, JOBS].map((t) => {
              const badge = t.badge?.(shell) ?? null;
              return (
                <button
                  key={t.id}
                  role="tab"
                  aria-selected={tab === t.id}
                  className={tab === t.id ? "tab on" : "tab"}
                  onClick={() => setTab(t.id)}
                >
                  {t.label}
                  {badge !== null && <span className="count">{badge}</span>}
                </button>
              );
            })}
          </nav>
          {active && <active.Panel shell={shell} />}
          {tab === JOBS.id && <JobsPanel onChanged={changed} />}
        </aside>
        <section className="mapwrap">
          <MapView
            basemap={basemap}
            detections={visible}
            kinds={kinds}
            sources={sources}
            facilities={facilities}
            watches={watches}
            scenes={scenes}
            cogTiles={cogTiles}
            cells={cells}
            stage={stage}
            selectedId={selectedId}
            selectedSourceId={selectedSourceId}
            focus={focus}
            onSelect={(id) => {
              select(id);
              const f = detections.features.find((d) => d.id === id);
              const want = f?.properties?.status === "predicted" ? "validate" : "sources";
              if (has(want)) setTab(want);
            }}
            onSelectSource={(id) => {
              selectSource(id);
              setSourcePick({ id });
              // the Explorer has a view of a source of its own
              if (has("sources") && tab !== "explore") setTab("sources");
            }}
            onView={(box, z) => {
              setBounds(box);
              setZoom(z);
            }}
            onBasemapFailed={(id) => {
              if (id !== "offline") {
                chooseBasemap("offline");
                say(`${BASEMAPS.find((b) => b.id === id)?.label} basemap unavailable; showing the offline map`);
              }
            }}
          />
          <div className="basemaps" role="radiogroup" aria-label="Basemap">
            {BASEMAPS.map((b) => (
              <button
                key={b.id}
                role="radio"
                aria-checked={basemap === b.id}
                className={basemap === b.id ? "seg on" : "seg"}
                onClick={() => chooseBasemap(b.id)}
              >
                {b.label}
              </button>
            ))}
          </div>
          <div ref={setMapSlot} />
          {!stage && (
            <div className="legend">
              <div className="row wrap">
                {(Object.keys(STATUS_COLOR) as Status[]).map((s) => (
                  <label key={s}>
                    <input type="checkbox" checked={shown[s]} onChange={(e) => setShown({ ...shown, [s]: e.target.checked })} />
                    <i style={{ background: STATUS_COLOR[s] }} /> {s}
                  </label>
                ))}
                <span className="muted">
                  <i className="ring" /> source
                </span>
                {cogTiles && (
                  <button className="link" onClick={() => setCogTiles(null)}>
                    Hide preview
                  </button>
                )}
              </div>
              {credits.length > 0 && (
                <div className="credits">
                  {credits.map((d) => (
                    <span key={d.id}>
                      {d.attribution ?? d.name} · {d.licence}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
          {toast && <div className="toast">{toast}</div>}
        </section>
      </main>
      <footer ref={setBottomSlot} />
    </div>
  );
}
