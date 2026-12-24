import type { SourceRow } from "../../api/client";
import { NumberWithBadge, ProvenanceBadge } from "../../Provenance";

/** A region's sources, the ones monitoring keeps up with least first: past, now, next two weeks. */
export function SourceTable({ rows, onSource }: { rows: SourceRow[]; onSource: (id: number) => void }) {
  if (!rows.length) return <p className="empty">No sources in this region.</p>;
  return (
    <ul className="list">
      {rows.map((r) => (
        <li key={r.id}>
          <div className="row spread">
            <button className="link" onClick={() => onSource(r.id)}>
              {r.name ?? `Source ${r.id}`}
            </button>
            <span className={r.is_overdue ? "overdue" : undefined}>
              {r.is_overdue && "overdue "}
              <NumberWithBadge num={r.overdue} digits={1} unit="×" />
            </span>
          </div>
          <dl className="marks">
            <dt>Past</dt>
            <dd>
              <NumberWithBadge num={r.valid} unit="valid looks" />: <NumberWithBadge num={r.clear} unit="known clear" />,{" "}
              <NumberWithBadge num={r.likely_clear} unit="likely clear" />
              <br />
              <NumberWithBadge num={r.scenes_held} unit="scenes held" />, <NumberWithBadge num={r.plumes} unit="with a plume" />;{" "}
              <NumberWithBadge num={r.not_held} unit="not held" />
              <br />
              {r.revisit_days ? (
                <>
                  A clear look every <NumberWithBadge num={r.revisit_days} digits={1} unit="d" />
                </>
              ) : (
                "No clear revisit"
              )}
            </dd>
            <dt>Now</dt>
            <dd>
              {r.monitored_by.length
                ? r.monitored_by.map((m) => `${m.sensors.join(", ") || "no sensor"} (${m.point ? "its own point" : m.name})`).join("; ")
                : "Not monitored"}
              <br />
              {r.last_look ? (
                <>
                  Last clear look {r.last_look.at.slice(0, 10)}, {r.last_look.sensor} <ProvenanceBadge kind={r.last_look.kind} />
                  {!!r.cloudy_since?.value && (
                    <>
                      ; covered <NumberWithBadge num={r.cloudy_since} unit="times" /> since, none of them clear
                    </>
                  )}
                </>
              ) : (
                "No clear look in the window"
              )}
              {r.target_days !== null && (
                <span className={r.target_broken ? "overdue" : undefined}>
                  <br />
                  Target: one every {r.target_days} d, {r.target_broken ? "broken" : "kept"}
                </span>
              )}
            </dd>
            <dt>Next 14 d</dt>
            <dd>
              Chance of no free look{" "}
              <NumberWithBadge num={r.no_free_look && { ...r.no_free_look, value: r.no_free_look.value * 100 }} unit="%" />
              <br />
              Tasking priority <NumberWithBadge num={r.priority} digits={2} />
            </dd>
          </dl>
        </li>
      ))}
    </ul>
  );
}
