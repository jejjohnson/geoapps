import { useEffect, useMemo, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { api, type AvailableOut, type BBox, type FeatureCollection, type SatelliteOut, type SatellitePassOut } from "../../api/client";
import type { MapStage, ShellContext, TileLayer } from "../../context";
import { DayInput } from "../../DayInput";
import { addDays, toDay } from "../../time";
import { Strip } from "./Strip";
import {
  byGroup, frameAt, frameCount, frameIndex, frameTiles, hasMoved, inFocus, MOST_DRAWN, nearestPass, presets, summary, timeText, tooWide,
  type Days,
} from "./view";

type Answer = { has?: AvailableOut; error?: string };
type View = {
  /** The satellite that is open, or null for all of them. */
  open: string | null;
  window: Days;
  /** The box searched, or null until the map says what it shows. */
  box: BBox | null;
  /** The moment on show, kept from one satellite to the next; null follows the newest. */
  at: number | null;
};
// the view to come back to after a visit to another app
let left: View | null = null;

const NONE: FeatureCollection = { type: "FeatureCollection", features: [] };

/** The Satellites app: what each satellite has over the map's view in a window, then one of them. */
export function SatellitesPanel({ shell }: { shell: ShellContext }) {
  const { bounds, setStage, focus, zoom } = shell;
  const today = toDay(Date.now());
  const [view, setView] = useState<View>(() => left ?? { open: null, window: presets(today)[1]!.window, box: null, at: null });
  useEffect(() => {
    left = view;
  }, [view]);
  const change = (part: Partial<View>) => setView((v) => ({ ...v, ...part }));
  const { open, window, box, at } = view;
  const [from, to] = window;

  const [satellites, setSatellites] = useState<SatelliteOut[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.satellites().then(setSatellites, (e) => setError(String(e)));
  }, []);
  useEffect(() => {
    if (!box && bounds) change({ box: bounds });
  }, [box, bounds]);

  // ── every satellite is asked at once, and answers when it can ─────────────
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const wide = box !== null && tooWide(box);
  const place = box?.join(",");
  useEffect(() => {
    setAnswers({});
    if (!satellites || !box) return;
    let stale = false;
    const answer = (name: string, a: Answer) => !stale && setAnswers((all) => ({ ...all, [name]: a }));
    // once the dates are still: each change asks a dozen catalogs
    const timer = setTimeout(() => {
      for (const { name, kind } of satellites) {
        if (wide && kind === "scenes") continue;
        api.available(name, { bbox: box, t0: from, t1: to }).then(
          (has) => answer(name, { has }),
          (e) => answer(name, { error: e instanceof Error ? e.message : String(e) }),
        );
      }
    }, 300);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [satellites, place, from, to]);

  // ── what is on show ───────────────────────────────────────────────────────
  const satellite = satellites?.find((s) => s.name === open);
  const { has, error: failed } = (satellite && answers[satellite.name]) ?? {};
  // the newest, but a day's image is only whole once the day is over
  const moment = at ?? (satellite?.whole_days ? Date.now() - 86_400_000 : Infinity);
  const pass = has && nearestPass(has.passes, moment);
  const frames = has ? frameCount(has.spans) : 0;
  const frame = frames ? frameIndex(has!.spans, moment) : null;
  const time = frame === null ? null : frameAt(has!.spans, frame);

  // a dragged slider passes many frames: only the one it rests on is asked for
  const [rested, setRested] = useState<number | null>(null);
  useEffect(() => {
    const timer = setTimeout(() => setRested(time), 150);
    return () => clearTimeout(timer);
  }, [time]);

  const stage = useMemo<MapStage>(() => {
    const tiles: TileLayer[] = [];
    if (satellite?.tiles && rested !== null) tiles.push({ id: satellite.name, tiles: frameTiles(satellite, rested), maxzoom: satellite.max_zoom });
    const scenes = (pass?.scenes ?? []).filter((s) => s.footprint);
    for (const s of scenes.slice(0, MOST_DRAWN)) if (s.tilejson) tiles.push({ id: s.id, tilejson: s.tilejson, maxzoom: 24 });
    const outlines: FeatureCollection = {
      type: "FeatureCollection",
      features: scenes.map((s, id) => ({ type: "Feature", id, geometry: s.footprint, properties: { open: s.tilejson !== null, label: s.id } })),
    };
    const marks: FeatureCollection = {
      type: "FeatureCollection",
      features: shell.sources.features.map(({ type, id, geometry, properties }) => ({ type, id, geometry, properties: { label: properties?.name } })),
    };
    return { cells: NONE, marks, outlines, origin: null, dots: NONE, tiles, onPick: () => undefined };
  }, [satellite, rested, pass, shell.sources]);
  useEffect(() => setStage(stage), [stage, setStage]);
  useEffect(() => () => setStage(null), [setStage]);

  if (error) return <Body><p className="error">{error}</p></Body>;
  if (!satellites) return <Body><p className="empty">Loading…</p></Body>;
  if (!satellites.length)
    return (
      <Body>
        <p className="empty">
          No satellites configured. Copy the <code>[[satellites]]</code> entries, and the <code>[[sources]]</code> they name, from <code>geoapps.toml.example</code> into <code>geoapps.toml</code>.
        </p>
      </Body>
    );

  const moved = bounds !== null && box !== null && hasMoved(box, bounds);
  const search = (
    <button className="btn" disabled={!moved} onClick={() => change({ box: bounds })}>
      {moved ? "Search this view" : "Showing this view"}
    </button>
  );

  return (
    <Body>
      {!satellite && (
        <>
          <div>
            <h2 className="title">Satellites</h2>
            <p className="muted summary">What each one has over this view, from its public catalog. Nothing is downloaded.</p>
          </div>
          {search}
          {wide && <p className="hint">Zoom in to a place and search again to list the scenes over it. The whole-Earth images below work at any zoom.</p>}
          {byGroup(satellites).map(([group, members]) => (
            <section key={group}>
              <h3 className="sat-group">{group}</h3>
              <ul className="groups">
                {members.map((s) => {
                  const a = answers[s.name];
                  const skipped = wide && s.kind === "scenes";
                  return (
                    <li key={s.name}>
                      <button disabled={skipped} onClick={() => change({ open: s.name })}>
                        <span>
                          {s.name} <small className="muted">{s.about}</small>
                        </span>
                        <span className="num muted" title={a?.error}>
                          {skipped ? "zoom in" : a?.error ? "no answer" : a?.has ? summary(s, a.has) : "…"}
                        </span>
                        {a?.has?.in_view && <Strip has={a.has} window={window} />}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </>
      )}

      {satellite && (
        <>
          <nav className="crumbs" aria-label="Breadcrumb">
            <button className="link" onClick={() => change({ open: null })}>
              All satellites
            </button>
            {" › "}
            {satellite.name}
          </nav>
          <div>
            <h2 className="title">{satellite.name}</h2>
            <p className="muted summary">{satellite.about}</p>
          </div>
          {search}
          {failed && <p className="error">{failed}</p>}
          {!failed && !has && <p className="empty">{wide && satellite.kind === "scenes" ? "Zoom in to a place and search again." : "Asking its catalog…"}</p>}
          {has && !has.in_view && <p className="empty">This satellite stays over one spot and cannot see this place. Move the map, or pick another.</p>}
          {has?.in_view && !pass && frame === null && <p className="empty">Nothing over this view in this window. Try more days.</p>}
          {has && pass && <Pass has={has} pass={pass} onPick={(t) => change({ at: t })} />}
          {has && frame !== null && time !== null && (
            <>
              <Stepper
                noun="image"
                earlier={frame > 0 ? () => change({ at: frameAt(has.spans, frame - 1) }) : undefined}
                later={frame < frames - 1 ? () => change({ at: frameAt(has.spans, frame + 1) }) : undefined}
              >
                <strong className="num">{timeText(time, satellite.whole_days)}</strong>
              </Stepper>
              {bounds && zoom !== null && zoom > satellite.max_zoom + 1 && (
                <button className="btn" onClick={() => focus(inFocus(bounds, satellite.max_zoom))}>
                  Zoom out until it is sharp
                </button>
              )}
              <p className="hint">
                {satellite.whole_days ? "Day" : "Image"} {(frame + 1).toLocaleString()} of {frames.toLocaleString()} in this window. Dark stripes or gaps are where nothing was seen.
              </p>
            </>
          )}
        </>
      )}

      {satellite && shell.mapSlot &&
        createPortal(
          <div className="legend stage-legend sat-legend">
            {pass && <span>Outlines: {satellite.name} scenes</span>}
            {shell.sources.features.length > 0 && <span>Dots: known sources</span>}
            <span className="muted">{satellite.credit}</span>
          </div>,
          shell.mapSlot,
        )}
      {shell.bottomSlot &&
        createPortal(
          <section className="timebar" aria-label="Time window">
            <div className="tb-controls">
              <DayInput label="From" day={from} min="1980-01-01" max={today} onPick={(d) => change({ window: [d, d < to ? to : addDays(d, 1)] })} />
              <DayInput label="to" day={addDays(to, -1)} min="1980-01-01" max={today} onPick={(d) => change({ window: [d < from ? d : from, addDays(d, 1)] })} />
              {presets(today).map((p) => {
                const on = p.window[0] === from && p.window[1] === to;
                return (
                  <button key={p.label} className={`btn ${on ? "btn-on" : ""}`} aria-pressed={on} onClick={() => change({ window: p.window })}>
                    {p.label}
                  </button>
                );
              })}
            </div>
            {has && pass && <Strip has={has} window={window} at={pass.t} onPick={(t) => change({ at: t })} />}
            {has && frame !== null && time !== null && (
              <input
                className="sat-slider"
                type="range"
                min={0}
                max={frames - 1}
                value={frame}
                aria-label="Image"
                aria-valuetext={timeText(time, satellite!.whole_days)}
                onChange={(e) => change({ at: frameAt(has.spans, Number(e.target.value)) })}
              />
            )}
          </section>,
          shell.bottomSlot,
        )}
    </Body>
  );
}

const Body = ({ children }: { children: ReactNode }) => <div className="panel-body">{children}</div>;

function Stepper({ noun, earlier, later, children }: { noun: string; earlier?: () => void; later?: () => void; children: ReactNode }) {
  return (
    <div className="row spread">
      <button className="btn step" aria-label={`Earlier ${noun}`} disabled={!earlier} onClick={earlier}>
        ‹
      </button>
      <div className="reading">{children}</div>
      <button className="btn step" aria-label={`Later ${noun}`} disabled={!later} onClick={later}>
        ›
      </button>
    </div>
  );
}

type PassProps = {
  has: AvailableOut;
  pass: SatellitePassOut;
  onPick: (t: number) => void;
};

/** One overpass: its time and cloud, its pixels or small pictures, and the others in the window. */
function Pass({ has, pass, onPick }: PassProps) {
  const { passes } = has;
  const i = passes.indexOf(pass);
  // newest first, so earlier is further down
  const to = (p: SatellitePassOut | undefined) => p && (() => onPick(Date.parse(p.t)));
  const onMap = pass.scenes.some((s) => s.tilejson);
  const pictures = pass.scenes.filter((s) => s.preview);
  return (
    <>
      <Stepper noun="pass" earlier={to(passes[i + 1])} later={to(passes[i - 1])}>
        <strong className="num">{timeText(Date.parse(pass.t))}</strong>
        <span className="muted">
          {pass.cloud === null ? "cloud not given" : `${Math.round(pass.cloud)} % cloud`} · {pass.scenes.length} {pass.scenes.length === 1 ? "scene" : "scenes"}
        </span>
      </Stepper>
      {onMap && pass.scenes.length > MOST_DRAWN && <p className="hint">The map draws the first {MOST_DRAWN} scenes. Zoom in and search again for the rest.</p>}
      {!onMap && (
        <p className="hint">
          Its catalog serves no map tiles, so the map shows the outlines{pictures.length ? ", and the pictures are the catalog's own previews" : " only"}.
        </p>
      )}
      {!onMap && (
        <div className="sat-pictures">
          {pictures.slice(0, 6).map((s) => (
            <a key={s.id} href={s.preview!} target="_blank" rel="noopener noreferrer" title={s.id}>
              <img src={s.preview!} alt={`Preview of ${s.id}`} loading="lazy" onError={(e) => (e.currentTarget.parentElement!.hidden = true)} />
            </a>
          ))}
        </div>
      )}
      <ul className="groups sat-passes">
        {passes.map((p) => (
          <li key={p.t} className={p === pass ? "sel" : undefined}>
            <button aria-pressed={p === pass} onClick={to(p)}>
              <span className="num">{timeText(Date.parse(p.t))}</span>
              <span className="num muted">{p.cloud === null ? "" : `${Math.round(p.cloud)} % cloud`}</span>
            </button>
          </li>
        ))}
      </ul>
      {has.more && <p className="hint">Only the newest scenes are listed. Shorten the window or zoom in to see older ones.</p>}
    </>
  );
}
