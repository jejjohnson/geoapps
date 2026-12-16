// geoapps' own web build: the shell with the four core apps. A plug-in's web build
// is the same file with its own apps registered after these (docs/design/06-plug-ins.md).
import { App, coreApps, registerApp } from "@geoapps/shell";
import "@geoapps/shell/styles.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

registerApp(...coreApps);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
