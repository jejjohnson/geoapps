import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import type { Reach, SourceRow } from "../../api/client";
import type { MapStage, ShellContext, StagePick } from "../../context";
import { Credits } from "../../Credits";
import { ProvenanceBadge } from "../../Provenance";
import { count, dayText } from "../../text";
import { addDays } from "../../time";
import { HowItWorks } from "./HowItWorks";
import { longestFirst, medianWait, SEEN, SINCE, sinceColor, UNSEEN_BECAUSE, unseenCounts, waited, type Seen, type UnseenBecause } from "./state";

/** How many sources are listed before asking for more. */
const TOP = 20;
export const NO_FEATURES = { type: "FeatureCollection" as const, features: [] };
type Colouring = "seen" | "since";
/** A group to look at alone: what the window showed, or why it showed nothing. */
type Group = Seen | UnseenBecause;
const inGroup = (r: SourceRow, group: Group) => r.seen === group || r.unseen_because === group;
const labelOf = (group: Group) => (group in SEEN ? SEEN[group as Seen].label : UNSEEN_BECAUSE[group as UnseenBecause]);

type Props = {
  shell: ShellContext;
  rows: SourceRow[];
  reach: Reach | null;
  window: [string, string];
  /** Which satellites count, in a line. */
  counting: string;
  onSource: (id: number) => void;
};

