// How two kinds' sizes are read, for the tests: methane's, as the API gives it, and a made-up one.
import type { Size } from "../src/text.ts";

export const FLUX: Size = { mark: "q_kg_h", name: "Flux", unit: "kg/h", typical: 100, sigma_mark: "q_sigma_kg_h", digits: 0 };
export const AREA: Size = { mark: "area_km2", name: "Area", unit: "km²", typical: 10, sigma_mark: null, digits: 1 };
