import { useCallback, useEffect, useRef, useState } from "react";
import { api, type BBox, type RegionOut } from "../../api/client";
import type { ShellContext } from "../../context";
import { geometryBounds } from "../../map/MapView";
import { addDays, toDay } from "../../time";
import { ExplorerPanel } from "./ExplorerPanel";
import { GlobeTab } from "./GlobeTab";
import { RegionTab } from "./RegionTab";
import { decode, encode, open, TAB_PARAM, type ExplorerState, type Zoom } from "./state";
import { TimeWindow } from "./TimeWindow";
import { useLoad } from "./useLoad";

const ZOOMS: Record<Zoom, string> = { globe: "Globe", region: "Region", source: "Source" };
// the view to come back to after a visit to another app
let left: ExplorerState | null = null;

const addressed = () => new URLSearchParams(window.location.search).get(TAB_PARAM) === "explore";

const within = (box: number[], [lon, lat]: number[]) =>
  lon! >= box[0]! && lon! <= box[2]! && lat! >= box[1]! && lat! <= box[3]!;

/** The Explorer: the globe, a region and a source under one time window, kept in the address (#99). */
export function Explorer({ shell }: { shell: ShellContext }) {
  const today = toDay(Date.now());
  const [state, setState] = useState<ExplorerState>(() =>
    addressed() || !left
      ? decode(window.location.search, today)
      : left,
  );
  const { zoom, region, source, t0, t1, sensors } = state;

  // the address follows the view: a zoom is a step back can undo, a drag is not
  const drawn = useRef<string | null>(null);
  useEffect(() => {
    const before = left;
    left = state;
    const place = JSON.stringify([zoom, region, source]);
    const step = drawn.current !== null && drawn.current !== place;
    drawn.current = place;
    if (encode(state) === window.location.search) return;
    if (step) {
      // the view being left keeps the window it had, even one dragged a moment ago
      if (before) window.history.replaceState(null, "", encode(before));
      window.history.pushState(null, "", encode(state));
      return;
    }
    // once the drag is still: a browser refuses a hundred changes of address in a few seconds
    const timer = setTimeout(() => window.history.replaceState(null, "", encode(state)), 200);
    return () => clearTimeout(timer);
  }, [state, zoom, region, source]);
  useEffect(() => {
    const back = () => {
      if (addressed()) setState(decode(window.location.search, toDay(Date.now())));
    };
    window.addEventListener("popstate", back);
    return () => {
      window.removeEventListener("popstate", back);
      // another app has no address of its own, and back returns here
      window.history.pushState(null, "", window.location.pathname);
    };
  }, []);

  const go = useCallback((to: Parameters<typeof open>[1]) => setState((s) => open(s, to)), []);
  const change = (part: Partial<ExplorerState>) => setState((s) => ({ ...s, ...part }));

  const [areas, setAreas] = useState(0); // counts the areas made here, to read the options again
  const { data: options, error } = useLoad(api.explorerOptions, `options ${areas}`);
  const boxOf = (area: string) => options?.regions.find((r) => r.area === area)?.bbox ?? area.split(",").map(Number);

  // a source clicked on the map opens here, under the region it is in if that one is open
  const { sourcePick } = shell;
  const picked = useRef(sourcePick);
  useEffect(() => {
    if (!sourcePick || sourcePick === picked.current) return;
    picked.current = sourcePick;
    const at = shell.sources.features.find((f) => f.id === sourcePick.id)?.geometry;
    setState((s) => {
      const inside = s.region && at?.type === "Point" && within(boxOf(s.region), at.coordinates as number[]);
      return open(s, { zoom: "source", region: inside ? s.region : undefined, source: sourcePick.id });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourcePick]);

  // the slider spans a year, and never shrinks: a drag would lose the days it passes
  const widest = useRef<[string, string]>([addDays(today, -365), today]);
  if (t0 < widest.current[0]) widest.current = [t0, widest.current[1]];
  if (t1 > widest.current[1]) widest.current = [widest.current[0], t1];
  const range = widest.current;
  const atSource = zoom === "source";
  const { data: weeks, error: weeksError } = useLoad(
    () => api.explorerWeeks({ t0: range[0], t1: range[1], sensors, area: zoom === "region" ? region : undefined, source: atSource ? source : undefined }),
    JSON.stringify([range, sensors, zoom, region, source]),
    JSON.stringify([zoom, region, source]),
  );

  // a link lands on the map too: once, when what it names has loaded
  const landed = useRef(false);
  useEffect(() => {
    if (landed.current || !options || !shell.sources.features.length) return;
    landed.current = true;
    if (zoom === "source" && source !== undefined) {
      shell.selectSource(source);
    } else if (zoom === "region" && region) {
      const box = boxOf(region);
      if (box.length === 4 && box.every(Number.isFinite)) shell.focus(box as BBox);
    }
  }, [options, shell, zoom, region, source]);

  function openRegion(r: Pick<RegionOut, "area" | "bbox">) {
    go({ zoom: "region", region: r.area });
    shell.focus(r.bbox as BBox);
  }
  function openSource(id: number) {
    shell.selectSource(id);
    go({ zoom: "source", region, source: id });
  }
  const regions = options?.regions ?? [];
  const regionName = region && (regions.find((r) => r.area === region)?.name ?? "Drawn box");
  const here = shell.sources.features.find((f) => f.id === source);
  const sourceName = source === undefined ? undefined : String(here?.properties?.name ?? `Source ${source}`);

  return (
    <div className="panel-body">
      <div className="row seg-row" role="tablist" aria-label="Zoom">
        {(Object.keys(ZOOMS) as Zoom[]).map((z) => (
          <button
            key={z}
            role="tab"
            aria-selected={zoom === z}
            className={zoom === z ? "seg on" : "seg"}
            disabled={z === "source" && source === undefined}
            title={z === "source" && source === undefined ? "Pick a source on the map or in a region" : undefined}
            onClick={() => go({ zoom: z, region, source })}
          >
            {ZOOMS[z]}
          </button>
        ))}
      </div>
      <nav className="crumbs" aria-label="Breadcrumb">
        <button className="link" disabled={zoom === "globe"} onClick={() => go({ zoom: "globe", region, source })}>
          World
        </button>
        {zoom !== "globe" && regionName && (
          <>
            {" › "}
            <button className="link" disabled={zoom === "region"} onClick={() => go({ zoom: "region", region, source })}>
              {regionName}
            </button>
          </>
        )}
        {atSource && <> › {sourceName}</>}
      </nav>
      <TimeWindow
        weeks={weeks ?? []}
        counts={atSource ? "Clear looks at the source" : "Clear looks a place gets on average"}
        range={range}
        value={[t0, t1]}
        today={today}
        onChange={(a, b) => change({ t0: a, t1: b })}
      />
      <div className="row wrap" role="group" aria-label="Sensors">
        {(options?.sensors ?? []).map((s) => {
          const all = options!.sensors;
          const on = !sensors.length || sensors.includes(s);
          return (
            <button
              key={s}
              className={`btn btn-small ${on ? "btn-on" : ""}`}
              aria-pressed={on}
              onClick={() => {
                const next = all.filter((x) => (x === s ? !on : !sensors.length || sensors.includes(x)));
                // none left would read as all of them, so the last one stays on
                if (next.length) change({ sensors: next.length === all.length ? [] : next });
              }}
            >
              {s}
            </button>
          );
        })}
      </div>
      {(error ?? weeksError) && <p className="error">{error ?? weeksError}</p>}
      {options && !options.sensors.length && (
        <p className="empty">
          No coverage counted yet. Configure a catalog in <code>geoapps.toml</code> and run the <code>coverage</code> step.
        </p>
      )}
      {zoom !== "source" && (
        <div className="row">
          <select
            className="input"
            aria-label="Region"
            value={regions.some((r) => r.area === region) ? region : ""}
            onChange={(e) => {
              const r = regions.find((x) => x.area === e.target.value);
              if (r) openRegion(r);
            }}
          >
            <option value="">{zoom === "region" && region ? "Drawn box" : "Open a region…"}</option>
            {regions.map((r) => (
              <option key={r.area} value={r.area}>
                {r.name}
                {r.monitored ? "" : " (reference)"}
              </option>
            ))}
          </select>
          <button
            className="btn"
            disabled={!shell.bounds}
            onClick={() => shell.bounds && go({ zoom: "region", region: shell.bounds.map((v) => v.toFixed(3)).join(",") })}
          >
            This view
          </button>
        </div>
      )}
      {zoom === "globe" && (
        <GlobeTab shell={shell} state={state} regions={regions} onRegion={openRegion} onStat={(stat) => change({ stat })} />
      )}
      {zoom === "region" && (
        <RegionTab
          key={region}
          shell={shell}
          state={state}
          searched={options?.sensors ?? []}
          onSource={openSource}
          onStat={(stat) => change({ stat })}
          onMonitored={(area) => {
            setAreas((n) => n + 1);
            go({ zoom: "region", region: area });
          }}
        />
      )}
      {atSource && (
        <ExplorerPanel
          key={source}
          config={shell.config}
          bounds={shell.bounds}
          window={[t0, t1]}
          onScenes={shell.setScenes}
          onPreview={shell.setCogTiles}
          onFocus={(f) => {
            const b = geometryBounds(f.geometry);
            if (b) shell.focus(b);
          }}
        />
      )}
    </div>
  );
}
