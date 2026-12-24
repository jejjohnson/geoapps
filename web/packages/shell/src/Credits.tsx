import type { DatasetOut } from "./api/client";

/** Whose data the map shows, closed until asked for: a map drawn in place of the shared layers has no other credit. */
export function Credits({ datasets }: { datasets: DatasetOut[] }) {
  const credits = datasets.filter((d) => d.n_detections > 0 || d.n_areas > 0).map((d) => `${d.attribution ?? d.name} · ${d.licence}`);
  if (!credits.length) return null;
  return (
    <details>
      <summary>Data credits</summary>
      <div className="credits">
        {credits.map((c) => (
          <span key={c}>{c}</span>
        ))}
      </div>
    </details>
  );
}
