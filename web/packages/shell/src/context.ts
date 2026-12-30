// What every app's panel gets from the shell: the shared layers the map draws,
// the selection, and the actions that move the map, switch tabs or refresh.
import type { AlertOut, BBox, ClientConfig, DatasetOut, Feature, FeatureCollection, KindOut } from "./api/client";

/** Areas filled with each feature's `color`; a click on one gives back its id. */
export type CellLayer = { data: FeatureCollection; onPick?: (id: string) => void };

/** What was clicked on a stage: a feature's id in one of its layers, and where. */
export type StagePick = { layer: "cells" | "marks" | "outlines"; id: number; at: [number, number] };

/** Map tiles somebody else serves, drawn over the basemap and under everything else. */
export type TileLayer = {
  /** The same id with another address changes the picture in place. */
  id: string;
  /** An XYZ template (`{z}/{x}/{y}` or `{bbox-epsg-3857}`), or the address of a TileJSON that has one. */
  tiles?: string;
  tilejson?: string;
  /** Of a template: past this zoom its tiles stretch. A TileJSON says its own. */
  maxzoom: number;
};

/**
 * What an app draws on the map in place of the shared layers, so its view holds one thing at a
 * time. Every feature's `label` shows under the pointer.
 */
export type MapStage = {
  /** Areas filled with each feature's `color`. */
  cells: FeatureCollection;
  /**
   * Points: with a `rank`, a numbered circle of `radius` pixels, and without one a small dot, in a
   * `color` of its own if it has one, white inside if it is `hollow`, only a `ring` to
   * see an image through, and pale if it is `faint`.
   */
  marks: FeatureCollection;
  /** Outlines (or points), the one that is `selected` drawn strongest, and one that is `open` with no fill. */
  outlines: FeatureCollection;
  /** The one source the outlines belong to. */
  origin: [number, number] | null;
  /** Grey dots, which a click does not pick. */
  dots: FeatureCollection;
  tiles?: TileLayer[];
  onPick: (pick: StagePick) => void;
};

export type ShellContext = {
  config: ClientConfig | null;
  user: string;
  /** The map's current view. */
  bounds: BBox | null;
  zoom: number | null;
  /** Where a panel may draw (with a React portal): over the map, and along the bottom of the page. */
  mapSlot: HTMLElement | null;
  bottomSlot: HTMLElement | null;

  // the shared layers, refreshed together after every change
  detections: FeatureCollection;
  queue: Feature[];
  sources: FeatureCollection;
  facilities: FeatureCollection;
  watches: FeatureCollection;
  alerts: AlertOut[];
  datasets: DatasetOut[];
  /** The installed event kinds: how to read a size (`sizeOfKind`), and what may be watched. */
  kinds: KindOut[];

  selectedId: number | null;
  selectedSourceId: number | null;
  /** The last source clicked on the map: a new object each click, so the same one twice counts. */
  sourcePick: { id: number } | null;
  activeTab: string;

  /** Select a detection and fly to it. */
  select: (id: number) => void;
  /** Select a detection without moving the map. */
  setSelected: (id: number | null) => void;
  /** Select a source (or none) and fly to it. */
  selectSource: (id: number | null) => void;
  /** Fly to a bounding box. */
  focus: (bbox: BBox) => void;
  setTab: (id: string) => void;
  /** Something changed: show the message (if any) and refresh the shared layers. */
  changed: (message: string) => void;
  /** Show a message without refreshing. */
  say: (message: string) => void;
  /** Overlays an app may draw on the map: scene footprints and a COG preview. */
  setScenes: (fc: FeatureCollection) => void;
  setCogTiles: (tiles: string | null) => void;
  /** Coloured areas under the other layers, or none. */
  setCells: (cells: CellLayer | null) => void;
  /** Draw this in place of the shared layers, until null brings them back. */
  setStage: (stage: MapStage | null) => void;
};
