import type { PointerEvent } from "react";
import type { SourceLooks } from "../../api/client";
import { dayText, sizeName, sizeText, type Size } from "../../text";
import { addDays, fromDay, type Days } from "../../time";
import { useWidth } from "../../useWidth";
import { LOOKS } from "./state";

type Pass = SourceLooks["passes"][number];
type Props = {
  passes: Pass[];
  /** How the size of its plumes is read. */
  size: Size;
  window: Days;
  /** The satellites that count; the others are paler. None: all of them. */
  counted: string[];
  picked: number | null;
  onPick: (index: number) => void;
  /** The one whose image is on the map, ringed when none is picked. */
  shown: number | null;
};

const ROW = 30;
const LEFT = 88;
const RANK: Record<Pass["look"], number> = { dark: 0, unknown: 0, cloudy: 0, likely_cloudy: 0, undecided: 1, clear: 2, likely_clear: 2, plume: 3 };

function passText(p: Pass, size: Size): string {
  if (p.look === "plume") return `a plume, ${sizeText(p.strength, size, `no ${sizeName(size)} given`)}`;
  const cloud = p.scene_cloud !== null && p.look !== "dark" ? `${p.scene_cloud.toFixed(0)} % cloud over the scene, ` : "";
  return cloud + LOOKS[p.look];
}

/** Every pass over a source, a line per satellite: a dot for a plume, tall bars for clear looks, short pale ones for the rest. */
export function PassStrip({ passes, size, window: days, counted, picked, onPick, shown }: Props) {
  const [svg, W] = useWidth(200);
  const counts = (s: string) => !counted.length || counted.includes(s);
  const sensors = [...new Set(passes.map((p) => p.sensor))].sort((a, b) => Number(counts(b)) - Number(counts(a)) || a.localeCompare(b));
  if (!passes.length) return <p className="empty">No pass in the window.</p>;

  const [from, to] = [fromDay(days[0]), fromDay(days[1])];
  const x = (t: string) => LEFT + 6 + ((Date.parse(t) - from) / (to - from)) * (W - LEFT - 12);
  const y = (sensor: string) => sensors.indexOf(sensor) * ROW + ROW / 2 + 2;
  const height = sensors.length * ROW + 22;
  const w = Math.max(1, Math.min(4, (W - LEFT) / 90));
  const order = passes.map((_, i) => i).sort((a, b) => RANK[passes[a]!.look] - RANK[passes[b]!.look]);
  const one = picked === null ? undefined : passes[picked];
  const ringed = one ?? (shown === null ? undefined : passes[shown]);

  const press = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const [px, row] = [e.clientX - box.left, Math.floor((e.clientY - box.top - 2) / ROW)];
    const sensor = sensors[Math.min(Math.max(row, 0), sensors.length - 1)];
    const near = passes.flatMap((p, i) => (p.sensor === sensor ? [{ i, d: Math.abs(x(p.t) - px) }] : [])).sort((a, b) => a.d - b.d)[0];
    if (near) onPick(near.i);
  };
  const step = (by: number) => onPick(Math.min(Math.max((picked ?? (by > 0 ? -1 : passes.length)) + by, 0), passes.length - 1));

  return (
    <div>
      <svg
        ref={svg}
        className="passes"
        height={height}
        role="slider"
        tabIndex={0}
        aria-label="Passes over this source, oldest first"
        aria-valuemin={1}
        aria-valuemax={passes.length}
        aria-valuenow={(picked ?? passes.length - 1) + 1}
        aria-valuetext={one ? `${dayText(one.t)}, ${one.sensor}: ${passText(one, size)}` : `${passes.length} passes, none picked`}
        onPointerDown={press}
        onKeyDown={(e) => {
          const by = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
          if (by === undefined) return;
          e.preventDefault();
          step(by);
        }}
      >
        {sensors.map((s) => (
          <g key={s} opacity={counts(s) ? 1 : 0.45}>
            <text x={0} y={y(s) + 4}>
              {s}
            </text>
            <line className="tb-axis" x1={LEFT} x2={W} y1={y(s)} y2={y(s)} />
          </g>
        ))}
        {order.map((i) => {
          const p = passes[i]!;
          const [cx, cy, opacity] = [x(p.t), y(p.sensor), counts(p.sensor) ? 1 : 0.45];
          if (RANK[p.look] === 3) return <circle key={i} className="pass-plume" cx={cx} cy={cy} r={5.5} opacity={opacity} />;
          if (RANK[p.look] === 0) return <rect key={i} className="pass-none" x={cx - w / 4} y={cy - 5} width={w / 2} height={10} opacity={opacity} />;
          return <rect key={i} className="pass-clear" x={cx - w / 2} y={cy - 9} width={w} height={18} rx={w / 3} opacity={opacity} />;
        })}
        {ringed && <circle className="pass-picked" cx={x(ringed.t)} cy={y(ringed.sensor)} r={11} />}
        <text x={LEFT} y={height - 4}>
          {dayText(days[0])}
        </text>
        <text x={W} y={height - 4} textAnchor="end">
          {dayText(addDays(days[1], -1))}
        </text>
      </svg>
      <p className="hint">
        {one ? (
          <>
            <strong>
              {dayText(one.t)}, {one.sensor}
            </strong>
            : {passText(one, size)}
          </>
        ) : (
          "Dot: a plume. Tall bar: likely clear. Short bar: cloudy or dark. Tap one to see it."
        )}
      </p>
    </div>
  );
}
