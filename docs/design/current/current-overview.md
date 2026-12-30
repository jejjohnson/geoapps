# Current state: overview

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

This part of the design documents says what geoapps does today, and nothing about what it will do. The target design (the shared core and one page per app) says where it is going; where the two differ, this part describes the code and the target part describes the plan.

## What works end to end

1. Detections arrive from a step (`import_detections`, `import_eye_on_methane`, `seed_demo` or `record_emit_scene`) as `predicted` rows of `review.detection`, each with marks validated against its event kind and a priority for the queue.
2. An analyst confirms or rejects each one in the Validate tab; `repo.record_verdict` writes the label, moves the detection to `labelled` with the status `validated` or `rejected`, and rebuilds the source's events, in one transaction. A second analyst's verdict that agrees moves it to `confirmed` and raises any watch alerts (#129).
3. `attach_sources` joins each validated detection to the nearest source of its kind within 500 m, or founds a new source there.
4. A source can be proposed to facilities and decided in the Sources tab; facilities link to assets, operators and governments, each link valid over a time range.
5. A watch over the map's view raises an alert for each confirmed plume above its minimum size, and for each monitored source overdue for a clear look; the analyst keeps or dismisses it, and a dismissal writes a `notify.feedback` row.
6. `fit_ch4_persistence` fits each methane source's persistence weekly from its looks.
7. Every step runs as a job: a `core.job` row and a Prefect flow run, listed in the Jobs tab.

## The apps, today and in the target

The target has six apps, one per phase of the methane campaign, and a team table. Today the shell has five tabs and Jobs.

| Target app | Phase | Today | Page |
|---|---|---|---|
| Explorer | 0 · Explore | the Explore tab: which of a region's sources showed a plume, were seen without one or were not seen at all, how overdue their next clear look is, each source's passes, and a STAC search of the view, with previews; the Satellites tab: what each satellite has over the view, drawn from public tile services | [current-apps](current-apps.md) |
| Labeller | 1 · Reference | the Validate tab: the queue, confirm or reject | [current-apps](current-apps.md) |
| Lab | 2 · Learn | none; `repo.freeze_label_set` and the model tags exist | |
| Watchlist | 3 · Monitor | the Watches tab: watches over the view, alerts kept or dismissed | [current-apps](current-apps.md) |
| Attribution | 4 · Attribute | the Sources tab: a source, its plumes, facility proposals | [current-apps](current-apps.md) |
| Research | 5 · Analyse | none | |
| Team table | | none | |

## Not built yet

Redrawing a detection on the map, an entity inventory import, the ingest half of the explorer, pgSTAC and Zarr through titiler.xarray, monitoring flows that record observations for every sensor, the analysis jobs (totals, roll-ups and their samples), outbound notifications (the outbox has no worker), sign-in, the notebook client, and the Lab and Research apps.

## The pages of this part

- [Packages and boundaries](current-packages.md): who may import and write what.
- [Data model](current-data-model.md): the schemas and tables that exist.
- [Pipeline and jobs](current-pipeline.md): the registered steps, jobs and flows.
- [Event kinds](current-kinds.md): the kind registry and the methane plume kind.
- [Plug-ins](current-plug-ins.md): the extension points that exist.
- [Apps](current-apps.md): each tab as it is.
