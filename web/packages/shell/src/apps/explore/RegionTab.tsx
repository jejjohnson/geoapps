import { api, type SourceRow } from "../../api/client";
import { NumberWithBadge, ProvenanceBadge } from "../../Provenance";
import type { ExplorerState } from "./state";
import { useLoad } from "./useLoad";

type Props = {
  state: ExplorerState;
  onSource: (row: SourceRow) => void;
};

/** A region: its sources, the ones monitoring keeps up with least first. */
export function RegionTab({ state, onSource }: Props) {
  const { region, t0, t1, sensors } = state;
  const { data: rows, error } = useLoad(
    region ? () => api.regionSources({ area: region, t0, t1, sensors }) : null,
    JSON.stringify([region, t0, t1, sensors]),
    region,
  );
  if (!region) return <p className="empty">Pick a region above, or open the map's view as one.</p>;
  if (error) return <p className="error">{error}</p>;
  if (!rows) return <p className="empty">Loading…</p>;
  if (!rows.length) return <p className="empty">No sources in this region.</p>;
  return (
    <ul className="list">
      {rows.map((r) => (
        <li key={r.id}>
          <div className="row spread">
            <button className="link" onClick={() => onSource(r)}>
              {r.name ?? `Source ${r.id}`}
            </button>
            <NumberWithBadge num={r.overdue} digits={1} unit="× overdue" />
          </div>
          <div className="muted">
            {r.last_look ? (
              <>
                Last clear look {r.last_look.at.slice(0, 10)} ({r.last_look.sensor}) <ProvenanceBadge kind={r.last_look.kind} />
              </>
            ) : (
              "No clear look in the window"
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
