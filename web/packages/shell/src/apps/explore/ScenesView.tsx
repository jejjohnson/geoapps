import { useEffect, useState } from "react";
import { api, type PassOut } from "../../api/client";
import type { ShellContext } from "../../context";
import { ProvenanceBadge } from "../../Provenance";
import type { ExplorerState } from "./state";
import { useLoad } from "./useLoad";

const LOOKS: Record<PassOut["looks"][number]["look"], string> = {
  plume: "a plume",
  undecided: "a plume to review",
  clear: "clear",
  cloudy: "cloudy over the source",
  likely_clear: "likely clear",
  likely_cloudy: "likely cloudy",
  unknown: "cloud not known",
};
const keyOf = (p: PassOut) => `${p.sensor} ${p.t}`;

/** The region's overpasses: footprints on the map, one at a time or all, and what each one saw. */
export function ScenesView({ shell: { setScenes }, state }: { shell: ShellContext; state: ExplorerState }) {
  const { region, t0, t1, sensors } = state;
  const { data: passes, error } = useLoad(
    region ? () => api.regionPasses({ area: region, t0, t1, sensors }) : null,
    JSON.stringify([region, t0, t1, sensors]),
    region,
  );
  const [only, setOnly] = useState<string | null>(null);
  const at = passes?.findIndex((p) => keyOf(p) === only) ?? -1;
  const one = passes?.[at];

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
      <p className="hint">Outlines are solid for the scenes we hold and dashed for the ones only a catalog lists.</p>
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
