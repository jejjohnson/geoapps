// What the Satellites app shows at a moment (#104); run with `npm test` in web/.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { AvailableOut, FrameSpanOut, SatelliteOut, SatellitePassOut } from "../src/api/client.ts";
import { byGroup, frameAt, frameCount, frameIndex, frameTiles, hasMoved, inFocus, nearestPass, presets, summary, timeText, tooWide } from "../src/apps/satellites/view.ts";

const at = (text: string) => Date.parse(text);
// two hours of a full disk every ten minutes, with the frames between 01:00 and 02:00 missing
const DISK: FrameSpanOut[] = [
  { start: "2026-12-20T00:00:00Z", end: "2026-12-20T01:00:00Z", every_s: 600 },
  { start: "2026-12-20T02:00:00Z", end: "2026-12-20T02:30:00Z", every_s: 600 },
];
const satellite = (part: Partial<SatelliteOut>): SatelliteOut => ({
  name: "GOES-19", group: "Every 10 minutes", about: "", kind: "frames", tiles: "https://tiles/{time}/{z}/{y}/{x}.png",
  whole_days: false, max_zoom: 7, credit: "", ...part,
});
const pass = (t: string): SatellitePassOut => ({ t, cloud: null, scenes: [] });
const has = (part: Partial<AvailableOut>): AvailableOut => ({ in_view: true, passes: [], more: false, spans: [], ...part });

test("frames are numbered across a gap, both ways", () => {
  assert.equal(frameCount(DISK), 11);
  assert.equal(frameAt(DISK, 6), at("2026-12-20T01:00:00Z"));
  assert.equal(frameAt(DISK, 7), at("2026-12-20T02:00:00Z"));
  assert.throws(() => frameAt(DISK, 11), RangeError);
  for (let i = 0; i < 11; i++) assert.equal(frameIndex(DISK, frameAt(DISK, i)), i);
});

test("a moment shows the last frame before it, and the ends beyond them", () => {
  assert.equal(frameIndex(DISK, at("2026-12-20T00:19:00Z")), 1);
  assert.equal(frameIndex(DISK, at("2026-12-20T01:40:00Z")), 6, "in the gap, the frame before it");
  assert.equal(frameIndex(DISK, at("2026-12-01T00:00:00Z")), 0);
  assert.equal(frameIndex(DISK, Infinity), 10);
});

test("an overpass at 17:41 finds the same day's image, not the next one", () => {
  const days: FrameSpanOut[] = [{ start: "2026-12-01T00:00:00Z", end: "2026-12-20T00:00:00Z", every_s: 86400 }];
  assert.equal(frameAt(days, frameIndex(days, at("2026-12-12T17:41:00Z"))), at("2026-12-12T00:00:00Z"));
});

test("the nearest overpass, the newest by default", () => {
  const passes = [pass("2026-12-20T17:41:00Z"), pass("2026-12-15T17:41:00Z"), pass("2026-12-10T17:41:00Z")];
  assert.equal(nearestPass(passes, Infinity), passes[0]);
  assert.equal(nearestPass(passes, at("2026-12-13T17:00:00Z")), passes[1]);
  assert.equal(nearestPass([], 0), undefined);
});

test("a tile's address carries a day or an instant, as its layer wants", () => {
  const t = at("2026-12-20T02:10:00Z");
  assert.equal(frameTiles(satellite({}), t), "https://tiles/2026-12-20T02:10:00Z/{z}/{y}/{x}.png");
  assert.equal(frameTiles(satellite({ whole_days: true }), t), "https://tiles/2026-12-20/{z}/{y}/{x}.png");
});

test("what a satellite has, in words", () => {
  const s2 = satellite({ kind: "scenes" });
  assert.equal(summary(s2, has({ passes: [pass("2026-12-20T17:41:00Z")] })), "1 pass");
  assert.equal(summary(s2, has({ passes: [pass("2026-12-20T17:41:00Z"), pass("2026-12-10T17:41:00Z")], more: true })), "2 passes or more");
  assert.equal(summary(satellite({}), has({ spans: DISK })), "11 images");
  assert.equal(summary(satellite({}), has({ in_view: false })), "out of sight");
  assert.equal(timeText(at("2026-12-20T02:10:00Z")), "20 Dec 2026, 02:10 UTC");
  assert.equal(timeText(at("2026-12-20T00:00:00Z"), true), "20 Dec 2026");
});

test("windows end with today, and groups keep their order", () => {
  assert.deepEqual(presets("2026-12-24")[0], { label: "Last 7 days", window: ["2026-12-18", "2026-12-25"] });
  const list = [satellite({ name: "a", group: "x" }), satellite({ name: "b", group: "y" }), satellite({ name: "c", group: "x" })];
  assert.deepEqual(byGroup(list).map(([g, m]) => [g, m.map((s) => s.name)]), [["x", ["a", "c"]], ["y", ["b"]]]);
});

test("a view too wide to list", () => {
  assert.ok(tooWide([-180, -60, 180, 80]));
  assert.ok(!tooWide([-105, 30, -100, 33]));
});

test("a view has moved once an edge leaves by a tenth of the box", () => {
  const box: [number, number, number, number] = [-104, 31, -102, 33];
  assert.ok(!hasMoved(box, [-104, 31.15, -102, 32.85]));
  assert.ok(hasMoved(box, [-103.7, 31, -101.7, 33]));
  assert.ok(hasMoved(box, [-103.1, 31.9, -102.9, 32.1]), "zoomed in");
});

test("a coarse image's box is wider the lower its last zoom, around the same middle", () => {
  assert.deepEqual(inFocus([-105, 31, -101, 33], 7), [-103 - 360 / 128, 32 - 180 / 128, -103 + 360 / 128, 32 + 180 / 128]);
  assert.equal(inFocus([-105, 80, -101, 84], 3)[3], 85);
});
