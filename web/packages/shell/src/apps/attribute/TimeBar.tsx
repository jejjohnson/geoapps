import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { addDays, daysBetween, moveWindow } from "../../time";
import type { Days } from "./view";

type Props = {
  months: { month: string; n: number }[];
  range: Days;
  value: Days;
  presets: { label: string; window: Days }[];
  /** The day of the newest plume. */
  newest: string;
  onChange: (window: Days) => void;
};

const H = 76;
const TOP = 18;
const BASE = H - 17;
// the handles hang outside the window, so on a short one they never cover each other
const GRIP = 14;
const REACH = 32;
const MARGIN = 26;
type Part = "start" | "end" | "both";

const dayText = (day: string) =>
  new Date(`${day}T00:00Z`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const monthText = (month: string) =>
  new Date(`${month}-01T00:00Z`).toLocaleDateString(undefined, { month: "long", year: "numeric", timeZone: "UTC" });

/** The time window of the Sources app: its first and last day, over the plumes detected per month. */
export function TimeBar({ months, range, value, presets, newest, onChange }: Props) {
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ part: Part; x: number; from: Days } | null>(null);
  const [W, setW] = useState(600);
  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => entry && setW(Math.max(200, entry.contentRect.width)));
    if (svg.current) watch.observe(svg.current);
    return () => watch.disconnect();
  }, []);

  const span = daysBetween(...range);
  const x = (day: string) => MARGIN + (Math.min(Math.max(daysBetween(range[0], day), 0), span) / span) * (W - 2 * MARGIN);
  const daysIn = (px: number) => Math.round((px / (W - 2 * MARGIN)) * span);
  const most = Math.max(1, ...months.map((m) => m.n));
  const [a, b] = [x(value[0]), x(value[1])];

  const grab = (e: PointerEvent<SVGSVGElement>) => {
    const at = e.clientX - e.currentTarget.getBoundingClientRect().left;
    let part = (e.target as Element).closest("[data-part]")?.getAttribute("data-part") as Part | undefined;
    let from = value;
    if (!part) {
      // a press beside the window brings it there, as long as it was
      part = "both";
      from = moveWindow(value, "both", daysIn(at - (a + b) / 2), range);
      onChange(from);
    }
    drag.current = { part, x: at, from };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const move = (e: PointerEvent<SVGSVGElement>) => {
    if (!drag.current) return;
    const at = e.clientX - e.currentTarget.getBoundingClientRect().left;
    onChange(moveWindow(drag.current.from, drag.current.part, daysIn(at - drag.current.x), range));
  };
  const drop = () => {
    drag.current = null;
  };
  const nudge = (part: Part) => (e: KeyboardEvent) => {
    const days = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -30, PageUp: 30 }[e.key];
    if (days === undefined) return;
    e.preventDefault();
    onChange(moveWindow(value, part, days, range));
  };

  const bars = (className: string) =>
    months.map(({ month, n }) => {
      const left = x(`${month}-01`);
      const right = x(`${addDays(`${month}-01`, 31).slice(0, 7)}-01`);
      const h = n && Math.max(2, (n / most) * (BASE - TOP));
      return <rect key={month} className={className} x={left} y={BASE - h} width={Math.max(1, right - left - 1)} height={h} />;
    });
  const handle = (part: "start" | "end", at: number, day: string) => (
    <g
      className="tb-handle"
      data-part={part}
      role="slider"
      tabIndex={0}
      aria-label={part === "start" ? "Start of the window" : "End of the window"}
      aria-valuemin={0}
      aria-valuemax={span}
      aria-valuenow={daysBetween(range[0], day)}
      aria-valuetext={dayText(day)}
      onKeyDown={nudge(part)}
    >
      <rect x={part === "start" ? at - REACH : at} y={0} width={REACH} height={H} fill="transparent" />
      <rect className="tb-grip" x={part === "start" ? at - GRIP : at} y={TOP - 4} width={GRIP} height={BASE - TOP + 4} rx={4} />
      <path className="tb-ridge" d={`M${at + (part === "start" ? -9 : 5)} ${(TOP + BASE) / 2 - 8}v12m4 -12v12`} />
    </g>
  );

  return (
    <section className="timebar" aria-label="Time window">
      <div className="tb-controls">
        <DayInput label="From" day={value[0]} min={range[0]} max={addDays(range[1], -1)} onPick={(d) => onChange([d, d < value[1] ? value[1] : addDays(d, 1)])} />
        <DayInput label="to" day={addDays(value[1], -1)} min={range[0]} max={addDays(range[1], -1)} onPick={(d) => onChange([d < value[0] ? d : value[0], addDays(d, 1)])} />
        {presets.map((p) => {
          const on = p.window[0] === value[0] && p.window[1] === value[1];
          return (
            <button key={p.label} className={`btn ${on ? "btn-on" : ""}`} aria-pressed={on} onClick={() => onChange(p.window)}>
              {p.label}
            </button>
          );
        })}
        <span className="hint tb-note">A month with no plume can be one with no clear view. Newest plume: {dayText(newest)}.</span>
      </div>
      <svg ref={svg} className="tb" height={H} role="group" aria-label="Plumes detected per month" onPointerDown={grab} onPointerMove={move} onPointerUp={drop} onPointerCancel={drop}>
        <clipPath id="tb-window">
          <rect x={a} y={0} width={b - a} height={H} />
        </clipPath>
        <text x={MARGIN} y={11}>
          Plumes detected per month, up to {most.toLocaleString()}
        </text>
        <rect className="tb-window" data-part="both" x={a} y={TOP - 4} width={b - a} height={BASE - TOP + 4} />
        <g pointerEvents="none">
          {bars("tb-out")}
          <g clipPath="url(#tb-window)">{bars("tb-in")}</g>
          <line className="tb-axis" x1={MARGIN} x2={W - MARGIN} y1={BASE} y2={BASE} />
          {months
            .filter((m) => m.month.endsWith("-01"))
            .map((m) => (
              <text key={m.month} x={x(`${m.month}-01`) + 2} y={H - 3}>
                {m.month.slice(0, 4)}
              </text>
            ))}
        </g>
        {/* over the bars, so each says its month; a press on one still moves the window */}
        {months.map(({ month, n }) => {
          const left = x(`${month}-01`);
          const inside = left >= a - 1 && left < b;
          return (
            <rect key={month} data-part={inside ? "both" : undefined} x={left} y={TOP} width={(W - 2 * MARGIN) / months.length} height={BASE - TOP} fill="transparent">
              <title>{`${monthText(month)}: ${n.toLocaleString()} detected`}</title>
            </rect>
          );
        })}
        {handle("start", a, value[0])}
        {handle("end", b, addDays(value[1], -1))}
      </svg>
    </section>
  );
}

/** A date field that waits for a whole date inside the bar: while typing, a year passes through 0002. */
function DayInput({ label, day, min, max, onPick }: { label: string; day: string; min: string; max: string; onPick: (day: string) => void }) {
  const [typed, setTyped] = useState<string | null>(null);
  return (
    <label>
      {label}
      <input
        className="input"
        type="date"
        min={min}
        max={max}
        value={typed ?? day}
        onChange={(e) => {
          const next = e.target.value;
          setTyped(next);
          if (next >= min && next <= max) onPick(next);
        }}
        onBlur={() => setTyped(null)}
      />
    </label>
  );
}
