import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { BBox, DatasetOut, Feature, FeatureCollection } from "../../api/client";
import type { MapStage, ShellContext, StagePick } from "../../context";
import { Credits } from "../../Credits";
import { geometryBounds } from "../../map/MapView";
import { count, dayText, inDigits, sharedSize, sizeName, sizeText, type Size } from "../../text";
import { TimeBar } from "../../TimeBar";
import { addDays, toDay } from "../../time";
import { FilterBox } from "./FilterBox";
import { SizeChart } from "./SizeChart";
import { SourceRecord } from "./SourceRecord";
import {
  activeSources, around, barRange, groupLabel, groups, hexagons, kept, nearest, perMonth, plumesOf, presets, ranked, relativeSize, showing, sourcesOf, within,
  type Active, type Days, type Grouping, type Hidden, type Order,
} from "./view";

/** How many sources a country or basin numbers on the map and lists, before asking for more. */
const TOP = 20;
const GROUPS_SHOWN = 8;
const HEXAGON_PX = 11;
// one hue, light to dark: the more sources, the darker
const STEPS = [
  { from: 1, color: "#f0bfd1" },
  { from: 2, color: "#e08cab" },
  { from: 5, color: "#c95583" },
  { from: 10, color: "#a81e57" },
  { from: 25, color: "#6d0f38" },
];

/** Of a source on the map, by how many times the typical size its mean is. */
const markRadius = (relative: number | null) => (relative === null ? 9 : Math.min(26, 9 + Math.sqrt(relative) / 1.4));
const collection = (features: Feature[]): FeatureCollection => ({ type: "FeatureCollection", features });
const boxAround = (active: Active[]) => geometryBounds(active.map((a) => ({ type: "Point", coordinates: a.source.at }))) as BBox | null;

type View = {
  by: Grouping;
  /** The country or basin that is open, or null for the world. */
  group: string | null;
  /** The window, or null until someone moves it: then it follows the newest plume. */
  window: Days | null;
  order: Order;
  hidden: Hidden;
  /** Whether the plumes with no source are drawn too. */
  loose: boolean;
};
// the view to come back to after a visit to another app
let left: View = {
  by: "country",
  group: null,
  window: null,
  order: "size",
  hidden: { statuses: ["rejected"], sectors: [], sensors: [] },
  loose: false,
};

