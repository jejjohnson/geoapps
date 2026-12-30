// The Explorer's address and window (#99); run with `npm test` in web/.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { Reach, SourceLooks, SourceRow } from "../src/api/client.ts";
import {
  clearShots, colorOf, counted, decode, encode, initialState, legend, longestFirst, looksPerMonth, medianWait, NEVER, open, presets, reachText, shotOf, sinceColor, SINCE, unseenCounts, valueText, waited, type ExplorerState,
} from "../src/apps/explore/state.ts";
import { moveWindow } from "../src/time.ts";
import { AREA, FLUX } from "./sizes.ts";

const TODAY = "2026-12-16";

test("a link opens the view it was copied from", () => {
  const views: ExplorerState[] = [
    initialState(TODAY),
    { zoom: "region", region: "location:3", t0: "2026-09-01", t1: "2026-12-01", sensors: ["EMIT", "Sentinel-2"], size: "small", stat: "gap" },
    { zoom: "region", region: "-104,31.6,-103,32.3", t0: "2026-09-01", t1: "2026-12-01", sensors: [], size: "large", stat: "staleness" },
    { zoom: "source", region: "ref:1", source: 7, t0: "2025-12-16", t1: TODAY, sensors: ["EMIT"], size: "small", stat: "" },
  ];
  // compared as JSON: a region left out and one that is undefined are the same view
  for (const view of views) assert.deepEqual(JSON.parse(JSON.stringify(decode(encode(view), TODAY))), JSON.parse(JSON.stringify(view)));
});

test("an address that makes no sense falls back to the defaults", () => {
  const start = JSON.stringify(initialState(TODAY));
  for (const search of ["", "?zoom=moon", "?zoom=source", "?t0=2026-12-01&t1=2026-11-01", "?t0=soon&t1=later", "?t0=2027-01-01&t1=2027-02-01", "?stat=staleness", "?stat=constructor"])
    assert.equal(JSON.stringify(decode(search, TODAY)), start, search);
});

test("the presets end today, and a season is the last full one", () => {
  assert.deepEqual(presets(TODAY).map((p) => p.window), [
    ["2026-09-17", "2026-12-16"],
    ["2025-12-16", "2026-12-16"],
    ["2026-09-01", "2026-12-01"],
  ]);
  const season = (day: string) => presets(day)[2]!.window;
  assert.deepEqual(season("2027-02-10"), ["2026-09-01", "2026-12-01"]);
  assert.deepEqual(season("2027-03-01"), ["2026-12-01", "2027-03-01"]);
});

test("a detection limit's colours run over the range of its kind's sizes, in its unit", () => {
  assert.deepEqual(legend("limit", FLUX).map((s) => s.from), ["80 kg/h", "664", "1248", "1832", "2416"]);
  assert.equal(valueText("limit", 612.4, FLUX), "612 kg/h");
  assert.deepEqual(legend("limit", AREA).map((s) => s.from), ["8.0 km²", "66.4", "124.8", "183.2", "241.6"]);
  assert.equal(colorOf("limit", 100, AREA), legend("limit", AREA)[1]!.color);
});

test("another zoom keeps the window and the sensors", () => {
  const globe = { ...initialState(TODAY), sensors: ["EMIT"], stat: "gap" };
  const region = open(globe, { zoom: "region", region: "location:1" });
  assert.deepEqual([region.stat, region.t0, region.sensors], ["staleness", globe.t0, ["EMIT"]]);
  // back up by the breadcrumb
  assert.equal(open(region, { zoom: "globe" }).stat, "revisit");
  // another region of the same zoom keeps the statistic
  assert.equal(open({ ...region, stat: "gap" }, { zoom: "region", region: "ref:1" }).stat, "gap");
});

test("dragging the window keeps it in range and at least a day long", () => {
  const range: [string, string] = ["2026-01-01", "2026-12-16"];
  const w: [string, string] = ["2026-09-17", "2026-12-16"];
  assert.deepEqual(moveWindow(w, "start", 10, range), ["2026-09-27", "2026-12-16"]);
  assert.deepEqual(moveWindow(w, "start", 1000, range), ["2026-12-15", "2026-12-16"]);
  assert.deepEqual(moveWindow(w, "end", -1000, range), ["2026-09-17", "2026-09-18"]);
  assert.deepEqual(moveWindow(w, "end", 5, range), w);
  assert.deepEqual(moveWindow(w, "both", -30, range), ["2026-08-18", "2026-11-16"]);
  assert.deepEqual(moveWindow(w, "both", -1000, range), ["2026-01-01", "2026-04-01"]);
});

test("a cell's colour is its step in the legend, and never has its own", () => {
  const steps = legend("revisit", FLUX).map((s) => s.color);
  assert.equal(colorOf("revisit", 2, FLUX), steps[0]);
  assert.equal(colorOf("revisit", 11, FLUX), steps[1]);
  assert.equal(colorOf("revisit", 400, FLUX), steps[4]);
  assert.equal(colorOf("unseen", 1, FLUX), legend("unseen", FLUX)[4]!.color);
  assert.equal(colorOf("revisit", null, FLUX), NEVER);
  assert.deepEqual([valueText("unseen", 0.08, FLUX), valueText("revisit", 8.18, FLUX), valueText("gap", null, FLUX)], ["8 %", "8.2 d", "never"]);
});

