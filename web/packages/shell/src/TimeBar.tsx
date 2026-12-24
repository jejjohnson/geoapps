import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { DayInput } from "./DayInput";
import { dayText } from "./text";
import { addDays, daysBetween, moveWindow, nextMonth, type Days } from "./time";
import { useWidth } from "./useWidth";

type Props = {
  /** What was counted in each month, and what a bar says of its month's count under the pointer. */
  months: { month: string; n: number }[];
  counts: (n: number) => string;
  /** What the bars count, as "Plumes detected per month". */
  caption: string;
  /** Beside the controls, where there is room. */
  note: string;
  /** The bars' colour: what was seen, rather than plumes. */
  looks?: boolean;
  range: Days;
  value: Days;
  presets: { label: string; window: Days }[];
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

const monthText = (month: string) =>
  new Date(`${month}-01T00:00Z`).toLocaleDateString(undefined, { month: "long", year: "numeric", timeZone: "UTC" });

/** A time window: its first and last day, over what was counted each month. */
export function TimeBar({ months, counts, caption, note, looks, range, value, presets, onChange }: Props) {
  const drag = useRef<{ part: Part; x: number; from: Days } | null>(null);
  const [svg, W] = useWidth(200);

  const span = daysBetween(...range);
  const x = (day: string) => MARGIN + (Math.min(Math.max(daysBetween(range[0], day), 0), span) / span) * (W - 2 * MARGIN);
  const daysIn = (px: number) => Math.round((px / (W - 2 * MARGIN)) * span);
  const most = Math.max(0.1, ...months.map((m) => m.n));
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
      const right = x(nextMonth(`${month}-01`));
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
        <span className="hint tb-note">{note}</span>
      </div>
      <svg ref={svg} className="tb" height={H} role="group" aria-label={caption} onPointerDown={grab} onPointerMove={move} onPointerUp={drop} onPointerCancel={drop}>
        <clipPath id="tb-window">
          <rect x={a} y={0} width={b - a} height={H} />
        </clipPath>
        <text x={MARGIN} y={11}>
          {caption}, up to {most.toLocaleString(undefined, { maximumFractionDigits: 1 })}
        </text>
        <rect className="tb-window" data-part="both" x={a} y={TOP - 4} width={b - a} height={BASE - TOP + 4} />
        <g pointerEvents="none">
          {bars("tb-out")}
          <g clipPath="url(#tb-window)">{bars(looks ? "tb-in tb-looks" : "tb-in")}</g>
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
              <title>{`${monthText(month)}: ${counts(n)}`}</title>
            </rect>
          );
        })}
        {handle("start", a, value[0])}
        {handle("end", b, addDays(value[1], -1))}
      </svg>
    </section>
  );
}
