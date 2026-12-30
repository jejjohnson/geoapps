import { useState } from "react";
import { api, type AlertOut, type BBox, type KindOut } from "../../api/client";
import { sizeName, sizeOfKind, sizeText } from "../../text";

type Props = {
  alerts: AlertOut[];
  bounds: BBox | null;
  kinds: KindOut[];
  onChanged: (message: string) => void;
  onFocusDetection: (id: number) => void;
  onFocusSource: (id: number) => void;
};

const REASONS = ["not a plume", "wrong source", "below my threshold", "already known"];
const SOURCE_REASONS = ["already known", "no longer watched"];

/** What a source's alert says: how long without a clear look, and the rule it crossed. */
function whyOverdue(a: AlertOut): string {
  const since = a.since?.slice(0, 10) ?? "";
  return a.rule === "overdue"
    ? `no clear look since ${since}, overdue ${(a.value ?? 0).toFixed(1)}`
    : `no clear look since ${since}, target every ${a.value} days`;
}

/** Watchlist: watches over an area, and the alerts a confirmed plume or an overdue source raises. */
export function AlertsPanel({ alerts, bounds, kinds, onChanged, onFocusDetection, onFocusSource }: Props) {
  const [name, setName] = useState("");
  const [minSize, setMinSize] = useState("");
  const [chosen, setChosen] = useState<string | null>(null);
  const kind = kinds.find((k) => k.name === chosen) ?? kinds[0];
  const [error, setError] = useState<string | null>(null);

  async function watchView() {
    if (!bounds || !kind) return;
    const [w, s, e, n] = bounds;
    setError(null);
    try {
      await api.createWatch({
        name: name || "My view",
        kind: kind.name,
        min_size: kind.size && minSize ? Number(minSize) : null,
        geometry: { type: "Polygon", coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] },
      });
      setName("");
      onChanged("Watch created over the current view");
    } catch (e) {
      setError(String(e));
    }
  }

  async function patch(a: AlertOut, state: "seen" | "kept" | "dismissed", reason?: string) {
    await api.patchAlert(a.id, { state, reason: reason ?? null });
    onChanged(state === "dismissed" ? `Alert dismissed: ${reason}` : `Alert marked ${state}`);
  }

  return (
    <div className="panel-body">
      <div className="card">
        <div className="card-head">
          <strong>Watch this view</strong>
        </div>
        <input className="input" placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
        {kinds.length > 1 && (
          <select
            className="input"
            aria-label="What to watch for"
            value={kind?.name}
            onChange={(e) => {
              setChosen(e.target.value);
              // a minimum typed for one kind is in another unit than the next one's
              setMinSize("");
            }}
          >
            {kinds.map((k) => (
              <option key={k.name} value={k.name}>
                {k.title}
              </option>
            ))}
          </select>
        )}
        {kind?.size && (
          <input
            className="input"
            placeholder={`Minimum ${sizeName(kind.size)}, ${kind.size.unit} (optional)`}
            inputMode="decimal"
            value={minSize}
            onChange={(e) => setMinSize(e.target.value)}
          />
        )}
        <button className="btn" onClick={watchView} disabled={!bounds || !kind}>
          Create watch
        </button>
        {error && <p className="error">{error}</p>}
        <p className="hint">Confirmed plumes raise alerts, and so do sources that go too long without a clear look. Outbound notifications come later; alerts land here.</p>
      </div>
      {alerts.length === 0 && <p className="empty">No alerts yet.</p>}
      <ul className="list alerts">
        {alerts.map((a) => (
          <li key={a.id} className={`alert alert-${a.state}`}>
            <div className="row spread">
              {a.source ? (
                <button className="link" onClick={() => onFocusSource(a.source?.id as number)}>
                  {String(a.source.name)}
                </button>
              ) : (
                <button className="link" onClick={() => onFocusDetection(a.detection?.id as number)}>
                  Plume #{String(a.detection?.id)}
                </button>
              )}
              <span className={`pill pill-${a.state}`}>{a.state}</span>
            </div>
            <div className="muted">
              {a.watch.name as string} · {a.source ? whyOverdue(a) : sizeText(a.detection?.size, sizeOfKind(kinds, a.detection?.kind))}
            </div>
            {a.state !== "dismissed" && a.state !== "kept" && (
              <div className="row wrap">
                <button className="btn btn-small" onClick={() => patch(a, "kept")}>
                  Keep
                </button>
                <select
                  className="input input-small"
                  value=""
                  onChange={(e) => e.target.value && patch(a, "dismissed", e.target.value)}
                >
                  <option value="">Dismiss because…</option>
                  {(a.source ? SOURCE_REASONS : REASONS).map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              </div>
            )}
            {a.reason && <div className="muted">“{a.reason}”</div>}
          </li>
        ))}
      </ul>
    </div>
  );
}
