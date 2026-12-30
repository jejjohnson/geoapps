import { useEffect, useState } from "react";
import { api, type KindOut, type Proposal, type SourceDetail } from "../../api/client";
import { sizeOfKind, sizeText } from "../../text";

const day = (iso?: string | null) => (iso ? iso.slice(0, 10) : "—");

/** One source's events and who is behind it, folded until asked for. */
export function SourceRecord({ id, kinds, onChanged }: { id: number; kinds: KindOut[]; onChanged: (message: string) => void }) {
  const [detail, setDetail] = useState<SourceDetail | null>(null);
  const [proposals, setProposals] = useState<Proposal[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stale = false;
    setDetail(null);
    setProposals(null);
    setError(null);
    api.source(id).then(
      (d) => !stale && setDetail(d),
      (e) => !stale && setError(String(e)),
    );
    return () => {
      stale = true;
    };
  }, [id]);

  async function propose() {
    if (!detail) return;
    try {
      setProposals(await api.propose(detail.id));
    } catch (e) {
      setError(String(e));
    }
  }

  async function decide(p: Proposal, confirm: boolean) {
    try {
      await api.decide(p.id, confirm, detail?.first_seen ?? undefined);
      setDetail(await api.source(detail!.id));
      setProposals((ps) => ps?.filter((x) => x.id !== p.id) ?? null);
      onChanged(confirm ? "Attribution confirmed" : "Proposal rejected");
    } catch (e) {
      setError(String(e));
    }
  }

  if (!detail) return error ? <p className="error">{error}</p> : null;
  return (
    <>
      <details className="card">
        <summary>
          Events <span className="muted">{detail.events.length}</span>
        </summary>
        {detail.events.length === 0 && <p className="hint">Events are chained from validated detections only.</p>}
        <table className="table">
          <tbody>
            {detail.events.map((e) => (
              <tr key={e.id}>
                <td>
                  {day(e.t_b)}
                  {e.t_c !== e.t_b && <> → {day(e.t_c)}</>}
                </td>
                <td>{e.n_detections}×</td>
                <td>{sizeText(e.size_mean, sizeOfKind(kinds, e.kind), "—")}</td>
                <td>
                  <span className={`pill pill-${e.status === "open" ? "raised" : "seen"}`}>{e.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="hint">With no clear looks recorded, an event closes after 30 days without a plume.</p>
      </details>

      <details className="card">
        <summary>Who is behind it</summary>
        {detail.who ? (
          <dl className="marks">
            <dt>Facility</dt>
            <dd>{String(detail.who.facility.name)}</dd>
            <dt>Asset</dt>
            <dd>{detail.who.asset ? String(detail.who.asset.name) : "—"}</dd>
            <dt>Operator</dt>
            <dd>{detail.who.operator ? String(detail.who.operator.org) : "—"}</dd>
            <dt>Government</dt>
            <dd>{detail.who.governments.map((g) => String(g.org)).join(", ") || "—"}</dd>
          </dl>
        ) : (
          <p className="hint">Not attributed yet. Facilities come from an inventory import or an analyst.</p>
        )}
        <button className="btn" onClick={propose}>
          Find nearby facilities
        </button>
        {proposals && proposals.length === 0 && <p className="hint">No facility within 2 km.</p>}
        {proposals?.map((p) => (
          <div key={p.id} className="row spread">
            <span>
              #{p.facility_id} · {Math.round(p.distance_m)} m · p = {p.score.toFixed(2)}
            </span>
            <span className="row">
              <button className="btn btn-small" onClick={() => decide(p, true)}>
                Confirm
              </button>
              <button className="btn btn-small" onClick={() => decide(p, false)}>
                Reject
              </button>
            </span>
          </div>
        ))}
        {error && <p className="error">{error}</p>}
      </details>
    </>
  );
}
