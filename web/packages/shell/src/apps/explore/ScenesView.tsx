import { useEffect, useMemo, useState } from "react";
import { api, type PassOut, type SatelliteOut } from "../../api/client";
import type { MapStage, ShellContext } from "../../context";
import { geometryBounds } from "../../map/MapView";
import { ProvenanceBadge } from "../../Provenance";
import { LOOKS, type ExplorerState } from "./state";
import { NO_FEATURES } from "./SourcesView";
import { RING, useImage } from "./useImage";
import { useLoad } from "./useLoad";

const keyOf = (p: PassOut) => `${p.sensor} ${p.t}`;

/** The region's overpasses: footprints on the map, one at a time or all, and what each one saw. */
export function ScenesView({ shell: { setScenes, setStage, sources }, state, satellites }: { shell: ShellContext; state: ExplorerState; satellites: SatelliteOut[] }) {
  const { region, t0, t1, sensors } = state;
  const { data: passes, error } = useLoad(
    region ? () => api.regionPasses({ area: region, t0, t1, sensors }) : null,
    JSON.stringify([region, t0, t1, sensors]),
    region,
  );
  const [only, setOnly] = useState<string | null>(null);
  const at = passes?.findIndex((p) => keyOf(p) === only) ?? -1;
  const one = passes?.[at];

  const box = useMemo(() => (one?.footprint ? geometryBounds(one.footprint) : null), [one]);
  const image = useImage(satellites, one ?? null, box);
  const { tiles } = image;
  // one with an image has the map to itself: the plumes would cover it
  const stage = useMemo<MapStage | null>(
    () =>
      one?.footprint && tiles.length
        ? {
            cells: NO_FEATURES,
            marks: { type: "FeatureCollection", features: sources.features.map((f) => ({ ...f, properties: { ring: true, color: RING, label: f.properties?.name } })) },
            outlines: { type: "FeatureCollection", features: [{ type: "Feature", id: 0, geometry: one.footprint, properties: { open: true } }] },
            origin: null,
            dots: NO_FEATURES,
            tiles,
            onPick: () => undefined,
          }
        : null,
    [one, tiles, sources],
  );
  useEffect(() => setStage(stage), [stage, setStage]);
  useEffect(() => () => setStage(null), [setStage]);

  useEffect(() => {
    if (!passes) return;
    const features = (one ? [one] : passes).flatMap((p) =>
      p.footprint ? [{ type: "Feature" as const, id: null, geometry: p.footprint, properties: { held: p.held } }] : [],
    );
    setScenes({ type: "FeatureCollection", features });
    return () => setScenes({ type: "FeatureCollection", features: [] });
  }, [passes, one, setScenes]);

  if (error) return <p className="error">{error}</p>;
  if (!passes) return <p className="empty">Loading…</p>;
  if (!passes.length) return <p className="empty">No overpass in the window.</p>;
  const step = (by: number) => setOnly(keyOf(passes[Math.min(Math.max(at + by, 0), passes.length - 1)]!));
  return (
    <>
      <div className="row">
        <button className={`btn btn-small ${one ? "" : "btn-on"}`} aria-pressed={!one} onClick={() => setOnly(null)}>
          All {passes.length}
        </button>
        <button className="btn btn-small" disabled={at === 0} onClick={() => step(-1)}>
          Newer
        </button>
        <button className="btn btn-small" disabled={at === passes.length - 1} onClick={() => step(1)}>
          Older
        </button>
      </div>
      <p className="hint">Outlines are solid for the scenes we hold and dashed for the ones only a catalog lists. Tap a scene to see its image.</p>
      <ul className="list scenes">
        {passes.map((p) => (
          <li key={keyOf(p)} className={p === one ? "sel" : undefined}>
            <div className="row spread">
              <button className="link num" aria-pressed={p === one} onClick={() => setOnly(p === one ? null : keyOf(p))}>
                {p.t.slice(0, 16).replace("T", " ")} {p.sensor}
              </button>
              <ProvenanceBadge kind={p.held ? "held" : "catalog"} />
            </div>
            <div className="muted">
              {p.scene_cloud === null ? "Scene cloud not known" : `${p.scene_cloud.toFixed(0)} % cloud over the scene`}
              {!p.looks.length && "; no source under it"}
            </div>
            {p === one && satellites.length > 0 && (
              <div className="muted">
                {!image.satellite
                  ? `${p.sensor}'s catalog has no image to draw, so the map shows its outline.`
                  : image.loading
                    ? "Loading its image…"
                    : (image.error ?? (tiles.length ? `On the map. ${image.satellite.credit}` : "The catalog has no image of it."))}
              </div>
            )}
            {p.looks.map((k) => (
              <div key={k.source_id}>
                {k.source ?? `Source ${k.source_id}`}: {LOOKS[k.look]} <ProvenanceBadge kind={k.kind} restsOn={k.kind === "estimate" ? "the scene's cloud cover" : null} />
              </div>
            ))}
          </li>
        ))}
      </ul>
    </>
  );
}
