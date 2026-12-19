# Current state: data model

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

One PostgreSQL database with PostGIS, written only by `geoapps_db.repo`. The tables below are those of the one Alembic revision on `main`; [03-data-model](../03-data-model.md) holds the reasoning behind them and the parts that are planned (its sections 10 to 13).

## Schemas

| Schema | Holds | Written by |
|---|---|---|
| `core` | runs, the step registry, jobs, datasets, assertions | steps, the API's job submission |
| `ref` | sensors, sources, facilities, cross-references to providers | importers, `attach_sources` |
| `review` | detections, labels, label sets, relations between detections | importers, `record_verdict` |
| `attribution` | source to facility, organisations, assets, and their links over time | `propose_source_facilities`, `decide_proposal`, importers |
| `monitor` | monitoring locations and their status history, looks, events, persistence estimates | `record_emit_scene`, `record_verdict` (events), `fit_ch4_persistence` |
| `notify` | watches, alerts, the outbox, feedback | the Watches tab, `record_verdict` (alerts) |
| `lineage` | recipes, model versions and tags, snapshots, products, run inputs and outputs | `LineageTracker`, `PostgresTagStore` |

A plug-in adds one schema of its own, migrated as an Alembic branch ([current-plug-ins](current-plug-ins.md)).

## Status

A detection is born `predicted`. Only `repo.record_verdict` changes it: confirm and redraw make it `validated`, reject makes it `rejected`. Only `validated` rows reach sources, events, alerts, persistence and exports (gate E4). Redraw exists in the repository; the web app offers confirm and reject.

## Time

Two clocks, kept apart on purpose.

- **Validity** says when something was true in the world. Every link that can change carries `valid tstzrange`: source → facility, facility → asset, org → asset, org → org, facility → government.
- **Recording** says when we learned it: `created_at` on every row. Rows are never updated to change a fact. A change closes the old range and opens a new row.

"Who operated this lease on 14 September?" is the role whose `valid` contains that date.
"What did we believe on 1 October?" adds `created_at ≤ 1 October`.

Exclusion constraints make the database, not the app, refuse contradictions:

```
attribution.source_facility
  EXCLUDE (source_id =, valid &&) WHERE status = 'confirmed'
  -- a source sits on one facility at a time

attribution.facility_asset
  EXCLUDE (facility_id =, valid &&)
  -- a facility reports under one asset at a time

attribution.org_asset
  EXCLUDE (asset_id =, valid &&) WHERE role = 'operator'
  -- one operator at a time; owners may share
```

## Tables

### core

- `run`: id, stream, etl, versions, parent_id (the run that spawned it), recipe_id (the chain it executed), created_at
- `etl`: name, version, description, params_schema, writes
- `job`: id, etl, params, state, key, submitted_by, run_id, result, error, timestamps
- `dataset`: id, name, url, licence, attribution, sha256, n_records, fetched_at, run_id
- `assertion`: id, provider, dataset_id, record_id, claim, accepted, asserted_at

### ref

- `sensor`: id, name, platform, agency, sensor_type, gsd_m, revisit_days, overpass_local_time, n_bands, detection_limits (nominal, per kind)
- `source`: id, name, event_kind, source_type, sector, country, point, status, first_seen, last_seen, attrs, discovery_detection_id (null for imported sources)
- `facility`: id, name, facility_type, sector, country, geometry, status, valid, attrs
- `xref`: entity, entity_id, provider, record_id, match_score; unique per (provider, entity, record_id)

### review

- `detection`: id, kind, status, sensor_id, source_id, event_id, dataset_id, scene_id, observed_at, geometry (outline or point), origin, marks, priority, pixel_size_m, supersedes_id, run_id
- `label`: id, detection_id, scene_id, geometry, verdict, analyst, note
- `label_set`: id, name, frozen_at, filter, n_labels
- `detection_relation`: a_id, b_id, relation (same_moment, contains, duplicate), method, score, decided_by
- `label_set_member`: label_set_id, label_id

### attribution

- `source_facility`: id, source_id, facility_id, score, method, status, valid, decided_by, decided_at, supersedes_id, assertion_id, run_id
- `org`: id, name, org_type (company, government, regulator), country
- `org_relation`: parent_id, child_id, relation, valid
- `asset`: id, name, asset_type, jurisdiction, reporting_id, government_id, valid
- `facility_asset`: facility_id, asset_id, valid, assertion_id
- `org_asset`: org_id, asset_id, role (operator, owner), share, valid, assertion_id
- `facility_government`: facility_id, org_id, role, valid, assertion_id

### monitor

- `location`: id, name, area, status, source_id, facility_id, sensors, revisit_days, params (the chain's overrides here, such as τ and the minimum plume size; null for the defaults)
- `location_status`: location_id, status, at, by, reason (one row per transition)
- `observation`: id, location_id, sensor_id, scene_id, observed_at, valid_fraction, detection_limit (in the kind's limit mark), pixel_size_m, detection_id, run_id, invalid_reason (null for a usable look), conditions (wind, albedo and whatever else set detectability, as JSON on the look rather than a table of its own, since they are read with it and differ by sensor)
- `event`: id, kind, source_id, location_id, t_a, t_b, t_c, t_d, status, n_detections, q_mean_kg_h, q_sigma_kg_h, run_id
- `persistence_estimate`: source_id, period_start, period_end, model_version_id, run_id, pi_on with pi_on_lo and pi_on_hi (level in params), n_looks, n_valid, params; one per source, period and model version. It sits in `monitor` beside the looks it is fitted from, not in the planned `analysis` schema (§11), which holds totals

### lineage

- `recipe`: id, content_hash (h_chain = SHA-256(h_pre ‖ h_model ‖ h_post ‖ h(κ)), computed by the caller; unique), definition, params, model_version_id
- `model_version`: id, kind, registry_hash (unique)
- `model_tag`: kind, name, model_version_id, valid, set_by; one binding per name at a time (exclusion constraint), and moving a tag closes the old row, so promotion keeps its history
- `snapshot`: repo, snapshot_id (unique together), run_id: the data version a run pinned
- `product`: href (`repo#group`, unique), stac_item_id
- `run_io`: run_id, product_id, role (input, output)

From a detection, `repo.detection_lineage` gives its run, recipe hash, model hash and the snapshots pinned by its run or the runs above it (gate S3). Flows write these rows through `geoapps_db.lineage.LineageTracker`, in the step's own transaction, and a pipekit model registry keeps its tags here through `PostgresTagStore` (`LocalModelRegistry(root, tags=PostgresTagStore("detector"))`): the bytes stay in the registry, and promotion keeps its history.

### notify

- `watch`: id, owner, name, geom (a polygon), kind, min_q_kg_h
- `alert`: id, watch_id, detection_id (unique together), state (raised, seen, kept, dismissed), reason
- `outbox`: id, alert_id, channel, payload, attempts, sent_at; written for `in_app` only, with no worker that sends
- `feedback`: id, author, about (alert, detection, attribution, facility), about_id, kind, body, action, created_at. Dismissing an alert writes one.
