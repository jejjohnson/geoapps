import { useMemo } from "react";
import { api, type BBox, type SatelliteOut } from "../../api/client";
import type { TileLayer } from "../../context";
import { addDays, toDay } from "../../time";
import { nearestPass, sceneTiles } from "../satellites/view";
import { useLoad } from "./useLoad";

/** An overpass to see: which sensor's, and when. */
export type Shot = { sensor: string; t: string };
export type Image = { tiles: TileLayer[]; satellite: SatelliteOut | null; loading: boolean; error: string | null };

/** The colour of a source over an image: seen on soil, snow and water. */
export const RING = "#ffe600";

const HOUR = 3_600_000;

/** The image of an overpass over a box, drawn from its catalog in place: nothing is downloaded. */
export function useImage(satellites: SatelliteOut[], shot: Shot | null, box: BBox | null): Image {
  const satellite = satellites.find((s) => s.on_map && s.kind === "scenes" && s.sensor === shot?.sensor) ?? null;
  const at = shot ? Date.parse(shot.t) : 0;
  const key = JSON.stringify([satellite?.name, at, box]);
  const { data, error } = useLoad(
    // an overpass is at the time of its first scene, which may be just before midnight
    satellite && box ? () => api.available(satellite.name, { bbox: box, t0: toDay(at - HOUR), t1: addDays(toDay(at + HOUR), 1) }) : null,
    key,
    key,
  );
  const tiles = useMemo(() => {
    const pass = data && nearestPass(data.passes, at);
    return pass && Math.abs(Date.parse(pass.t) - at) <= HOUR ? sceneTiles(pass) : [];
  }, [data, at]);
  return { tiles, satellite, loading: satellite !== null && box !== null && !data && !error, error };
}
