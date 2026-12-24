# Current state: event kinds

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

Every phenomenon is an event kind registered on one core (workstream L). Core code, the schema and the apps never branch on a kind's name; they ask the registry.

## The registry

`geoapps_core.register_kind(EventKind(...))` registers a kind. An `EventKind` holds:

| Field | Meaning | May a plug-in change it? |
|---|---|---|
| `name`, `title` | its id and its display name | the title only |
| `geometry` | one snapshot's geometry, `Point` or `Polygon` | no |
| `marks` | a Pydantic model; marks are validated before a detection is stored (gate L2) | no |
| `link` | how detections chain into events: `same_source`, `overlap`, `overlap_drift`, `contiguous`, `tracker` | no |
| `entities` | the node types it may be attributed to | no |
| `limit_mark` | the mark a look's detection limit is expressed in, which persistence counts against | no |
| `fine_below` | the value of that mark under which an event is small: a sensor whose plumes, taken over the world, reach below it is one that sees small events (Explore) | no |
| `validation` | `per_snapshot`, `per_event` or `trusted_source` | yes |
| `publish` | whether exports are allowed, an embargo, a coarsening grid | yes |

Kinds load through the `geoapps.kinds` entry point, then every extension through `geoapps.kind_extensions` (`extend_kind(name, **changes)`, which refuses any field but the policies). Code that reads a kind's policies calls `get_kind`.

## The one kind that exists: `ch4_plume`

`kinds/ch4-plume` registers the methane plume: a polygon, linked into events by `same_source`, attributable to source, facility, asset, operator and government, with `q_kg_h` as its limit mark and 750 kg/h as the line between the satellites that see small leaks and those that see only large ones. Its marks are the flux `q_kg_h` and its uncertainty, the calibrated probability `p` that the plume is real, the scene's viability, the wind (`wind_u_m_s`, `wind_v_m_s`, `wind_speed_m_s`) and, for a transient event, its total mass.

Behind its `compute` extra it carries the steps `import_eye_on_methane`, `seed_demo`, `seed_permian`, `record_emit_scene` and `fit_ch4_persistence` ([current-pipeline](current-pipeline.md)), and `PlumeSceneResult`, what the EMIT chain hands to geoapps: geoapps-core's result contract (`geoapps_core.result.SceneResult`, the same envelope for every kind) with its candidates' marks bound to `PlumeMarks`, so a plume whose marks do not fit is refused when the JSON is parsed (gate L2). A second kind binds the same envelope to its own marks, `SceneResult[<its marks>]`. How to run it on public data is in [04-running-example-methane](../04-running-example-methane.md).

## Not yet

The other kinds (other trace gases, oil spills, floods, heavy rain, tropical cyclones) exist only as [walkthroughs](../walkthroughs/README.md).
