// @geoapps/shell: the shell, its app registry and the five core apps
// (docs/design/06-plug-ins.md). geoapps' own web build and every plug-in's do
//
//   import { App, coreApps, registerApp } from "@geoapps/shell";
//   import "@geoapps/shell/styles.css";
//   registerApp(...coreApps);            // then the plug-in's own apps
//
// and render <App />. The offline basemap and the favicon are in the package's
// public/ folder, which the build serves as its publicDir.
export { App } from "./App";
export { coreApps } from "./apps";
export type { MapStage, ShellContext, StagePick, TileLayer } from "./context";
export { NumberWithBadge, ProvenanceBadge } from "./Provenance";
export { registerApp, registeredApps, type AppSpec } from "./registry";
export { geometryBounds, STATUS_COLOR } from "./map/MapView";
export * from "./api/client";
