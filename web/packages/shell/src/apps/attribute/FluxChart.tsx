import { useEffect, useRef, useState } from "react";
import { fromDay } from "../../time";
import type { Days, Plume } from "./view";

const H = 130;
const TOP = 18;
const BASE = H - 20;
const PAD = 8;

/** The flux of each of a source's plumes over the window, with its uncertainty; a press picks the nearest. */
export function FluxChart({ plumes, window: [from, to], selected, onPick }: { plumes: Plume[]; window: Days; selected: number | null; onPick: (id: number) => void }) {
  const svg = useRef<SVGSVGElement>(null);
  const [W, setW] = useState(330);
  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => entry && setW(Math.max(150, entry.contentRect.width)));
    if (svg.current) watch.observe(svg.current);
    return () => watch.disconnect();
  }, []);

  const dots = plumes.flatMap((p) => (p.q === null ? [] : [{ ...p, q: p.q }]));
  if (!dots.length) return <p className="hint">None of these plumes has a flux.</p>;
  const most = Math.max(1, ...dots.map((p) => p.q + (p.sigma ?? 0)));
  const [a, b] = [fromDay(from), fromDay(to)];
  const x = (t: number) => PAD + ((t - a) / (b - a)) * (W - 2 * PAD);
  const y = (q: number) => BASE - (Math.max(0, q) / most) * (BASE - TOP);
  // the selected plume is drawn last, over its neighbours
  const drawn = [...dots].sort((p, q) => Number(p.id === selected) - Number(q.id === selected));

  return (
    <svg
      ref={svg}
      className="flux"
      height={H}
      role="img"
      aria-label={`Flux of ${dots.length} plumes over the window, up to ${Math.round(most)} kg/h`}
      onClick={(e) => {
        const box = e.currentTarget.getBoundingClientRect();
        const far = (p: { t: number; q: number }) => Math.hypot(x(p.t) - (e.clientX - box.left), y(p.q) - (e.clientY - box.top));
        onPick(dots.reduce((best, p) => (far(p) < far(best) ? p : best)).id);
      }}
    >
      <line className="tb-axis" x1={0} x2={W} y1={TOP} y2={TOP} />
      <text x={0} y={TOP - 5}>
        {Math.round(most).toLocaleString()} kg/h
      </text>
      <line className="tb-axis" x1={0} x2={W} y1={BASE} y2={BASE} />
      <text x={0} y={H - 5}>
        {from}
      </text>
      <text x={W} y={H - 5} textAnchor="end">
        {new Date(b - 1).toISOString().slice(0, 10)}
      </text>
      {drawn.map((p) => (
        <g key={p.id} className={p.id === selected ? "flux-dot on" : "flux-dot"}>
          {p.sigma !== null && <line x1={x(p.t)} x2={x(p.t)} y1={y(p.q + p.sigma)} y2={y(p.q - p.sigma)} />}
          <circle cx={x(p.t)} cy={y(p.q)} r={p.id === selected ? 6.5 : 4}>
            <title>{`${new Date(p.t).toISOString().slice(0, 10)} · ${Math.round(p.q).toLocaleString()} kg/h`}</title>
          </circle>
        </g>
      ))}
    </svg>
  );
}
