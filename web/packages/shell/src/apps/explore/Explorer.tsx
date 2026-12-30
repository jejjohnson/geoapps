import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api, type BBox, type RegionOut } from "../../api/client";
import type { ShellContext } from "../../context";
import { geometryBounds } from "../../map/MapView";
import { count, sizeOfKind } from "../../text";
import { TimeBar } from "../../TimeBar";
import { addDays, toDay, type Days } from "../../time";
import { ExplorerPanel } from "./ExplorerPanel";
import { GlobeTab } from "./GlobeTab";
import { RegionTab } from "./RegionTab";
import { SourceView } from "./SourceView";
import { counted, decode, encode, looksPerMonth, open, presets, reachText, TAB_PARAM, type ExplorerState, type Size, type Zoom } from "./state";
import { useLoad } from "./useLoad";

const ZOOMS: Record<Zoom, string> = { globe: "Globe", region: "Region", source: "Source" };
const SIZES: Record<Size, string> = { small: "Smaller leaks", large: "Large leaks" };
// the view to come back to after a visit to another app
let left: ExplorerState | null = null;

const addressed = () => new URLSearchParams(window.location.search).get(TAB_PARAM) === "explore";

const within = (box: number[], [lon, lat]: number[]) =>
  lon! >= box[0]! && lon! <= box[2]! && lat! >= box[1]! && lat! <= box[3]!;

/** A box of about 200 km around a source, as the region routes take one. */
function boxAround([lon, lat]: [number, number]): string {
  return [lon - 1, Math.max(lat - 1, -90), lon + 1, Math.min(lat + 1, 90)].map((v) => v.toFixed(3)).join(",");
}

