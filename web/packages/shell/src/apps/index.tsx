// The four core apps, as the registry takes them. Each adapts its panel to the
// shell's context; the panels themselves know nothing about the registry.
import { useEffect } from "react";
import type { ShellContext } from "../context";
import { geometryBounds } from "../map/MapView";
import type { AppSpec } from "../registry";
import { SourcePanel } from "./attribute/SourcePanel";
import { ExplorerPanel } from "./explore/ExplorerPanel";
import { QueuePanel } from "./label/QueuePanel";
import { AlertsPanel } from "./watch/AlertsPanel";

function Validate({ shell }: { shell: ShellContext }) {
  const { queue, selectedId, setSelected } = shell;
  // the first queued plume is selected so an analyst can start with one key press
  useEffect(() => {
    if (selectedId === null && queue[0]) setSelected(queue[0].id as number);
  }, [queue, selectedId, setSelected]);
  return (
    <QueuePanel
      queue={queue}
      selectedId={selectedId}
      onSelect={shell.select}
      onOpenSource={(id) => {
        shell.selectSource(id);
        shell.setTab("sources");
      }}
      onChanged={shell.changed}
    />
  );
}

function Sources({ shell }: { shell: ShellContext }) {
  return (
    <SourcePanel
      sources={shell.sources.features}
      selectedSourceId={shell.selectedSourceId}
      onSelectSource={shell.selectSource}
      onSelectDetection={shell.select}
      onChanged={shell.changed}
    />
  );
}

function Watches({ shell }: { shell: ShellContext }) {
  return (
    <AlertsPanel
      alerts={shell.alerts}
      bounds={shell.bounds}
      onChanged={shell.changed}
      onFocusDetection={shell.select}
      onFocusSource={shell.selectSource}
    />
  );
}

function Explore({ shell }: { shell: ShellContext }) {
  return (
    <ExplorerPanel
      config={shell.config}
      bounds={shell.bounds}
      onScenes={shell.setScenes}
      onPreview={shell.setCogTiles}
      onFocus={(f) => {
        const b = geometryBounds(f.geometry);
        if (b) shell.focus(b);
      }}
    />
  );
}

export const coreApps: AppSpec[] = [
  {
    id: "validate",
    label: "Validate",
    Panel: Validate,
    badge: ({ queue }) => (queue.length === 0 ? null : queue.length >= 200 ? "200+" : queue.length),
  },
  { id: "sources", label: "Sources", Panel: Sources },
  {
    id: "alerts",
    label: "Watches",
    Panel: Watches,
    badge: ({ alerts }) => alerts.filter((a) => a.state === "raised").length || null,
  },
  { id: "explore", label: "Explore", Panel: Explore },
];
