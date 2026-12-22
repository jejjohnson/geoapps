import { useCallback, useRef, useState } from "react";
import { api, type RegionOut } from "../../api/client";
import type { ShellContext } from "../../context";
import { CellMap } from "./CellMap";
import type { ExplorerState } from "./state";
import { useLoad } from "./useLoad";

type Props = {
  shell: ShellContext;
  state: ExplorerState;
  regions: RegionOut[];
  onRegion: (r: RegionOut) => void;
  onStat: (stat: string) => void;
};

/** The globe: coverage everywhere a catalog was searched; a click on a cell opens its region. */
export function GlobeTab({ shell, state, regions, onRegion, onStat }: Props) {
  const { t0, t1, sensors, stat } = state;
  const { data, error } = useLoad(
    () => api.explorerCoverage({ t0, t1, sensors, stat }),
    JSON.stringify([t0, t1, sensors, stat]),
    stat,
  );
  const [picked, setPicked] = useState<string | null>(null);
  const regionsAt = (cell: string | null) =>
    (data?.cells.find((c) => c.cell === cell)?.regions ?? []).flatMap((area) => regions.find((r) => r.area === area) ?? []);

  const click = useRef((_: string) => {});
  click.current = (cell) => {
    const here = regionsAt(cell);
    if (here.length === 1) onRegion(here[0]!);
    else setPicked(cell);
  };
  const onPick = useCallback((cell: string) => click.current(cell), []);

  return (
    <>
      {error && <p className="error">{error}</p>}
      <CellMap shell={shell} state={state} map={data} picked={picked} onPick={onPick} onStat={onStat} />
      {regionsAt(picked).length > 0 && (
        <ul className="list">
          {regionsAt(picked).map((r) => (
            <li key={r.area}>
              <button className="link" onClick={() => onRegion(r)}>
                {r.name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
