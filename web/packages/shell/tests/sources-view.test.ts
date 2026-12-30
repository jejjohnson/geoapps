// The Sources app's levels and time bar; run with `npm test` in web/.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { KindOut } from "../src/api/client.ts";
import {
  activeSources, around, barRange, groups, hexagons, kept, nearest, NO_GROUP, perMonth, plumesOf, presets, ranked, showing, sourcesOf, within,
} from "../src/apps/attribute/view.ts";
import { AREA, FLUX } from "./sizes.ts";

const KINDS = [{ name: "plume", size: FLUX }, { name: "patch", size: AREA }] as KindOut[];
const source = (id: number, lon: number, lat: number, properties = {}) => ({
  type: "Feature" as const, id, geometry: { type: "Point", coordinates: [lon, lat] }, properties: { name: `S${id}`, event_kind: "plume", ...properties },
});
const plume = (id: number, source_id: number | null, day: string, size: number | null, properties = {}) => ({
  type: "Feature" as const, id, geometry: null, properties: { source_id, observed_at: `${day}T10:00:00Z`, size, status: "validated", sensor: "EMIT", ...properties },
});

const sources = sourcesOf([
  source(1, -103.5, 31.9, { country: "United States", basin: "Permian", sector: "Oil and Gas" }),
  source(2, -103.4, 31.9, { country: "United States", basin: "Permian", sector: "Oil and Gas" }),
  source(3, 54, 39, { country: "Turkmenistan", basin: "South Caspian", sector: "Oil and Gas" }),
  source(4, 77, 28, { country: "India", basin: null, sector: "Waste" }),
], KINDS);
// newest first, as the API sends them
const plumes = plumesOf([
  plume(16, null, "2026-11-23", 9000),
  plume(15, 4, "2026-11-20", 500),
  plume(14, 3, "2026-11-02", null),
  plume(13, 2, "2026-10-01", 3000, { status: "rejected" }),
  plume(12, 1, "2026-09-10", 400),
  plume(11, 2, "2026-09-02", 1000, { sensor: "Sentinel-2" }),
  plume(10, 1, "2024-02-29", 200),
]);
const ids = (list: { id: number }[]) => list.map((p) => p.id);

test("a window counts its first day and not its last", () => {
  assert.deepEqual(ids(within(plumes, ["2026-09-02", "2026-11-20"])), [11, 12, 13, 14]);
  assert.deepEqual(ids(within(plumes, ["2026-11-20", "2026-11-21"])), [15]);
});

test("a picked plume is taken out of the filters that hide it, and out of no other", () => {
  const picked = plumes.find((p) => p.id === 13)!;
  const hidden = { statuses: ["rejected"], sectors: ["Waste", "Oil and Gas"], sensors: ["EMIT", "Sentinel-2"] };
  assert.deepEqual(showing(hidden, picked, sources.get(2)!), { statuses: [], sectors: ["Waste"], sensors: ["Sentinel-2"] });
});

test("a window widens to a plume outside it, and is the same one otherwise", () => {
  const window: [string, string] = ["2026-09-02", "2026-11-20"];
  const at = (day: string) => Date.parse(`${day}T10:00:00Z`);
  assert.equal(around(window, at("2026-11-19")), window);
  assert.deepEqual(around(window, at("2026-11-20")), ["2026-09-02", "2026-11-21"]);
  assert.deepEqual(around(window, at("2024-02-29")), ["2024-02-29", "2026-11-20"]);
});

test("filters leave out statuses, sensors and the sources' sectors", () => {
  assert.deepEqual(ids(kept(plumes, sources, { statuses: ["rejected"], sectors: ["Waste"], sensors: ["Sentinel-2"] })), [10, 12, 14, 16]);
});

test("a source's size is the mean over its measured plumes, and one never measured ranks last", () => {
  const active = activeSources(plumes, sources);
  assert.equal(active.length, 4); // the plume with no source is under none
  assert.deepEqual(ranked(active, "size").map((a) => [a.source.id, a.mean]), [[2, 2000], [4, 500], [1, 300], [3, null]]);
  assert.deepEqual(ranked(active, "plumes").map((a) => a.source.id), [2, 1, 4, 3]);
});

test("sources of two kinds rank by how many times their own typical size they are", () => {
  const two = sourcesOf([source(1, 0, 0, { event_kind: "plume" }), source(2, 1, 1, { event_kind: "patch" })], KINDS);
  // 500 kg/h is 5 times the typical flux, and 80 km² 8 times the typical area
  const active = activeSources(plumesOf([plume(1, 1, "2026-01-01", 500), plume(2, 2, "2026-01-01", 80)]), two);
  assert.deepEqual(ranked(active, "size").map((a) => a.source.id), [2, 1]);
});

test("sources outside every basin are a group of their own, listed last", () => {
  const active = activeSources(plumes, sources);
  assert.deepEqual(groups(active, "basin"), [{ group: "Permian", n: 2 }, { group: "South Caspian", n: 1 }, { group: NO_GROUP, n: 1 }]);
  assert.deepEqual(groups(active, "country").map((g) => g.group), ["United States", "India", "Turkmenistan"]);
});

test("the presets end with the newest plume, inside the bar", () => {
  const range = barRange(plumes, "2026-12-23")!;
  assert.deepEqual(range, ["2024-02-01", "2026-12-24"]);
  assert.deepEqual(presets(plumes, range).map((p) => p.window), [["2026-08-26", "2026-11-24"], ["2025-11-24", "2026-11-24"], range]);
  assert.equal(presets(plumes, ["2026-11-01", "2026-12-24"])[0]!.window[0], "2026-11-01");
  assert.equal(barRange([], "2026-12-23"), null);
});

test("every month of the bar has a bar, empty ones too", () => {
  const months = perMonth(plumes, ["2024-02-01", "2026-12-24"]);
  assert.equal(months.length, 35);
  assert.deepEqual(months.filter((m) => m.n), [{ month: "2024-02", n: 1 }, { month: "2026-09", n: 2 }, { month: "2026-10", n: 1 }, { month: "2026-11", n: 3 }]);
});

test("a hexagon holds the sources inside it, and finer ones part them", () => {
  const active = activeSources(plumes, sources);
  const world = hexagons(active, 1, 11);
  assert.deepEqual(world.map((h) => h.active.length).sort(), [1, 1, 2]);
  assert.equal(hexagons(active, 10, 11).length, 4);
  for (const { ring, active: inside } of world) {
    const [lons, lats] = [ring.map((p) => p[0]), ring.map((p) => p[1])];
    for (const { source: s } of inside) {
      assert.ok(Math.min(...lons) - 1 < s.at[0] && s.at[0] < Math.max(...lons) + 1);
      assert.ok(Math.min(...lats) - 1 < s.at[1] && s.at[1] < Math.max(...lats) + 1);
    }
  }
  assert.equal(nearest(active, [60, 35])?.source.id, 3);
  assert.equal(nearest([], [0, 0]), undefined);
});
