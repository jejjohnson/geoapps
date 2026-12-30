import { useCallback, useState } from "react";
import { api, type SatelliteOut, type Reach } from "../../api/client";
import type { ShellContext } from "../../context";
import type { Size } from "../../text";
import { NumberWithBadge } from "../../Provenance";
import { CellMap } from "./CellMap";
import { ScenesView } from "./ScenesView";
import { SourcesView } from "./SourcesView";
import { SourceTable } from "./SourceTable";
import type { ExplorerState } from "./state";
import { useLoad } from "./useLoad";

const VIEWS = { sources: "Sources", statistics: "Statistics", scenes: "Scenes" };

type Props = {
  shell: ShellContext;
  /** The view, naming the sensors that count. */
  state: ExplorerState;
  /** Whether those are known: the region's plumes say which sensors see small leaks. */
  ready: boolean;
  reach: Reach | null;
  /** How a detection limit is read. */
  size: Size;
  /** Which satellites count, in a line. */
  counting: string;
  /** The sensors whose catalogs were searched: the ones that can be switched on. */
  searched: string[];
  satellites: SatelliteOut[];
  onSource: (id: number) => void;
  onStat: (stat: string) => void;
  /** The region is an area of ours now. */
  onMonitored: (area: string) => void;
};

/** A region: which of its sources were seen, how well it is seen and what monitors it, or its overpasses. */
export function RegionTab({ shell, state, ready, reach, size, counting, searched, satellites, onSource, onStat, onMonitored }: Props) {
  const { region, t0, t1, sensors, stat } = state;
  const [view, setView] = useState<keyof typeof VIEWS>("sources");
  const [picked, setPicked] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // the switches as last saved here, before the region is read again
  const [switched, setSwitched] = useState<string[] | null>(null);
  const window_ = { t0, t1, sensors };
  const { data: seen, error } = useLoad(
    region && ready && view === "statistics" ? () => api.regionCoverage({ area: region, stat, ...window_ }) : null,
    JSON.stringify([region, t0, t1, sensors, stat, ready, view === "statistics"]),
    region,
  );
  const { data: rows, error: rowsError } = useLoad(
    region && ready && view !== "scenes" ? () => api.regionSources({ area: region, ...window_ }) : null,
    JSON.stringify([region, t0, t1, sensors, switched, ready, view === "scenes"]),
    region,
  );
  const onPick = useCallback((cell: string) => setPicked(cell), []);
  if (!region) return <p className="empty">Pick a region above, or open the map's view as one.</p>;

  async function act(what: () => Promise<void>) {
    setBusy(true);
    try {
      await what();
    } catch (e) {
      shell.say(String(e));
    } finally {
      setBusy(false);
    }
  }
  const monitor = () => {
    const name = seen!.name === "Drawn box" ? `Box at ${region.split(",").slice(0, 2).join(", ")}` : seen!.name;
    return act(async () => onMonitored(`location:${(await api.monitorRegion(region, name)).id}`));
  };
  const flip = (location: number, sensor: string, on: boolean) =>
    act(async () => setSwitched((await api.switchSensor(location, sensor, on)).sensors));
  const monitoring = switched ?? seen?.sensors ?? [];
  const overdue = rows?.filter((r) => r.is_overdue).length;

  return (
    <>
      <div className="row seg-row" role="tablist" aria-label="View">
        {(Object.keys(VIEWS) as (keyof typeof VIEWS)[]).map((v) => (
          <button key={v} role="tab" aria-selected={view === v} className={view === v ? "seg on" : "seg"} onClick={() => setView(v)}>
            {VIEWS[v]}
          </button>
        ))}
      </div>
      {(error ?? rowsError) && <p className="error">{error ?? rowsError}</p>}
      {view === "sources" &&
        (rows ? (
          <SourcesView shell={shell} rows={rows} reach={reach} window={[t0, t1]} counting={counting} onSource={onSource} />
        ) : (
          !rowsError && <p className="empty">Loading…</p>
        ))}
      {seen && (
        <p className="summary">
          <strong>{seen.name}</strong>:{" "}
          {seen.share_unseen ? (
            <>
              median revisit {seen.revisit_days ? <NumberWithBadge num={seen.revisit_days} digits={0} unit="d" /> : "never"}
              {" · "}
              {rows && `${overdue} of ${rows.length} sources overdue · `}
              <NumberWithBadge num={{ ...seen.share_unseen, value: seen.share_unseen.value * 100 }} unit="%" /> of it with no clear look in the
              window
            </>
          ) : (
            "no catalog was searched here in the window"
          )}
        </p>
      )}
      {seen && seen.location_id !== null && (
        <div className="row wrap" role="group" aria-label="Monitored by">
          <span className="muted">{seen.status === "monitored" ? "Monitored by" : `Not monitored (${seen.status}); set to`}</span>
          {[...new Set([...searched, ...seen.sensors, ...monitoring])].map((s) => {
            const on = monitoring.includes(s);
            return (
              <button
                key={s}
                role="switch"
                aria-checked={on}
                className={`btn btn-small ${on ? "btn-on" : ""}`}
                disabled={busy}
                title={`${on ? "Stop" : "Start"} monitoring ${seen.name} with ${s}`}
                onClick={() => flip(seen.location_id!, s, !on)}
              >
                {s} {on ? "on" : "off"}
              </button>
            );
          })}
        </div>
      )}
      {seen && seen.location_id === null && (
        <button className="btn" disabled={busy} onClick={monitor}>
          Monitor this region
        </button>
      )}
      {view === "scenes" && <ScenesView shell={shell} state={state} satellites={satellites} />}
      {view === "statistics" && (
        <>
          <CellMap shell={shell} state={state} map={seen?.map ?? null} size={size} picked={picked} onPick={onPick} onStat={onStat} />
          {rows ? <SourceTable rows={rows} onSource={onSource} /> : !rowsError && <p className="empty">Loading…</p>}
        </>
      )}
    </>
  );
}
