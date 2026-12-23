// The Explorer's address and window (#99); run with `npm test` in web/.
import assert from "node:assert/strict";
import { test } from "node:test";
import { colorOf, decode, encode, initialState, legend, NEVER, open, presets, valueText, type ExplorerState } from "../src/apps/explore/state.ts";
import { moveWindow } from "../src/time.ts";

const TODAY = "2026-12-16";

test("a link opens the view it was copied from", () => {
  const views: ExplorerState[] = [
    initialState(TODAY),
    { zoom: "region", region: "location:3", t0: "2026-09-01", t1: "2026-12-01", sensors: ["EMIT", "Sentinel-2"], stat: "gap" },
    { zoom: "region", region: "-104,31.6,-103,32.3", t0: "2026-09-01", t1: "2026-12-01", sensors: [], stat: "staleness" },
    { zoom: "source", region: "ref:1", source: 7, t0: "2025-12-16", t1: TODAY, sensors: ["EMIT"], stat: "" },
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
  assert.deepEqual(presets(TODAY).map((p) => [p.t0, p.t1]), [
    ["2026-09-17", "2026-12-16"],
    ["2025-12-16", "2026-12-16"],
    ["2026-09-01", "2026-12-01"],
  ]);
  const season = (day: string) => presets(day)[2]!;
  assert.deepEqual([season("2027-02-10").t0, season("2027-02-10").t1], ["2026-09-01", "2026-12-01"]);
  assert.deepEqual([season("2027-03-01").t0, season("2027-03-01").t1], ["2026-12-01", "2027-03-01"]);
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
  const steps = legend("revisit").map((s) => s.color);
  assert.equal(colorOf("revisit", 2), steps[0]);
  assert.equal(colorOf("revisit", 11), steps[1]);
  assert.equal(colorOf("revisit", 400), steps[4]);
  assert.equal(colorOf("unseen", 1), legend("unseen")[4]!.color);
  assert.equal(colorOf("revisit", null), NEVER);
  assert.deepEqual([valueText("unseen", 0.08), valueText("revisit", 8.18), valueText("gap", null)], ["8 %", "8.2 d", "never"]);
});
