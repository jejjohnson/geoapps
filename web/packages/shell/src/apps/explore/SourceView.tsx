import { useCallback, useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { api, type Reach, type SourceLooks } from "../../api/client";
import type { MapStage, ShellContext, StagePick } from "../../context";
import { Credits } from "../../Credits";
import { ProvenanceBadge } from "../../Provenance";
import { count, dayText, kgh } from "../../text";
import { toDay, type Days } from "../../time";
import { HowItWorks } from "./HowItWorks";
import { PassStrip } from "./PassStrip";
import { NO_FEATURES } from "./SourcesView";
import { SEEN, waited } from "./state";
import { useLoad } from "./useLoad";

/** Fewer clear looks than this say little of whether a source went quiet. */
const ENOUGH = 3;

type Props = {
  shell: ShellContext;
  id: number;
  /** The region it was opened from, where the satellites' reach is read. */
  region: string | undefined;
  window: Days;
  sensors: string[];
  reach: Reach | null;
  searchedFrom: string | null;
  counting: string;
  /** Whether the map is this view's; a search of catalogs draws its scenes there instead. */
  onMap: boolean;
  onSource: (id: number) => void;
};

/** One source: how long since anybody saw it clearly, why, and every pass that says so. */
export function SourceView({ shell, id, region, window: days, sensors, reach, searchedFrom, counting, onMap, onSource }: Props) {
  const { setStage } = shell;
  const { data, error } = useLoad(
    () => api.explorerSource(id, { t0: days[0], t1: days[1], sensors, area: region }),
    JSON.stringify([id, days, sensors, region]),
    String(id),
  );
  const [picked, setPicked] = useState<number | null>(null);
  useEffect(() => setPicked(null), [data]);

  const onPick = useCallback((pick: StagePick) => onSource(pick.id), [onSource]);
  const seen = data?.row.seen;
  const stage = useMemo<MapStage>(
    () => ({
      cells: NO_FEATURES,
      marks: {
        type: "FeatureCollection",
        features: [...shell.sources.features]
          .sort((a, b) => Number(a.id === id) - Number(b.id === id))
          .map((f) => {
            const mine = f.id === id && seen !== undefined;
            const look = mine ? SEEN[seen] : { color: "#5b6470", hollow: false };
            return { type: "Feature", id: f.id, geometry: f.geometry, properties: { color: look.color, hollow: !!look.hollow, faint: !mine, label: f.properties?.name ?? `Source ${f.id}` } };
          }),
      },
      outlines: NO_FEATURES,
      origin: null,
      dots: NO_FEATURES,
      onPick,
    }),
    [shell.sources, id, seen, onPick],
  );
  useEffect(() => setStage(onMap ? stage : null), [stage, onMap, setStage]);
  useEffect(() => () => setStage(null), [setStage]);

  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="empty">Loading…</p>;
  const { row, passes } = data;
  // the last day counted: the window's, or a search's that stopped before
  const end = toDay(Date.parse(row.searched_to) - 1);
  const looks = row.valid.value;
  return (
    <>
      <div>
        <h2 className="title">{row.source_type ?? "Source"}</h2>
        <p className="muted summary">{row.name ?? `Source ${row.id}`}</p>
      </div>
      <div>
        <p className="big num">{row.last_clear ? waited(row.since_clear?.value) : "Never seen clearly"}</p>
        <p className="muted summary">
          {row.last_clear
            ? `from the last clear look (${dayText(row.last_clear.at)}, ${row.last_clear.sensor}) to ${dayText(end)}`
            : searchedFrom
              ? `in any pass since ${dayText(searchedFrom)}`
              : "No catalog was searched here"}{" "}
          {row.since_clear && <ProvenanceBadge kind={row.since_clear.kind} restsOn={row.since_clear.rests_on} />}
        </p>
      </div>
      <p className="summary">{whySince(data)}</p>
      <p className="summary">{quiet(data, reach)}</p>
      <h3 className="subtitle">Every pass in the window</h3>
      <PassStrip passes={passes} window={days} counted={sensors} picked={picked} onPick={setPicked} />
      <dl className="marks">
        <dt>Clear looks in the window</dt>
        <dd className="num">{looks}</dd>
        <dt>One every</dt>
        <dd className="num">{row.revisit_days ? waited(row.revisit_days.value) : "none"}</dd>
        <dt>Longest gap</dt>
        <dd className="num">{row.longest_gap_days ? waited(row.longest_gap_days.value) : "not known"}</dd>
      </dl>
      <p className="hint">{counting}</p>
      <HowItWorks newest={reach?.newest_plume ?? null} />
      {onMap &&
        shell.mapSlot &&
        createPortal(
          <div className="legend stage-legend">
            <Credits datasets={shell.datasets} />
          </div>,
          shell.mapSlot,
        )}
    </>
  );
}

/** Why nobody saw it since: the passes after the last clear look. */
function whySince({ row, since }: SourceLooks): string {
  if (!row.last_clear) return "";
  const why = [
    since.cloudy && `${since.cloudy.toLocaleString()} too cloudy`,
    since.dark && `${since.dark.toLocaleString()} in the dark`,
    since.unknown && `${since.unknown.toLocaleString()} with no cloud cover given`,
  ].filter(Boolean);
  if (why.length) return `Passes since, none with a clear view: ${why.join(", ")}.`;
  return (row.since_clear?.value ?? 0) > 1 ? "No pass by these satellites since." : "";
}

/** Whether it may have stopped, from the clear looks after its last plume. */
function quiet({ last_plume: plume }: SourceLooks, reach: Reach | null): string {
  if (!plume) return "No plume has been reported here up to the end of the window.";
  const last = `Last plume: ${dayText(plume.t)}, ${kgh(plume.strength, "no flux given")} (${plume.sensor}). After it, `;
  const n = plume.looks_after.value;
  const able = `by the satellites that can see a leak that size (${plume.able.join(", ")})`;
  if (n) {
    const enough = n >= ENOUGH ? "It may have gone quiet." : "That is too few to call it quiet.";
    return `${last}${count(n, "clear look")} ${able}, and no plume reported. ${enough}`;
  }
  if (plume.looks_too_recent.value)
    return `${last}it was seen again ${able}, but only after ${reach?.newest_plume ? dayText(reach.newest_plume) : "the newest plume"}, so a plume may not have been reported yet.`;
  return `${last}no clear look ${able}, so we can't say whether it stopped.`;
}