/** A region's sources in three groups: a plume, a clear look with none, and no clear look at all. */
export function SourcesView({ shell, rows, reach, window: [t0, t1], counting, onSource }: Props) {
  const { setStage } = shell;
  const [group, setGroup] = useState<Group | null>(null);
  const [shown, setShown] = useState(TOP);
  const [colouring, setColouring] = useState<Colouring>("seen");
  const groups = useMemo(() => {
    const n: Record<Seen, number> = { plume: 0, clear: 0, unseen: 0, not_searched: 0 };
    for (const r of rows) n[r.seen] += 1;
    return n;
  }, [rows]);
  const listed = useMemo(() => longestFirst(group ? rows.filter((r) => inGroup(r, group)) : rows), [rows, group]);

  const onPick = useCallback((pick: StagePick) => onSource(pick.id), [onSource]);
  const stage = useMemo<MapStage>(() => {
    // the rings lie under the dots, and the plumes on top
    const order: Seen[] = ["not_searched", "unseen", "clear", "plume"];
    const features = [...rows]
      .sort((a, b) => order.indexOf(a.seen) - order.indexOf(b.seen))
      .map((r) => {
        const since = r.since_clear?.value;
        const known = colouring === "since" && since !== undefined;
        const look = colouring === "seen" || !known ? SEEN[colouring === "seen" ? r.seen : "unseen"] : { color: sinceColor(since!), hollow: false };
        return {
          type: "Feature" as const,
          id: r.id,
          geometry: { type: "Point", coordinates: [r.lon, r.lat] },
          properties: { color: look.color, hollow: !!look.hollow, faint: group !== null && !inGroup(r, group), label: `${nameOf(r)} · last clear look: ${ago(since)}` },
        };
      });
    return { cells: NO_FEATURES, marks: { type: "FeatureCollection", features }, outlines: NO_FEATURES, origin: null, dots: NO_FEATURES, onPick };
  }, [rows, group, colouring, onPick]);
  useEffect(() => setStage(stage), [stage, setStage]);
  useEffect(() => () => setStage(null), [setStage]);

  if (!rows.length) return <p className="empty">No sources in this region.</p>;
  const late = rows.filter((r) => r.seen === "clear" && r.too_recent).length;
  const newest = reach?.newest_plume;
  const says: Record<Seen, string> = {
    plume: "by any satellite",
    clear: late && newest ? `${late.toLocaleString()} only after ${dayText(newest)}, the newest plume, so perhaps not reported yet` : "none in the plumes imported here, so not proof it was quiet",
    unseen: "we can't tell quiet from unseen",
    not_searched: "no catalog was read for these satellites",
  };
  const median = medianWait(rows);
  const pick = (g: Group) => {
    setGroup(group === g ? null : g);
    setShown(TOP);
  };
  return (
    <>
      <div>
        <h2 className="title">
          {groups.unseen
            ? `${groups.unseen.toLocaleString()} of ${count(rows.length, "source")} had no clear look`
            : groups.not_searched === rows.length
              ? "Nobody searched for looks here in this window"
              : "Every source searched had a clear look or a plume"}
        </h2>
        <p className="muted summary">
          {dayText(t0)} to {dayText(addDays(t1, -1))}.{" "}
          {median === null ? "Most were never seen clearly." : `Half were last seen clearly more than ${waited(median)} before the end.`} <ProvenanceBadge kind="estimate" restsOn={rows[0]!.likely_clear.rests_on} />
        </p>
      </div>
      <ul className="groups seen">
        {(Object.keys(SEEN) as Seen[])
          .filter((g) => g !== "not_searched" || groups[g] > 0)
          .map((g) => (
            <Fragment key={g}>
              <li>
                <button aria-pressed={group === g} onClick={() => pick(g)}>
                  <i className={`dot dot-${g}`} />
                  <span>
                    {SEEN[g].label}
                    <small>{says[g]}</small>
                  </span>
                  <strong className="num">{groups[g].toLocaleString()}</strong>
                </button>
              </li>
              {g === "unseen" &&
                unseenCounts(rows).map(([why, n]) => (
                  <li key={why} className="why">
                    <button aria-pressed={group === why} onClick={() => pick(why)}>
                      <span>{UNSEEN_BECAUSE[why]}</span>
                      <span className="num">{n.toLocaleString()}</span>
                    </button>
                  </li>
                ))}
            </Fragment>
          ))}
      </ul>
      <p className="hint">{counting}</p>
      <h3 className="subtitle">Longest since a clear look{group && `: ${labelOf(group).toLowerCase()}`}</h3>
      <ol className="groups seen">
        {listed.slice(0, shown).map((r) => (
          <li key={r.id}>
            <button onClick={() => onSource(r.id)}>
              <i className={`dot dot-${r.seen}`} />
              <span>
                <span className="ellipsis">{r.source_type ?? "Source"}</span>
                <small className="ellipsis">
                  {nameOf(r)}
                  {r.unseen_because && ` · ${UNSEEN_BECAUSE[r.unseen_because].toLowerCase()}`}
                </small>
              </span>
              <span className="num">{waited(r.since_clear?.value)}</span>
            </button>
          </li>
        ))}
      </ol>
      {listed.length > shown && (
        <button className="link" onClick={() => setShown(shown + TOP)}>
          Show {Math.min(TOP, listed.length - shown)} more of {(listed.length - shown).toLocaleString()}
        </button>
      )}
      <HowItWorks newest={newest ?? null} />
      {shell.mapSlot &&
        createPortal(
          <div className="legend stage-legend">
            {colouring === "since" && <span>Days since a clear look</span>}
            <div className="ramp">
              {colouring === "seen"
                ? (["plume", "clear", "unseen"] as const).map((g) => (
                    <span key={g}>
                      <i className={`dot dot-${g}`} />
                      {{ plume: "Plume", clear: "Looked, no plume", unseen: "No clear look" }[g]}
                    </span>
                  ))
                : SINCE.map((s) => (
                    <span key={s.from}>
                      <i className="dot" style={{ background: s.color }} />
                      {s.label}
                    </span>
                  ))}
            </div>
            <button className="link" onClick={() => setColouring(colouring === "seen" ? "since" : "seen")}>
              {colouring === "seen" ? "Colour by days since" : "Colour by what we know"}
            </button>
            <Credits datasets={shell.datasets} />
          </div>,
          shell.mapSlot,
        )}
    </>
  );
}

const nameOf = (r: SourceRow) => r.name ?? `Source ${r.id}`;
const ago = (days: number | undefined) => (days === undefined ? "never" : `${waited(days)} before the end`);
