// Sizes in words; run with `npm test` in web/.
import assert from "node:assert/strict";
import { test } from "node:test";
import { sharedSize, sizeName, sizeText } from "../src/text.ts";
import { AREA, FLUX } from "./sizes.ts";

test("a size is written in its own kind's unit and digits", () => {
  assert.equal(sizeText(1234.4, FLUX), "1,234 kg/h");
  assert.equal(sizeText(50.25, AREA), "50.3 km²");
  assert.equal(sizeText(3, null), "3");
});

test("a size nobody measured is called by its kind's name, never 0", () => {
  assert.deepEqual([sizeText(null, FLUX), sizeText(undefined, AREA), sizeText(null, null)], ["no flux", "no area", "no size"]);
  assert.equal(sizeText(null, FLUX, "—"), "—");
});

test("sources of two kinds have no one unit to share", () => {
  assert.equal(sharedSize([FLUX, FLUX]), FLUX);
  assert.equal(sizeName(sharedSize([FLUX, AREA])), "size");
  assert.equal(sharedSize([]), null);
});
