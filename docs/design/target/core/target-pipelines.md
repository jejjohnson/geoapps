# Target: pipelines, contracts and streams

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; the shared half of [07](../../07-workbench-and-lab.md) (decided in review, tracked in #82), with [02](../../02-end-to-end-pipeline.md) and workstream K of the design plan

Every app reads what pipelines produce; the Lab is where they are built and promoted. This page is what every app can rely on about them.

## A pipeline is a graph between two contracts

A pipeline is a pipekit `Graph`, saved with `dumps` and loaded with `loads_sandboxed` (which builds nothing that is not on the allowlist). An **ingest adapter** turns a product into a contract the science can rely on, and a **record adapter** turns the result contract into database rows. Blocks nest (a block can be a pipeline), and a second product (a wind field) comes in on its own lane and joins through explicit alignment operators.

## A contract is a level, a quantity and a shape

- **Level** (geostack #486): L0 unstructured, L1 structured, L2 retrieved, L3 gridded or objects, L4 model-informed (forecast, analysis or reanalysis), L5 derived products. Plume masks are L3, a flux is L4, persistence is L5.
- **Quantity**: a CF-style variable with canonical units; adapters convert on the way in.
- **Shape**: scene, field or collection, which decides the carrier and where its operators live.

The contracts live in `geotoolz-contracts`, the mechanism (typed ports) in pipekit; geoapps only uses them.

## Streams: production and sandbox

Every run writes to a stream. Only the **production** stream's records reach the queue, alerts, events, exports and L5 products; Build, Compare, what-ifs and Research write to **sandbox** streams that reach none of them (gate J3).

**Promotion** makes a version the one production runs on a stream. It is a row with a `valid` range, promoted from, by whom and on what evidence; rolling back is promoting the old version again. Whether the archive is reprocessed depends on the comparison: *identical* promotes, *compatible* promotes without backfill, *breaking* runs in shadow, backfills, goes to review and then switches. Labels carry over to reprocessed detections when IoU ≥ 0.5 (gate E1), and what does not match becomes a list of disagreements in the Labeller's queue. An L5 product is built from one pipeline version and says which.

## Every record names how it was made

A record names its run, the run its recipe (the pipeline by content hash), its model versions by reference and its pinned data snapshots, so anything can be rebuilt and every app can show "made by v3, promoted 2 Nov" ([target-provenance](target-provenance.md)).
