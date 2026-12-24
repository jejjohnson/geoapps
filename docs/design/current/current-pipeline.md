# Current state: pipeline and jobs

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

Everything that loads or computes data is a registered step, and every run of a step is a job.

## Steps

A step is a function registered with `@etl(name=..., params=SomePydanticModel, writes=(...))`. Its parameters are validated before a job exists (gate H1), and a failed step rolls back everything it wrote. The registry is mirrored into `core.etl`, so the API can list steps and their parameter schemas without importing them.

| Step | Package | What it does | Schedule |
|---|---|---|---|
| `import_detections` | geoapps-steps | any GeoJSON FeatureCollection of detections, for any registered kind | |
| `attach_sources` | geoapps-steps | validated detections join the nearest source of their kind within 500 m, or found a new source with a candidate watch area | |
| `coverage` | geoapps-steps | searches the configured catalogs over every area we watch, keeps each scene's metadata, and counts overpasses and clear looks per day, H3 cell and sensor, a look we hold replacing the catalog's guess over its own ground; a scene in the dark is never likely clear; a source's `query` picks an instrument out of a shared collection, and its `late_days` reads further back where a catalog lists scenes late (Tanager's are public after 30 days) | daily, 05:00 UTC |
| `check_overdue` | geoapps-steps | alerts the watches over every monitored source that is overdue (o ≥ 3 against its clear revisit over the last year) or whose location's target is broken | daily, 06:00 UTC |
| `import_reference_areas` | geoapps-steps | basins, countries or concessions from a GeoJSON file of named polygons, for any kind | |
| `import_eye_on_methane` | ch4-plume | UNEP IMEO's public plumes, with outlines, sources and sensors | |
| `seed_demo` | ch4-plume | synthetic plumes around made-up Permian pads, for tests and trials | |
| `seed_permian` | ch4-plume | the toy Permian of the design: five sources and 90 days of EMIT looks with their catalog scenes, for the numbers on the Explorer's page | |
| `record_emit_scene` | ch4-plume | one EMIT scene's `PlumeSceneResult` (the result contract with the plume marks): every look at a watch area, every plume as predicted, and its lineage | |
| `fit_ch4_persistence` | ch4-plume | π_on with its interval for every methane source with a confirmed plume, through `plumax.population.fit_persistence` | weekly, Monday 03:17 UTC |

The methane chain itself (retrieval, segmentation, flux) is GeoStack's `plumax.pipelines.EmitPlumes`; geoapps records its output, it does not run the science in a request.

## Jobs

A job is a `core.job` row with a state (`queued`, `running`, `done`, `failed`), an idempotency key (resubmitting with the same key returns the same job, gate K1), who submitted it, its run and its result or error. The API submits a job by creating the row and a Prefect flow run of `run-step/<step>` through Prefect's REST API; if Prefect cannot take it, the job is recorded as failed. A job starts only from `queued` and runs once. `geoapps-steps run` runs a step in process, without Prefect.

## Flows

`geoapps-flows serve` serves one deployment per registered step (`run-step/<step>`) and, for a step with a schedule, `scheduled-step/<step>` on its cron, which submits a job with the step's default parameters. The `core.job` row, not Prefect's pruned history, is the record.

## Lineage

A run is a `core.run` row; `LineageTracker` records the recipe (a content hash of the chain), the model version, the data snapshots it pinned and its products, in the step's own transaction. `repo.detection_lineage` answers what made a detection (gate S3).

## Not yet

Monitoring flows that record a look for every sensor over every monitored location, backfill, reanalysis, staging and promotion of ingested scenes, preview workers, `run_pipeline` into a stream, and the outbox worker.