/** The Sources app: the world, a country or a basin, and a source, one at a time under one time window. */
export function SourcePanel({ shell }: { shell: ShellContext }) {
  const { setStage, selectSource, setSelected, focus, selectedSourceId, selectedId, zoom } = shell;
  const [view, setView] = useState(left);
  useEffect(() => {
    left = view;
  }, [view]);
  const change = useCallback((part: Partial<View>) => setView((v) => ({ ...v, ...part })), []);
  const [shown, setShown] = useState(TOP);
  const [allGroups, setAllGroups] = useState(false);
  const [allOutlines, setAllOutlines] = useState(false);
  const { by, group, order, hidden, loose } = view;
  // a full record still leaves out the rejected plumes, unless someone asked for them
  const rejected = hidden.statuses.filter((s) => s === "rejected");

  // ── what the window holds ─────────────────────────────────────────────────
  const sources = useMemo(() => sourcesOf(shell.sources.features, shell.kinds), [shell.sources, shell.kinds]);
  const size = useMemo(() => sharedSize([...sources.values()].map((s) => s.size)), [sources]);
  const everyPlume = useMemo(() => plumesOf(shell.detections.features), [shell.detections]);
  const plumes = useMemo(() => kept(everyPlume, sources, hidden), [everyPlume, sources, hidden]);
  const range = useMemo(() => barRange(everyPlume, toDay(Date.now())), [everyPlume]);
  const windows = useMemo(() => (range ? presets(everyPlume, range) : []), [everyPlume, range]);
  const days = view.window ?? windows[0]?.window ?? null;
  const [from, to] = days ?? ["", ""];
  const current = useMemo(() => (from ? within(plumes, [from, to]) : []), [plumes, from, to]);
  const active = useMemo(() => activeSources(current, sources), [current, sources]);
  const inGroup = useMemo(() => (group === null ? [] : ranked(active.filter((a) => a.source[by] === group), order)), [active, group, by, order]);
  const source = selectedSourceId === null ? undefined : sources.get(selectedSourceId);
  const level = source ? "source" : group !== null ? "group" : "world";
  const own = useMemo(() => active.find((a) => a.source.id === source?.id)?.plumes ?? [], [active, source]);
  // the plume picked, or the newest in the window
  const plume = own.find((p) => p.id === selectedId) ?? own.at(-1);
  const free = useMemo(() => (loose ? current.filter((p) => p.source === null) : []), [loose, current]);
  const months = useMemo(() => {
    if (!range) return [];
    const here = (p: (typeof plumes)[number]) => {
      const s = p.source === null ? undefined : sources.get(p.source);
      if (source) return s === source;
      return s ? group === null || s[by] === group : loose && group === null;
    };
    return perMonth(plumes.filter(here), range);
  }, [plumes, range, sources, source, group, by, loose]);

  // ── moving between the levels ─────────────────────────────────────────────
  const openWorld = useCallback(() => {
    selectSource(null);
    change({ group: null });
    const box = boxAround(active);
    if (box) focus(box);
  }, [selectSource, change, focus, active]);
  const openGroup = useCallback(
    (to: string) => {
      selectSource(null);
      setShown(TOP);
      change({ group: to });
      const inside = active.filter((a) => a.source[by] === to);
      const box = boxAround(inside) ?? geometryBounds([...sources.values()].filter((s) => s[by] === to).map((s) => ({ type: "Point", coordinates: s.at })));
      if (box) focus(box as BBox);
    },
    [selectSource, change, focus, active, sources, by],
  );
  const openSource = useCallback(
    (id: number) => {
      setAllOutlines(false);
      setSelected(null);
      selectSource(id);
    },
    [setSelected, selectSource],
  );
  // a source opened from anywhere (another app, the find box) has its own group above it
  useEffect(() => {
    if (source && source[by] !== group) change({ group: source[by] });
  }, [source, by, group, change]);
  // and a plume of it picked there is shown: once, so the window and filters can then move off it
  const opened = useRef<number | null>(null);
  useEffect(() => {
    if (!source) opened.current = null;
    if (!source || !days || opened.current === source.id) return;
    opened.current = source.id;
    const picked = everyPlume.find((p) => p.id === selectedId);
    if (picked?.source !== source.id) return;
    const window = around(days, picked.t);
    change({ hidden: showing(hidden, picked, source), ...(window === days ? {} : { window }) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source?.id, everyPlume]);
  // the map frames the plume shown, with its source
  const plumeId = plume?.id;
  useEffect(() => {
    if (!source || !plume) return;
    const box = geometryBounds([plume.geometry, { type: "Point", coordinates: source.at }]);
    if (box) focus(box);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source?.id, plumeId, focus]);

  // ── the map ───────────────────────────────────────────────────────────────
  const cells = useMemo(() => (level === "world" ? hexagons(active, zoom ?? 1, HEXAGON_PX) : []), [level, active, zoom]);
  const onPick = useCallback(
    (pick: StagePick) => {
      if (pick.layer === "cells") {
        const hit = nearest(cells[pick.id]?.active ?? [], pick.at);
        if (hit) openGroup(hit.source[by]);
      } else if (pick.layer === "marks") openSource(pick.id);
      else setSelected(pick.id);
    },
    [cells, by, openGroup, openSource, setSelected],
  );
  const stage = useMemo<MapStage>(() => {
    const point = (id: number, at: [number, number], properties: Feature["properties"]): Feature => ({ type: "Feature", id, geometry: { type: "Point", coordinates: at }, properties });
    const drawn = allOutlines ? own : plume ? [plume] : [];
    return {
      cells: collection(
        cells.map(({ ring, active: inside }, id) => ({
          type: "Feature",
          id,
          geometry: { type: "Polygon", coordinates: [ring] },
          properties: { color: STEPS.filter((s) => inside.length >= s.from).at(-1)!.color, label: count(inside.length, "source") },
        })),
      ),
      marks: collection(
        level === "group"
          ? inGroup.map((a, i) =>
              point(a.source.id, a.source.at, {
                label: `${a.source.name} · ${sizeText(a.mean, a.source.size)} · ${count(a.plumes.length, "plume")}`,
                ...(i < shown ? { rank: i + 1, radius: markRadius(relativeSize(a)) } : {}),
              }),
            )
          : [],
      ),
      outlines: collection(
        drawn.map((p) => ({ type: "Feature", id: p.id, geometry: p.geometry, properties: { selected: p === plume, label: `${toDay(p.t)} · ${sizeText(p.size, source?.size ?? null)}` } })),
      ),
      origin: source && level === "source" ? source.at : null,
      dots: collection(level === "world" ? free.flatMap((p) => dotOf(p)) : []),
      onPick,
    };
  }, [cells, level, inGroup, shown, allOutlines, own, plume, source, free, onPick]);
  useEffect(() => setStage(stage), [stage, setStage]);
  useEffect(() => () => setStage(null), [setStage]);

  if (!range || !days)
    return (
      <div className="panel-body">
        <p className="empty">No plumes yet. Import some from the Jobs tab.</p>
      </div>
    );

  const hasBasins = [...sources.values()].some((s) => s.basin);
  const windowText = `${from} to ${toDay(Date.parse(to) - 1)}`;
  const listed = groups(active, by);
  const nGroups = listed.filter((g) => g.group).length;
  const most = Math.max(1, ...listed.map((g) => g.n));

  return (
    <div className="panel-body">
      {level !== "world" && (
        <nav className="crumbs" aria-label="Breadcrumb">
          <button className="link" onClick={openWorld}>
            World
          </button>
          {" › "}
          <button className="link" disabled={level === "group"} onClick={() => openGroup(group!)}>
            {groupLabel(by, group ?? "")}
          </button>
          {source && <> › {source.name}</>}
        </nav>
      )}

      {level === "world" && (
        <>
          <Heading title={count(active.length, "source")} below={`${count(current.length - current.filter((p) => p.source === null).length, "plume")}, ${windowText}`} />
          <Choice
            label="Group the sources by"
            options={{ country: "By country", basin: "By basin" }}
            value={by}
            disabled={hasBasins ? undefined : { basin: "No basins yet: import them with the import_reference_areas step in Jobs" }}
            onChange={(to) => {
              setAllGroups(false);
              change({ by: to });
            }}
          />
          <ol className="groups">
            {(allGroups ? listed : listed.filter((g, i) => i < GROUPS_SHOWN || !g.group)).map((g) => (
              <li key={g.group}>
                <button onClick={() => openGroup(g.group)}>
                  <span className={g.group ? "ellipsis" : "ellipsis muted"}>{groupLabel(by, g.group)}</span>
                  <span className="num">{g.n.toLocaleString()}</span>
                  <i style={{ width: `${(100 * g.n) / most}%` }} />
                </button>
              </li>
            ))}
          </ol>
          {nGroups > GROUPS_SHOWN && (
            <button className="link" onClick={() => setAllGroups(!allGroups)}>
              {allGroups ? "Show fewer" : `Show all ${nGroups} ${by === "basin" ? "basins" : "countries"}`}
            </button>
          )}
          {loose && <p className="hint">Grey dots: {count(free.length, "plume")} with no source.</p>}
        </>
      )}

      {level === "group" && (
        <>
          <Heading title={`${groupLabel(by, group!)}: ${count(inGroup.length, "source")}`} below={`${count(inGroup.reduce((n, a) => n + a.plumes.length, 0), "plume")}, ${windowText}`} />
          <Choice label="Order" options={{ size: `Largest mean ${sizeName(size)}`, plumes: "Most plumes" }} value={order} onChange={(to) => change({ order: to })} />
          {inGroup.length === 0 && <p className="empty">No plumes from a source here in this window. Move the time bar, or change the filters.</p>}
          <ol className="ranks">
            {inGroup.slice(0, shown).map((a, i) => (
              <li key={a.source.id}>
                <button onClick={() => openSource(a.source.id)}>
                  <i className="num">{i + 1}</i>
                  <span>
                    <span className="ellipsis">{a.source.type}</span>
                    <small className="ellipsis">{a.source.name}</small>
                  </span>
                  <span className="num">
                    {sizeText(a.mean, a.source.size)}
                    <small>{count(a.plumes.length, "plume")}</small>
                  </span>
                </button>
              </li>
            ))}
          </ol>
          {inGroup.length > shown && (
            <button className="link" onClick={() => setShown(shown + TOP)}>
              Show {Math.min(TOP, inGroup.length - shown)} more of {(inGroup.length - shown).toLocaleString()} (small dots on the map)
            </button>
          )}
        </>
      )}

      {source && (
        <>
          <Heading title={source.type} below={[source.name, source.sector, groupLabel("country", source.country), source.basin].filter(Boolean).join(" · ")} />
          {plume ? (
            <>
              <div className="row spread">
                <button className="btn step" aria-label="Earlier plume" disabled={plume === own[0]} onClick={() => setSelected(own[own.indexOf(plume) - 1]!.id)}>
                  ‹
                </button>
                <div className="reading">
                  <strong className="num">
                    {sizeText(plume.size, source.size)}
                    {plume.size !== null && plume.sigma !== null && ` ± ${inDigits(plume.sigma, source.size)}`}
                  </strong>
                  <span className="muted">
                    {toDay(plume.t)}, {plume.sensor}
                  </span>
                  <span className={`pill pill-${plume.status}`}>{plume.status}</span>
                </div>
                <button className="btn step" aria-label="Later plume" disabled={plume === own.at(-1)} onClick={() => setSelected(own[own.indexOf(plume) + 1]!.id)}>
                  ›
                </button>
              </div>
              <p className="hint">
                Plume {own.indexOf(plume) + 1} of {own.length} in this window
              </p>
              <SizeChart plumes={own} size={source.size} window={days} selected={plume.id} onPick={setSelected} />
              {own.length > 1 && (
                <button className={allOutlines ? "btn btn-on" : "btn"} aria-pressed={allOutlines} onClick={() => setAllOutlines(!allOutlines)}>
                  {allOutlines ? "Show only this outline" : `Show all ${own.length} outlines`}
                </button>
              )}
            </>
          ) : (
            <p className="empty">No plumes detected in this window. That can mean no clear view, so it does not show that the source stopped.</p>
          )}
          <FullRecord
            all={everyPlume.filter((p) => p.source === source.id && (p.status !== "rejected" || !rejected.length))}
            own={own.length}
            onOpen={(window) => change({ window, hidden: { statuses: rejected, sectors: [], sensors: [] } })}
          />
          <SourceRecord id={source.id} kinds={shell.kinds} onChanged={shell.changed} />
        </>
      )}

      {shell.mapSlot &&
        createPortal(
          <>
            <FilterBox
              plumes={everyPlume}
              sources={sources}
              hidden={hidden}
              loose={loose}
              onHide={(to) => change({ hidden: to })}
              onLoose={(to) => change({ loose: to })}
              onFind={openSource}
            />
            <Legend level={level} size={size} datasets={shell.datasets} />
          </>,
          shell.mapSlot,
        )}
      {shell.bottomSlot &&
        createPortal(
          <TimeBar
            months={months}
            counts={(n) => `${n.toLocaleString()} detected`}
            caption="Plumes detected per month"
            note={`A month with no plume can be one with no clear view. Newest plume: ${dayText(toDay(everyPlume.at(-1)!.t))}.`}
            range={range}
            value={days}
            presets={windows}
            onChange={(window) => change({ window })}
          />,
          shell.bottomSlot,
        )}
    </div>
  );
}

/** A plume with no source as a point: the middle of its outline's box. */
function dotOf(p: { id: number; geometry: Feature["geometry"] }): Feature[] {
  const box = geometryBounds(p.geometry);
  return box ? [{ type: "Feature", id: p.id, geometry: { type: "Point", coordinates: [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2] }, properties: {} }] : [];
}

function Heading({ title, below }: { title: string; below: string }) {
  return (
    <div>
      <h2 className="title">{title}</h2>
      <p className="muted summary">{below}</p>
    </div>
  );
}

function Choice<K extends string>({ label, options, value, disabled, onChange }: { label: string; options: Record<K, string>; value: K; disabled?: Partial<Record<K, string>>; onChange: (value: K) => void }) {
  return (
    <div className="row seg-row" role="group" aria-label={label}>
      {(Object.keys(options) as K[]).map((k) => (
        <button key={k} className={k === value ? "seg on" : "seg"} aria-pressed={k === value} disabled={disabled?.[k] !== undefined} title={disabled?.[k]} onClick={() => onChange(k)}>
          {options[k]}
        </button>
      ))}
    </div>
  );
}

/** A way to a source's whole record, when the window or the filters leave some of it out. */
function FullRecord({ all, own, onOpen }: { all: { t: number }[]; own: number; onOpen: (window: Days) => void }) {
  if (all.length <= own) return null;
  return (
    <button className="link" onClick={() => onOpen([toDay(all[0]!.t), addDays(toDay(all.at(-1)!.t), 1)])}>
      {count(all.length - own, "more plume")} outside this window or filtered out. Show the full record
    </button>
  );
}

function Legend({ level, size, datasets }: { level: "world" | "group" | "source"; size: Size; datasets: DatasetOut[] }) {
  return (
    <div className="legend stage-legend">
      {level === "world" && (
        <>
          <span>Sources per hexagon</span>
          <div className="ramp">
            {STEPS.map((s, i) => {
              const next = STEPS[i + 1]?.from;
              return (
                <span key={s.from}>
                  <i style={{ background: s.color }} />
                  {next === undefined ? `${s.from}+` : next - 1 > s.from ? `${s.from}–${next - 1}` : s.from}
                </span>
              );
            })}
          </div>
        </>
      )}
      {level === "group" && size && (
        <>
          <span>
            Mean {sizeName(size)}, {size.unit}
          </span>
          <div className="sizes">
            {[10, 100].map((relative) => (
              <span key={relative}>
                <i style={{ width: 2 * markRadius(relative), height: 2 * markRadius(relative) }} />
                {(relative * size.typical).toLocaleString()}
              </span>
            ))}
          </div>
        </>
      )}
      {level === "source" && (
        <span>
          <i className="ring" /> source, with a plume's outline
        </span>
      )}
      <Credits datasets={datasets} />
    </div>
  );
}
