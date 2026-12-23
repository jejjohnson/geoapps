# What is built

Today's layout; [the layout page](design/05-repository-layout.md) says where it is going and in which order.

```
packages/
  geoapps-core      science and rules with no I/O: queue priority, persistence, event chaining,
                    attribution weights, label carry-over, the event-kind registry, config
  geoapps-db        the only code that writes to Postgres: models and repository functions,
                    one module per schema (core, ref, review, attribution, monitor, notify, lineage),
                    and the Alembic migrations
  geoapps-steps     registered steps (ETLs) with typed parameters, and running one job
  geoapps-flows     Prefect: one deployment per step, so every job is a flow run
  geoapps-api       FastAPI, one router per app (explore, label, watch, attribute) beside the
                    shell's routes, reference layers and job submission
kinds/
  ch4-plume         the methane plume kind: its marks, link rule and entities, the Eye on
                    Methane import and the demo plumes, found through entry points
web/                React + TypeScript + Vite + MapLibre shell; types generated from the OpenAPI schema
docs/design/        the design documents
deploy/             compose.local.yml: PostGIS, migrations, api, Prefect and its flows, titiler
                    and web on one machine
```

Working end to end today: detections arrive from an import step as `predicted`; an analyst confirms or rejects each one; confirmed detections chain into events at their source; a source can be attributed to a facility and through it to an asset, an operator and a government, each valid over time; a confirmed detection on a watched area raises an alert, and a dismissal comes back as feedback. Every import records where its data came from and under which licence, and the map credits it.

Registered steps:

| Step | What it does |
|---|---|
| `import_detections` | Any GeoJSON FeatureCollection of detections, for any registered kind. |
| `import_eye_on_methane` | (`kinds/ch4-plume`) Public methane plumes from UNEP IMEO's Eye on Methane, with outlines, sources and sensors ([details](design/04-running-example-methane.md#id-3-public-data-the-eye-on-methane-plumes)). |
| `import_reference_areas` | Basins, countries or concessions from a GeoJSON file of named polygons, with its licence. The Sources app groups the sources by basin, and the Explorer opens each area as a region ([an example](design/04-running-example-methane.md#id-3-public-data-the-eye-on-methane-plumes)). |
| `seed_demo` | (`kinds/ch4-plume`) Synthetic methane plumes around made-up Permian well pads, for tests and offline trials only. |
| `seed_permian` | (`kinds/ch4-plume`) The toy Permian of the design: five sources and 90 days of EMIT looks with their catalog scenes, for tests and offline trials only. |
| `record_emit_scene` | (`kinds/ch4-plume`) One EMIT scene's chain output (a `PlumeSceneResult` as JSON: geoapps-core's result contract, `SceneResult`, with the plume marks): every look at a watch area, every plume as predicted, and the lineage that names the recipe, model and snapshots. The chain itself is GeoStack's, `plumax.pipelines.EmitPlumes`; `run_chain` runs it on a prepared scene over the watched locations and records it the same way. |
| `fit_ch4_persistence` | (`kinds/ch4-plume`) Weekly, and on demand: π_on with its interval for every methane source with a confirmed plume in the period, from its looks through `plumax.population.fit_persistence`, stored under a model version hashed from the observation model. |
| `attach_sources` | Confirmed detections of a kind join the nearest source of that kind, or found a new one (which names them as its discovery) with a candidate watch area. |
| `coverage` | Daily, and on demand: the scenes the configured catalogs list over every area we watch, and from them the overpasses and clear looks per day, H3 cell and sensor, held or only listed. Each look we hold is paired with what the catalog had us expect. |
| `check_overdue` | Daily, after `coverage`: a Watchlist alert for every monitored source that has gone too long without a clear look, against its own clear revisit (from o = 3) or its location's target. |

The map has three basemaps: streets (OpenFreeMap), imagery (EOX Sentinel-2 cloudless) and an offline Natural Earth 1:10m map served by the app itself, with coasts, country and state lines, rivers, lakes, highways, urban areas and place names. If a remote basemap can't be reached, the map falls back to the offline one. `web/scripts/build-basemap.mjs` rebuilds the offline layers from Natural Earth (public domain) and Noto Sans glyphs (SIL OFL).

Of the analysis component, the persistence posterior per location and each event's rate when emitting exist; totals, roll-ups over entities and regions, and their Monte Carlo samples do not yet.

Not built yet, in the order the design plan's roadmap takes them: redrawing a detection on the map, an entity inventory import, the ingest half of the catalog explorer, pgSTAC and Zarr through titiler.xarray, monitoring pipelines that record observations, the analysis jobs (totals, roll-ups and samples), the notebook client, GeoParquet exports, the daily EMIT discovery step (it waits on GeoStack's scene loader and scene wind, jejjohnson/plumax#507 and #508), the other scheduled pipelines (reanalysis), outbound notifications and auth.
