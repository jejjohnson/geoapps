import type { AvailableOut } from "../../api/client";
import { fromDay } from "../../time";
import { timeText, type Days } from "./view";

type Props = {
  has: AvailableOut;
  window: Days;
  /** The overpass on show, by its time. */
  at?: string;
  onPick?: (t: number) => void;
};

/** When a satellite saw the view, along the window: a tick per overpass, paler the cloudier it was. */
export function Strip({ has, window: [from, to], at, onPick }: Props) {
  const span = fromDay(to) - fromDay(from);
  const x = (t: number) => (100 * (t - fromDay(from))) / span;
  return (
    <div className={onPick ? "sat-strip sat-strip-big" : "sat-strip"}>
      {has.spans.map((s) => (
        <i key={s.start} style={{ left: `${x(Date.parse(s.start))}%`, width: `${x(Date.parse(s.end) + s.every_s * 1000) - x(Date.parse(s.start))}%` }} />
      ))}
      {has.passes.map((p) => {
        const t = Date.parse(p.t);
        const style = { left: `${x(t)}%`, opacity: p.cloud === null ? 0.8 : 1 - (0.8 * p.cloud) / 100 };
        if (!onPick) return <b key={p.t} style={style} />;
        const label = `${timeText(t)}${p.cloud === null ? "" : `, ${Math.round(p.cloud)} % cloud`}`;
        return (
          <button key={p.t} className={p.t === at ? "on" : ""} style={{ left: style.left }} title={label} aria-label={label} aria-pressed={p.t === at} onClick={() => onPick(t)}>
            <b style={{ opacity: style.opacity }} />
          </button>
        );
      })}
    </div>
  );
}
