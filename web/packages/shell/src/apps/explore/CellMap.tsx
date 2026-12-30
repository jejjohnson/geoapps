import { useEffect } from "react";
import type { CoverageMap } from "../../api/client";
import type { ShellContext } from "../../context";
import type { Size } from "../../text";
import { ProvenanceBadge } from "../../Provenance";
import { colorOf, legend, NEVER, STATS, valueText, type ExplorerState } from "./state";

type Props = {
  shell: ShellContext;
  state: ExplorerState;
  map: CoverageMap | null;
  /** How a detection limit is read. */
  size: Size;
  /** The cell clicked, by its H3 index. */
  picked: string | null;
  onPick: (cell: string) => void;
  onStat: (stat: string) => void;
};

/** A statistic on the map: which one, its colours, and the cell last clicked. */
export function CellMap({ shell: { setCells }, state, map, size, picked, onPick, onStat }: Props) {
  // the colours are of the map's own statistic: the next one may still be loading
  const stat = map?.stat ?? state.stat;
  useEffect(() => {
    if (!map) return;
    const features = map.cells.map((c) => ({
      type: "Feature" as const,
      id: null,
      geometry: c.geometry,
      properties: { id: c.cell, color: colorOf(stat, c.value, size) },
    }));
    setCells({ data: { type: "FeatureCollection", features }, onPick });
    return () => setCells(null);
  }, [map, stat, size, setCells, onPick]);

  const cell = map?.cells.find((c) => c.cell === picked);
  return (
    <div className="card">
      <label className="field">
        On the map
        <select className="input" value={state.stat} onChange={(e) => onStat(e.target.value)}>
          {Object.entries(STATS[state.zoom]).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <div className="ramp" role="img" aria-label="Colours, from best to worst, then never">
        {legend(stat, size).map(({ color, from }) => (
          <span key={color}>
            <i style={{ background: color }} />
            {from}
          </span>
        ))}
        <span>
          <i style={{ background: NEVER }} />
          {stat === "limit" ? "not known" : "never"}
        </span>
      </div>
      {cell && (
        <p className="hint">
          This cell: {valueText(stat, cell.value, size)}{" "}
          <ProvenanceBadge kind={cell.kind} restsOn={cell.kind === "estimate" ? map?.rests_on : null} />
        </p>
      )}
    </div>
  );
}
