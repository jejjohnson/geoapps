import { useMemo, useState } from "react";
import type { Hidden, Plume, Source } from "./view";

type Props = {
  plumes: Plume[];
  sources: Map<number, Source>;
  hidden: Hidden;
  loose: boolean;
  onHide: (hidden: Hidden) => void;
  onLoose: (loose: boolean) => void;
  onFind: (id: number) => void;
};
const FOUND = 6;

/** Everything that narrows what is shown, closed until asked for. */
export function FilterBox({ plumes, sources, hidden, loose, onHide, onLoose, onFind }: Props) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const values = useMemo(() => {
    const seen = (of: string[]) => [...new Set(of)].sort();
    return {
      statuses: ["predicted", "validated", "rejected"],
      sectors: seen([...sources.values()].map((s) => s.sector)),
      sensors: seen(plumes.map((p) => p.sensor)),
    };
  }, [plumes, sources]);
  const nLoose = useMemo(() => plumes.filter((p) => p.source === null).length, [plumes]);
  const wanted = text.trim().toLowerCase();
  const found = wanted.length < 2 ? [] : [...sources.values()].filter((s) => s.name.toLowerCase().includes(wanted)).slice(0, FOUND);
  // rejected plumes are hidden from the start, so hiding them is not a filter someone set
  const n = hidden.sectors.length + hidden.sensors.length + hidden.statuses.filter((s) => s !== "rejected").length + Number(!hidden.statuses.includes("rejected")) + Number(loose);

  return (
    <div className="filterbox" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}>
      <button className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>
        {n ? `Filters (${n})` : "Filters"}
      </button>
      {open && (
        <div className="filters">
          <input className="input" type="search" placeholder="Find a source by name" aria-label="Find a source by name" value={text} onChange={(e) => setText(e.target.value)} />
          {found.map((s) => (
            <button
              key={s.id}
              className="link"
              onClick={() => {
                setOpen(false);
                onFind(s.id);
              }}
            >
              {s.name} <span className="muted">{s.type}</span>
            </button>
          ))}
          {wanted.length >= 2 && !found.length && <p className="hint">No source has that name.</p>}
          {(Object.keys(values) as (keyof Hidden)[]).map((k) => (
            <fieldset key={k}>
              <legend>{{ statuses: "Status", sectors: "Sector", sensors: "Satellite" }[k]}</legend>
              {values[k].map((v) => (
                <label key={v}>
                  <input
                    type="checkbox"
                    checked={!hidden[k].includes(v)}
                    onChange={(e) => onHide({ ...hidden, [k]: e.target.checked ? hidden[k].filter((x) => x !== v) : [...hidden[k], v] })}
                  />
                  {v}
                </label>
              ))}
            </fieldset>
          ))}
          {nLoose > 0 && (
            <label>
              <input type="checkbox" checked={loose} onChange={(e) => onLoose(e.target.checked)} />
              Show the {nLoose.toLocaleString()} plumes with no source
            </label>
          )}
          <button
            className="btn"
            disabled={!n}
            onClick={() => {
              onHide({ statuses: ["rejected"], sectors: [], sensors: [] });
              onLoose(false);
            }}
          >
            Reset
          </button>
        </div>
      )}
    </div>
  );
}