/** The Explorer: the globe, a region and a source under one time window, kept in the address (#99). */
export function Explorer({ shell }: { shell: ShellContext }) {
  const today = toDay(Date.now());
  const [state, setState] = useState<ExplorerState>(() =>
    addressed() || !left
      ? decode(window.location.search, today)
      : left,
  );
  const { zoom, region, source, t0, t1, size } = state;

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

  // the bar spans what was searched, or a year, and never shrinks: a drag would lose the days it passes
  const widest = useRef<Days>([addDays(today, -365), today]);
  const first = [t0, options?.searched_from ?? t0, widest.current[0]].sort()[0]!;
  const last = t1 > widest.current[1] ? t1 : widest.current[1];
  if (first !== widest.current[0] || last !== widest.current[1]) widest.current = [first, last];
  const range = widest.current;
  const atSource = zoom === "source";

  // which sensors see small leaks, and how weak a one each reaches by the plumes of the region (or, at a source of none, of its surroundings)
  const here = shell.sources.features.find((f) => f.id === source);
  const at = here?.geometry?.type === "Point" ? (here.geometry.coordinates as [number, number]) : null;
  const near = region ?? (atSource && at ? boxAround(at) : undefined);
  const asked = zoom !== "globe" && near ? near : null;
  const { data: reach, error: reachError } = useLoad(asked ? () => api.reach(asked) : null, String(asked), String(asked));
  const ready = options !== null && (!asked || reach !== null || reachError !== null);
  const searched = useMemo(() => options?.sensors ?? [], [options]);
  const sensors = useMemo(() => counted(state, reach, searched), [state, reach, searched]);
  const sized = zoom !== "globe" && !!reach?.sensors.some((r) => r.fine);
  // the kind most sources here are of, or the only one there is
  const measured = sizeOfKind(shell.kinds, reach?.event_kind ?? (shell.kinds.length === 1 ? shell.kinds[0]!.name : null));
  const counting = reachText(sensors, size, reach, searched, measured);
  const viewed = useMemo(() => ({ ...state, sensors }), [state, sensors]);

  const { data: weeks, error: weeksError } = useLoad(
    ready ? () => api.explorerWeeks({ t0: range[0], t1: range[1], sensors, area: zoom === "region" ? region : undefined, source: atSource ? source : undefined }) : null,
    JSON.stringify([range, sensors, zoom, region, source, ready]),
    JSON.stringify([zoom, region, source]),
  );
  const months = useMemo(() => looksPerMonth(weeks ?? [], range), [weeks, range]);
  const [searching, setSearching] = useState(false);
  const { data: listed, error: notListed } = useLoad(() => api.satellites(), "");
  const satellites = useMemo(() => listed ?? [], [listed]);
  const pictured = satellites.some((s) => s.on_map && s.kind === "scenes");

  const { selectSource, focus, sources } = shell;
  const showSource = useCallback(
    (id: number) => {
      selectSource(id);
      const at = sources.features.find((f) => f.id === id)?.geometry;
      if (at?.type !== "Point") return;
      // near enough to see the site in a satellite image, or else what lies around it
      const [lon, lat] = at.coordinates as [number, number];
      const half = pictured ? 0.03 : 0.4;
      focus([lon - half, lat - half, lon + half, lat + half]);
    },
    [selectSource, focus, sources, pictured],
  );
  const showRegion = (area: string) => {
    const box = boxOf(area);
    if (box.length === 4 && box.every(Number.isFinite)) focus(box as BBox);
  };

  // a link lands on the map too: once, when what it names has loaded, unless the person moved on first
  const landed = useRef(false);
  useEffect(() => {
    if (landed.current || !options) return;
    if (zoom === "source" && source !== undefined) {
      if (!sources.features.length || !(listed || notListed)) return;
      showSource(source);
    } else if (zoom === "region" && region) {
      showRegion(region);
    }
    landed.current = true;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [options, sources, showSource, listed, notListed, zoom, region, source]);

  function openRegion(r: Pick<RegionOut, "area" | "bbox">) {
    go({ zoom: "region", region: r.area });
    focus(r.bbox as BBox);
  }
  // the same one while the region is: what draws the map's sources draws them again when it changes
  const openSource = useCallback(
    (id: number) => {
      showSource(id);
      go({ zoom: "source", region, source: id });
    },
    [showSource, go, region],
  );
  const regions = options?.regions ?? [];
  const regionName = region && (regions.find((r) => r.area === region)?.name ?? "Drawn box");
  const sourceName = source === undefined ? undefined : String(here?.properties?.name ?? `Source ${source}`);

  const chooseRegion = (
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
  );
  const chooseSensors = (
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
                // one with no catalog has no button, and stays as it was
                next.push(...sensors.filter((x) => !all.includes(x)));
              // none left would read as all of them, so the last one stays on
              if (next.length) change({ sensors: next.length === all.length && !sized ? [] : next });
            }}
          >
            {s}
          </button>
        );
      })}
    </div>
  );

  return (
    <div className="panel-body">
      <div className={`row seg-row ${zoom === "globe" ? "" : "zooms"}`} role="tablist" aria-label="Zoom">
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
            <button
              className="link"
              disabled={zoom === "region"}
              onClick={() => {
                go({ zoom: "region", region, source });
                showRegion(region!);
              }}
            >
              {regionName}
            </button>
          </>
        )}
        {atSource && <> › {sourceName}</>}
      </nav>
      {sized && (
        <div className="row seg-row" role="group" aria-label="Leaks to look for">
          {(Object.keys(SIZES) as Size[]).map((k) => {
            const on = size === k && !state.sensors.length;
            return (
              <button key={k} className={on ? "seg on" : "seg"} aria-pressed={on} onClick={() => change({ size: k, sensors: [] })}>
                {SIZES[k]}
              </button>
            );
          })}
        </div>
      )}
      {(error ?? reachError ?? weeksError) && <p className="error">{error ?? reachError ?? weeksError}</p>}
      {options && !options.sensors.length && (
        <p className="empty">
          No coverage counted yet. Configure a catalog in <code>geoapps.toml</code> and run the <code>coverage</code> step.
        </p>
      )}
      {zoom === "globe" && chooseSensors}
      {zoom === "globe" && chooseRegion}
      {zoom === "globe" && (
        <GlobeTab shell={shell} state={state} size={measured} regions={regions} onRegion={openRegion} onStat={(stat) => change({ stat })} />
      )}
      {zoom === "region" && (
        <RegionTab
          key={region}
          shell={shell}
          state={viewed}
          ready={ready}
          reach={reach}
          size={measured}
          counting={counting}
          searched={searched}
          satellites={satellites}
          onSource={openSource}
          onStat={(stat) => change({ stat })}
          onMonitored={(area) => {
            setAreas((n) => n + 1);
            go({ zoom: "region", region: area });
          }}
        />
      )}
      {atSource && ready && (
        <SourceView
          shell={shell}
          id={source!}
          region={near}
          window={[t0, t1]}
          sensors={sensors}
          reach={reach}
          searchedFrom={options?.searched_from ?? null}
          counting={counting}
          satellites={satellites}
          onMap={!searching}
          onSource={openSource}
        />
      )}
      {zoom !== "globe" && (
        <details>
          <summary>{zoom === "region" ? "Another region, or other satellites" : "Other satellites"}</summary>
          <div className="folded">
            {zoom === "region" && chooseRegion}
            {chooseSensors}
          </div>
        </details>
      )}
      {atSource && (
        <details onToggle={(e) => setSearching(e.currentTarget.open)}>
          <summary>Search a public catalog here</summary>
          {searching && (
            <div className="folded">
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
            </div>
          )}
        </details>
      )}
      {shell.bottomSlot &&
        createPortal(
          <TimeBar
            months={months}
            counts={(n) => count(Number(n.toFixed(1)), "clear look")}
            caption={atSource ? "Clear looks at the source per month" : "Clear looks a place gets per month, on average"}
            note="Most are judged by the cloud cover of the whole scene."
            looks
            range={range}
            value={[t0, t1]}
            presets={presets(today)}
            onChange={([a, b]) => change({ t0: a, t1: b })}
          />,
          shell.bottomSlot,
        )}
    </div>
  );
}
