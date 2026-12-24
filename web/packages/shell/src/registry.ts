// The app registry (docs/design/06-plug-ins.md, #49). The shell draws one tab per
// registered app, in registration order, with the Jobs tab last. geoapps' own web
// build registers the five core apps; a plug-in's web build registers them and its own.
import type { ComponentType } from "react";
import type { ShellContext } from "./context";

export type AppSpec = {
  /** Unique across the registered apps; the shell's map selects "validate" and "sources" by id. */
  id: string;
  label: string;
  Panel: ComponentType<{ shell: ShellContext }>;
  /** A count on the tab, or nothing. */
  badge?: (shell: ShellContext) => string | number | null;
};

const REGISTRY: AppSpec[] = [];

export function registerApp(...apps: AppSpec[]): void {
  for (const app of apps) {
    if (REGISTRY.some((a) => a.id === app.id) || app.id === "jobs") {
      throw new Error(`an app with id "${app.id}" is already registered`);
    }
    REGISTRY.push(app);
  }
}

export function registeredApps(): readonly AppSpec[] {
  return REGISTRY;
}