const REACH: Reach = {
  newest_plume: "2026-11-23T18:00:00Z",
  sensors: [
    { sensor: "EnMAP", strength: 399, plumes: 0, fine: true },
    { sensor: "PRISMA", strength: 456, plumes: 0, fine: true },
    { sensor: "EMIT", strength: 608.4, plumes: 90, fine: true },
    { sensor: "Landsat", strength: 2088, plumes: 40, fine: false },
    { sensor: "Sentinel-2", strength: 2444, plumes: 120, fine: false },
  ],
};

test("the size of a leak picks the satellites that can see it, unless some are named", () => {
  const at = (part: Partial<ExplorerState>) => counted({ zoom: "region", sensors: [], size: "small", ...part }, REACH, ["EMIT", "EnMAP", "Sentinel-1"]);
  assert.deepEqual(at({}), ["EnMAP", "PRISMA", "EMIT"]);
  assert.deepEqual(at({ size: "large" }), ["EnMAP", "PRISMA", "EMIT", "Landsat", "Sentinel-2", "Sentinel-1"]);
  assert.deepEqual(at({ sensors: ["Landsat"] }), ["Landsat"]);
  // the world has no one reach, and neither has a region whose plumes nobody measured
  assert.deepEqual(at({ zoom: "globe" }), []);
  assert.deepEqual(counted({ zoom: "region", sensors: [], size: "small" }, { ...REACH, sensors: REACH.sensors.slice(3) }, ["EMIT"]), []);
});

test("the line under the groups names the satellites that saw anything, and how weak a leak", () => {
  // PRISMA has no catalog and no plume here, so it is not named
  assert.equal(reachText(["EnMAP", "PRISMA", "EMIT"], "small", REACH, ["EMIT", "EnMAP"], FLUX), "Counting EnMAP and EMIT. Nine in ten of the plumes reported from EMIT are above 610 kg/h.");
  assert.match(reachText(["EMIT", "Sentinel-2", "Landsat"], "large", REACH, [], FLUX), /from Sentinel-2 are above 2,400 kg\/h/);
});

const row = (id: number, days: number | null) => ({ id, since_clear: days === null ? null : { value: days, kind: "estimate", rests_on: "x" } }) as SourceRow;

test("the sources never seen come first, then the longest wait", () => {
  const rows = [row(1, 3.9), row(2, null), row(3, 200), row(4, 40), row(5, 90)];
  assert.deepEqual(longestFirst(rows).map((r) => r.id), [2, 3, 5, 4, 1]);
  assert.equal(medianWait(rows), 90);
  assert.equal(medianWait([row(1, 5), row(2, null), row(3, null)]), null);
  assert.deepEqual([null, 0.4, 1.9, 1234.5].map(waited), ["never", "under a day", "1 day", "1,234 days"]);
  assert.deepEqual([29.9, 30, 400].map(sinceColor), [SINCE[0]!.color, SINCE[1]!.color, SINCE[3]!.color]);
});

test("the unseen sources are counted by why, the commonest first", () => {
  const rows = (["cloudy", "dark", null, "dark"] as const).map((unseen_because) => ({ unseen_because }));
  assert.deepEqual(unseenCounts(rows), [["dark", 2], ["cloudy", 1]]);
  assert.deepEqual(unseenCounts([]), []);
});

test("a week's looks go to the month of its Monday, or to the bar's first", () => {
  const week = (day: string, value: number) => ({ week: day, looks: { value, kind: "estimate" as const, rests_on: "x" } });
  assert.deepEqual(looksPerMonth([week("2026-08-31", 1), week("2026-09-28", 2), week("2026-11-02", 0.5)], ["2026-09-03", "2026-12-01"]), [
    { month: "2026-09", n: 3 },
    { month: "2026-10", n: 0 },
    { month: "2026-11", n: 0.5 },
  ]);
});

test("a pass with no image of its own shows the nearest clear one that has", () => {
  const pass = (t: string, sensor: string, look: string) => ({ t: `${t}T17:00:00Z`, sensor, look }) as SourceLooks["passes"][number];
  const passes = [
    pass("2026-12-01", "Sentinel-2", "likely_clear"), pass("2026-12-03", "Sentinel-2", "likely_cloudy"), pass("2026-12-05", "EMIT", "likely_clear"),
    pass("2026-12-06", "Landsat", "plume"), pass("2026-12-09", "Sentinel-2", "likely_cloudy"),
  ];
  const onMap = new Set(["Sentinel-2", "Landsat"]);
  assert.deepEqual(clearShots(passes, onMap), [0, 3]);
  assert.equal(shotOf(passes, null, onMap), 3); // none picked: the newest clear one
  assert.equal(shotOf(passes, 2, onMap), 3); // EMIT has none, and Landsat's is a day away
  assert.equal(shotOf(passes, 1, onMap), 1); // a cloudy one is shown when it is asked for
  assert.equal(shotOf(passes, 2, new Set()), null);
});
