// The five core apps, as the registry takes them. Each adapts its panel to the
// shell's context; the panels themselves know nothing about the registry.
import { useEffect } from "react";
import type { ShellContext } from "../context";
import type { AppSpec } from "../registry";
import { SourcePanel } from "./attribute/SourcePanel";
import { Explorer } from "./explore/Explorer";
import { QueuePanel } from "./label/QueuePanel";
import { SatellitesPanel } from "./satellites/SatellitesPanel";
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
      kinds={shell.kinds}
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

function Watches({ shell }: { shell: ShellContext }) {
  return (
    <AlertsPanel
      alerts={shell.alerts}
      kinds={shell.kinds}
      bounds={shell.bounds}
      onChanged={shell.changed}
      onFocusDetection={shell.select}
      onFocusSource={shell.selectSource}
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
  { id: "sources", label: "Sources", Panel: SourcePanel },
  {
    id: "alerts",
    label: "Watches",
    Panel: Watches,
    badge: ({ alerts }) => alerts.filter((a) => a.state === "raised").length || null,
  },
  { id: "explore", label: "Explore", Panel: Explorer },
  { id: "satellites", label: "Satellites", Panel: SatellitesPanel },
];
