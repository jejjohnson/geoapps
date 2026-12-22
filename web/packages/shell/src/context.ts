// What every app's panel gets from the shell: the shared layers the map draws,
// the selection, and the actions that move the map, switch tabs or refresh.
import type { AlertOut, BBox, ClientConfig, DatasetOut, Feature, FeatureCollection } from "./api/client";

/** Areas filled with each feature's `color`; a click on one gives back its id. */
export type CellLayer = { data: FeatureCollection; onPick?: (id: string) => void };

export type ShellContext = {
  config: ClientConfig | null;
  user: string;
  /** The map's current view. */
  bounds: BBox | null;

  // the shared layers, refreshed together after every change
  detections: FeatureCollection;
  queue: Feature[];
  sources: FeatureCollection;
  facilities: FeatureCollection;
  watches: FeatureCollection;
  alerts: AlertOut[];
  datasets: DatasetOut[];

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
};
