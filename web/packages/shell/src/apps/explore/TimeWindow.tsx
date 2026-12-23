import { useRef, type PointerEvent, type KeyboardEvent } from "react";
import type { WeekOut } from "../../api/client";
import { daysBetween, moveWindow } from "../../time";
import { presets } from "./state";

type Props = {
  weeks: WeekOut[];
  /** What a bar counts, for the caption. */
  counts: string;
  /** The days the slider spans. */
  range: [string, string];
  value: [string, string];
  today: string;
  onChange: (t0: string, t1: string) => void;
};

const W = 330;
const H = 44;
type Part = "start" | "end" | "both";

/** The time window: a range over a histogram of looks per week, with presets. */
export function TimeWindow({ weeks, counts, range, value, today, onChange }: Props) {
  const drag = useRef<{ part: Part; x: number; from: [string, string] } | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const span = daysBetween(range[0], range[1]);
  const x = (day: string) => (daysBetween(range[0], day) / span) * W;
  const most = Math.max(1, ...weeks.map((w) => w.looks.value));
  const [a, b] = [x(value[0]), x(value[1])];

  const grab = (part: Part) => (e: PointerEvent) => {
    drag.current = { part, x: e.clientX, from: value };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const move = (e: PointerEvent) => {
    if (!drag.current || !svg.current) return;
    const days = Math.round(((e.clientX - drag.current.x) / svg.current.getBoundingClientRect().width) * span);
    onChange(...moveWindow(drag.current.from, drag.current.part, days, range));
  };
  const drop = () => {
    drag.current = null;
  };
  const nudge = (part: Part) => (e: KeyboardEvent) => {
    const days = { ArrowLeft: -1, ArrowRight: 1, PageDown: -7, PageUp: 7 }[e.key];
    if (days === undefined) return;
    e.preventDefault();
    onChange(...moveWindow(value, part, days, range));
  };
  const handle = (part: "start" | "end", at: number, day: string) => (
    <rect
      className="tw-handle"
      x={Math.min(Math.max(at - 4, 0), W - 8)}
      y={0}
      width={8}
      height={H}
      rx={3}
      role="slider"
      tabIndex={0}
      aria-label={part === "start" ? "Start of the window" : "End of the window"}
      aria-valuemin={0}
      aria-valuemax={span}
      aria-valuenow={daysBetween(range[0], day)}
      aria-valuetext={day}
      onPointerDown={grab(part)}
      onPointerMove={move}
      onPointerUp={drop}
      onPointerCancel={drop}
      onKeyDown={nudge(part)}
    />
  );

  return (
    <div className="card">
      <div className="row spread">
        <strong className="num">
          {value[0]} to {value[1]}
        </strong>
        <span className="muted">{daysBetween(...value)} days</span>
      </div>
      <svg ref={svg} className="tw" viewBox={`0 0 ${W} ${H}`} role="group" aria-label={`${counts}, per week`}>
        <rect
          className="tw-band"
          x={a}
          y={0}
          width={b - a}
          height={H}
          onPointerDown={grab("both")}
          onPointerMove={move}
          onPointerUp={drop}
          onPointerCancel={drop}
        />
        {weeks.map((w) => {
          // the first week starts before the range when the range starts mid-week
          const left = Math.max(0, x(w.week));
          const h = (w.looks.value / most) * (H - 4);
          return (
            <rect
              key={w.week}
              className={`tw-bar tw-${w.looks.kind}`}
              x={left}
              y={H - h}
              width={Math.max(1, x(w.week) + (7 / span) * W - left - 1)}
              height={h}
            />
          );
        })}
        {handle("start", a, value[0])}
        {handle("end", b, value[1])}
      </svg>
      <p className="hint">{counts}, per week; paler where some are judged by the scene's cloud cover alone.</p>
      <div className="row wrap">
        {presets(today).map((p) => (
          <button
            key={p.label}
            className={`btn btn-small ${p.t0 === value[0] && p.t1 === value[1] ? "btn-on" : ""}`}
            onClick={() => onChange(p.t0, p.t1)}
          >
            {p.label}
          </button>
        ))}
      </div>
    </div>
  );
}
