import type { Num } from "./api/client";

const MEANS: Record<Num["kind"], string> = {
  held: "Held: a fact from our database",
  catalog: "Catalog: a fact about what exists, from catalog metadata",
  estimate: "Estimate",
};

/** Where a number comes from: held, catalog or estimate; hovering says what it rests on. */
export function ProvenanceBadge({ kind, restsOn }: { kind: Num["kind"]; restsOn?: string | null }) {
  const title = restsOn ? `${MEANS[kind]}: ${restsOn}` : MEANS[kind];
  return (
    <span className={`prov prov-${kind}`} title={title}>
      {kind}
    </span>
  );
}

/** A number with its badge, or a dash where the window has none. */
export function NumberWithBadge({ num, digits = 0, unit = "" }: { num: Num | null | undefined; digits?: number; unit?: string }) {
  if (!num) return <span className="muted">–</span>;
  return (
    <span className="num">
      {num.value.toFixed(digits)}
      {unit && ` ${unit}`} <ProvenanceBadge kind={num.kind} restsOn={num.rests_on} />
    </span>
  );
}
