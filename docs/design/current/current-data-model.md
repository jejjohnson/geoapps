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
| `notify` | watches, alerts, the outbox, feedback | the Watches tab, `record_verdict` and the `check_overdue` step (alerts) |
| `lineage` | recipes, model versions and tags, snapshots, products, run inputs and outputs | `LineageTracker`, `PostgresTagStore` |

A plug-in adds one schema of its own, migrated as an Alembic branch ([current-plug-ins](current-plug-ins.md)).

## Status

A detection is born `predicted` on the `candidate` rung. Only `repo.record_verdict` changes it: the first verdict makes it `labelled` and says what it is (confirm and redraw make it `validated`, reject makes it `rejected`); a second verdict that agrees with the first (both reject, or outlines with IoU ≥ the kind's `agreement_iou`, 0.5 by default) makes it `confirmed`. On a team instance the second verdict must come from another analyst; on a solo instance (`solo = true` in the instance config) the same person may confirm in a separate step, and the label is marked `self_confirmed`. `repo.retract_verdict` closes a label (`retracted_at`, history kept) and the rung steps down; `review.draft` holds an analyst's unsigned outline, which moves nothing. Only `validated` rows reach sources, events, persistence and exports (gate E4), and only confirmed plumes raise watch alerts (#129). The `public` rung exists but nothing sets it yet. Redraw exists in the repository; the web app offers confirm and reject.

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

## Diagrams

Written from the SQLAlchemy models by `scripts/er_diagrams.py` (`uv run poe er-diagrams`); `tests/test_er_diagrams.py` fails when they are stale. A name such as `review_detection` is the table `review.detection` (Mermaid allows no dot in a name). `PK` marks a primary key, `FK` a foreign key and `UK` a column that is unique on its own; a line's ends say how many rows meet (`||` exactly one, `|o` zero or one, `o{` zero or more), and its label is the foreign key column.

<!-- er-diagrams:start (written by scripts/er_diagrams.py from the models; do not edit) -->

### The domain tables

The chain from a sensor's scene to a detection, its source, the facility behind it and the organisations behind that, with the watches and monitoring around it. Every row a step writes also names its `core.run`, and imported rows their `core.dataset` and `core.assertion`; those links are left out here and drawn in each schema's diagram.

```mermaid
erDiagram
    review_detection |o--o{ ref_source : "discovery_detection_id"
    ref_sensor |o--o{ review_detection : "sensor_id"
    ref_source |o--o{ review_detection : "source_id"
    monitor_event |o--o{ review_detection : "event_id"
    review_detection |o--o{ review_label : "detection_id"
    attribution_org |o--o{ attribution_asset : "government_id"
    ref_facility ||--o{ attribution_facility_asset : "facility_id"
    attribution_asset ||--o{ attribution_facility_asset : "asset_id"
    ref_facility ||--o{ attribution_facility_government : "facility_id"
    attribution_org ||--o{ attribution_facility_government : "org_id"
    attribution_org ||--o{ attribution_org_asset : "org_id"
    attribution_asset ||--o{ attribution_org_asset : "asset_id"
    ref_source ||--o{ attribution_source_facility : "source_id"
    ref_facility ||--o{ attribution_source_facility : "facility_id"
    ref_source |o--o{ monitor_event : "source_id"
    monitor_location |o--o{ monitor_event : "location_id"
    ref_source |o--o{ monitor_location : "source_id"
    ref_facility |o--o{ monitor_location : "facility_id"
    monitor_location ||--o{ monitor_observation : "location_id"
    ref_source |o--o{ monitor_observation : "source_id"
    ref_sensor |o--o{ monitor_observation : "sensor_id"
    review_detection |o--o{ monitor_observation : "detection_id"
    notify_watch ||--o{ notify_alert : "watch_id"
    review_detection |o--o{ notify_alert : "detection_id"
    ref_source |o--o{ notify_alert : "source_id"
```

### core

Every table of `core` with its columns; tables of other schemas that `core` points at are drawn as bare boxes.

```mermaid
erDiagram
    core_assertion {
        bigint id PK
        bigint dataset_id FK
        text provider
        text record_id
        text claim
        bool accepted
        timestamptz asserted_at
        jsonb payload
        timestamptz created_at
    }
    core_dataset {
        bigint id PK
        bigint run_id FK
        text name
        text url
        text licence
        text attribution
        text sha256
        int n_records
        timestamptz fetched_at
        timestamptz created_at
    }
    core_etl {
        text name PK
        text version
        text description
        jsonb params_schema
        jsonb writes
        timestamptz updated_at
    }
    core_job {
        bigint id PK
        text etl FK
        bigint run_id FK
        jsonb params
        text state
        text key UK
        text submitted_by
        text flow_run_id
        jsonb result
        text error
        timestamptz started_at
        timestamptz finished_at
        timestamptz created_at
    }
    core_run {
        bigint id PK
        bigint parent_id FK
        bigint recipe_id FK
        text stream
        text etl
        jsonb versions
        timestamptz created_at
    }
    lineage_recipe
    core_dataset |o--o{ core_assertion : "dataset_id"
    core_run |o--o{ core_dataset : "run_id"
    core_etl ||--o{ core_job : "etl"
    core_run |o--o{ core_job : "run_id"
    core_run |o--o{ core_run : "parent_id"
    lineage_recipe |o--o{ core_run : "recipe_id"
```

### ref

Every table of `ref` with its columns; tables of other schemas that `ref` points at are drawn as bare boxes.

```mermaid
erDiagram
    ref_area {
        bigint id PK
        bigint dataset_id FK
        text name
        text kind
        geometry area
        jsonb attrs
        timestamptz created_at
    }
    ref_facility {
        bigint id PK
        text name
        text facility_type
        text sector
        text country
        geometry geom
        text status
        jsonb attrs
        timestamptz created_at
        tstzrange valid
    }
    ref_sensor {
        bigint id PK
        text name UK
        text platform
        text agency
        text sensor_type
        float gsd_m
        float revisit_days
        text overpass_local_time
        int n_bands
        jsonb detection_limits
        timestamptz created_at
    }
    ref_source {
        bigint id PK
        bigint discovery_detection_id FK
        text name
        text event_kind
        text source_type
        text sector
        text country
        geometry geom
        text status
        timestamptz first_seen
        timestamptz last_seen
        jsonb attrs
        timestamptz created_at
    }
    ref_source_move {
        bigint id PK
        bigint source_id FK
        geometry from_geom
        geometry to_geom
        text by
        text reason
        timestamptz created_at
    }
    ref_xref {
        bigint id PK
        text entity
        bigint entity_id
        text provider
        text record_id
        float match_score
        text note
        timestamptz created_at
    }
    core_dataset
    review_detection
    core_dataset ||--o{ ref_area : "dataset_id"
    review_detection |o--o{ ref_source : "discovery_detection_id"
    ref_source ||--o{ ref_source_move : "source_id"
```

### review

Every table of `review` with its columns; tables of other schemas that `review` points at are drawn as bare boxes.

```mermaid
erDiagram
    review_detection {
        bigint id PK
        bigint sensor_id FK
        bigint source_id FK
        bigint event_id FK
        bigint dataset_id FK
        bigint supersedes_id FK
        bigint run_id FK
        text kind
        text status
        text rung
        text scene_id
        timestamptz observed_at
        geometry geom
        geometry origin
        jsonb marks
        jsonb attrs
        float priority
        float pixel_size_m
        timestamptz created_at
    }
    review_detection_relation {
        bigint id PK
        bigint a_id FK
        bigint b_id FK
        text relation
        text method
        float score
        text decided_by
        timestamptz created_at
    }
    review_draft {
        bigint id PK
        bigint detection_id FK
        text analyst
        geometry geom
        text note
        timestamptz updated_at
        timestamptz created_at
    }
    review_label {
        bigint id PK
        bigint detection_id FK
        text scene_id
        geometry geom
        text verdict
        text analyst
        text note
        bool self_confirmed
        timestamptz retracted_at
        text retracted_by
        text retraction_reason
        timestamptz created_at
    }
    review_label_set {
        bigint id PK
        text name UK
        timestamptz frozen_at
        jsonb filter
        int n_labels
        timestamptz created_at
    }
    review_label_set_member {
        bigint label_set_id PK,FK
        bigint label_id PK,FK
    }
    core_dataset
    core_run
    monitor_event
    ref_sensor
    ref_source
    ref_sensor |o--o{ review_detection : "sensor_id"
    ref_source |o--o{ review_detection : "source_id"
    monitor_event |o--o{ review_detection : "event_id"
    core_dataset |o--o{ review_detection : "dataset_id"
    review_detection |o--o{ review_detection : "supersedes_id"
    core_run |o--o{ review_detection : "run_id"
    review_detection ||--o{ review_detection_relation : "a_id"
    review_detection ||--o{ review_detection_relation : "b_id"
    review_detection ||--o{ review_draft : "detection_id"
    review_detection |o--o{ review_label : "detection_id"
    review_label_set ||--o{ review_label_set_member : "label_set_id"
    review_label ||--o{ review_label_set_member : "label_id"
```

### attribution

Every table of `attribution` with its columns; tables of other schemas that `attribution` points at are drawn as bare boxes.

```mermaid
erDiagram
    attribution_asset {
        bigint id PK
        bigint government_id FK
        text name
        text asset_type
        text jurisdiction
        text reporting_id
        text note
        timestamptz created_at
        tstzrange valid
    }
    attribution_facility_asset {
        bigint id PK
        bigint facility_id FK
        bigint asset_id FK
        bigint assertion_id FK
        timestamptz created_at
        tstzrange valid
    }
    attribution_facility_government {
        bigint id PK
        bigint facility_id FK
        bigint org_id FK
        bigint assertion_id FK
        text role
        timestamptz created_at
        tstzrange valid
    }
    attribution_org {
        bigint id PK
        text name
        text org_type
        text country
        timestamptz created_at
    }
    attribution_org_asset {
        bigint id PK
        bigint org_id FK
        bigint asset_id FK
        bigint assertion_id FK
        text role
        float share
        timestamptz created_at
        tstzrange valid
    }
    attribution_org_relation {
        bigint id PK
        bigint parent_id FK
        bigint child_id FK
        text relation
        timestamptz created_at
        tstzrange valid
    }
    attribution_source_facility {
        bigint id PK
        bigint source_id FK
        bigint facility_id FK
        bigint supersedes_id FK
        bigint assertion_id FK
        bigint run_id FK
        float score
        text method
        text status
        text decided_by
        timestamptz decided_at
        timestamptz created_at
        tstzrange valid
    }
    core_assertion
    core_run
    ref_facility
    ref_source
    attribution_org |o--o{ attribution_asset : "government_id"
    ref_facility ||--o{ attribution_facility_asset : "facility_id"
    attribution_asset ||--o{ attribution_facility_asset : "asset_id"
    core_assertion |o--o{ attribution_facility_asset : "assertion_id"
    ref_facility ||--o{ attribution_facility_government : "facility_id"
    attribution_org ||--o{ attribution_facility_government : "org_id"
    core_assertion |o--o{ attribution_facility_government : "assertion_id"
    attribution_org ||--o{ attribution_org_asset : "org_id"
    attribution_asset ||--o{ attribution_org_asset : "asset_id"
    core_assertion |o--o{ attribution_org_asset : "assertion_id"
    attribution_org ||--o{ attribution_org_relation : "parent_id"
    attribution_org ||--o{ attribution_org_relation : "child_id"
    ref_source ||--o{ attribution_source_facility : "source_id"
    ref_facility ||--o{ attribution_source_facility : "facility_id"
    attribution_source_facility |o--o{ attribution_source_facility : "supersedes_id"
    core_assertion |o--o{ attribution_source_facility : "assertion_id"
    core_run |o--o{ attribution_source_facility : "run_id"
```

### monitor

Every table of `monitor` with its columns; tables of other schemas that `monitor` points at are drawn as bare boxes.

```mermaid
erDiagram
    monitor_catalog_scene {
        bigint id PK
        text catalog
        text collection
        text sensor
        text scene_id
        timestamptz t_start
        timestamptz t_end
        geometry footprint
        float scene_cloud
        timestamptz created_at
    }
    monitor_coverage_day {
        text cell PK
        date day PK
        text sensor PK
        int scenes
        int held
        int clear
        int likely_clear
        float detection_limit
    }
    monitor_coverage_extent {
        bigint id PK
        bigint location_id FK
        bigint ref_area_id FK
        text sensor
        date first_day
        date last_day
        timestamptz searched_at
        timestamptz created_at
    }
    monitor_event {
        bigint id PK
        bigint source_id FK
        bigint location_id FK
        bigint run_id FK
        text kind
        timestamptz t_a
        timestamptz t_b
        timestamptz t_c
        timestamptz t_d
        text status
        int n_detections
        float size_mean
        float size_sigma
        timestamptz created_at
    }
    monitor_location {
        bigint id PK
        bigint source_id FK
        bigint facility_id FK
        text name
        geometry area
        text status
        array sensors
        float revisit_days
        float radius_m
        jsonb params
        timestamptz created_at
    }
    monitor_location_status {
        bigint id PK
        bigint location_id FK
        text status
        text by
        text reason
        timestamptz created_at
    }
    monitor_look_estimate {
        bigint id PK
        bigint observation_id FK,UK
        bigint catalog_scene_id FK
        float scene_cloud
        bool likely_clear
        bool clear
        timestamptz created_at
    }
    monitor_observation {
        bigint id PK
        bigint location_id FK
        bigint source_id FK
        bigint sensor_id FK
        bigint detection_id FK
        bigint run_id FK
        text scene_id
        timestamptz observed_at
        float valid_fraction
        float detection_limit
        float pixel_size_m
        text invalid_reason
        jsonb conditions
        timestamptz created_at
    }
    monitor_persistence_estimate {
        bigint id PK
        bigint source_id FK
        bigint model_version_id FK
        bigint run_id FK
        timestamptz period_start
        timestamptz period_end
        float pi_on
        float pi_on_lo
        float pi_on_hi
        int n_looks
        int n_valid
        jsonb params
        timestamptz created_at
    }
    core_run
    lineage_model_version
    ref_area
    ref_facility
    ref_sensor
    ref_source
    review_detection
    monitor_location |o--o{ monitor_coverage_extent : "location_id"
    ref_area |o--o{ monitor_coverage_extent : "ref_area_id"
    ref_source |o--o{ monitor_event : "source_id"
    monitor_location |o--o{ monitor_event : "location_id"
    core_run |o--o{ monitor_event : "run_id"
    ref_source |o--o{ monitor_location : "source_id"
    ref_facility |o--o{ monitor_location : "facility_id"
    monitor_location ||--o{ monitor_location_status : "location_id"
    monitor_observation ||--o{ monitor_look_estimate : "observation_id"
    monitor_catalog_scene ||--o{ monitor_look_estimate : "catalog_scene_id"
    monitor_location ||--o{ monitor_observation : "location_id"
    ref_source |o--o{ monitor_observation : "source_id"
    ref_sensor |o--o{ monitor_observation : "sensor_id"
    review_detection |o--o{ monitor_observation : "detection_id"
    core_run |o--o{ monitor_observation : "run_id"
    ref_source ||--o{ monitor_persistence_estimate : "source_id"
    lineage_model_version ||--o{ monitor_persistence_estimate : "model_version_id"
    core_run |o--o{ monitor_persistence_estimate : "run_id"
```

### notify

Every table of `notify` with its columns; tables of other schemas that `notify` points at are drawn as bare boxes.

```mermaid
erDiagram
    notify_alert {
        bigint id PK
        bigint watch_id FK
        bigint detection_id FK
        bigint source_id FK
        text rule
        timestamptz since
        float value
        text state
        text reason
        timestamptz created_at
    }
    notify_feedback {
        bigint id PK
        text author
        text about
        bigint about_id
        text kind
        text body
        text action
        timestamptz created_at
    }
    notify_outbox {
        bigint id PK
        bigint alert_id FK
        text channel
        jsonb payload
        int attempts
        timestamptz sent_at
        timestamptz created_at
    }
    notify_watch {
        bigint id PK
        text owner
        text name
        geometry geom
        text kind
        float min_size
        timestamptz created_at
    }
    ref_source
    review_detection
    notify_watch ||--o{ notify_alert : "watch_id"
    review_detection |o--o{ notify_alert : "detection_id"
    ref_source |o--o{ notify_alert : "source_id"
    notify_alert ||--o{ notify_outbox : "alert_id"
```

### lineage

Every table of `lineage` with its columns; tables of other schemas that `lineage` points at are drawn as bare boxes.

```mermaid
erDiagram
    lineage_model_tag {
        bigint id PK
        bigint model_version_id FK
        text kind
        text name
        text set_by
        timestamptz created_at
        tstzrange valid
    }
    lineage_model_version {
        bigint id PK
        text kind
        text registry_hash UK
        timestamptz created_at
    }
    lineage_product {
        bigint id PK
        text href UK
        text stac_item_id
        timestamptz created_at
    }
    lineage_recipe {
        bigint id PK
        bigint model_version_id FK
        text content_hash UK
        jsonb definition
        jsonb params
        timestamptz created_at
    }
    lineage_run_io {
        bigint id PK
        bigint run_id FK
        bigint product_id FK
        text role
        timestamptz created_at
    }
    lineage_snapshot {
        bigint id PK
        bigint run_id FK
        text repo
        text snapshot_id
        timestamptz created_at
    }
    core_run
    lineage_model_version ||--o{ lineage_model_tag : "model_version_id"
    lineage_model_version |o--o{ lineage_recipe : "model_version_id"
    core_run ||--o{ lineage_run_io : "run_id"
    lineage_product ||--o{ lineage_run_io : "product_id"
    core_run |o--o{ lineage_snapshot : "run_id"
```

<!-- er-diagrams:end -->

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
- `source_move`: id, source_id, from_geom, to_geom, by, reason, created_at; one row per move of a source (`repo.move_source`), so `source.point` is where it is now and these rows say where it was (#95)
- `area`: id, name, kind (basin, country, concession), area (a multipolygon), dataset_id (the file it came from), attrs; unique per (kind, name, dataset_id). A region nobody need monitor: "monitor this region" copies its outline into a `monitor.location` (#95)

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

- `location`: id, name, area, status, source_id, facility_id, sensors, revisit_days, radius_m, params (the chain's overrides here, such as τ and the minimum plume size; null for the defaults). An area names no source and every source inside it is looked at; a point names its source, and its area is a buffer of radius_m around it, redrawn when the source moves (`repo.add_point`, `repo.move_source`). A source is monitored by the union of the sensors of its points and the areas covering it (`repo.source_sensors`)
- `location_status`: location_id, status, at, by, reason (one row per transition)
- `observation`: id, location_id, source_id (the source looked at: a scene over an area records a look at each source inside it, `repo.add_looks`; null for an area with no source, and for looks recorded before #95, which `repo.source_looks` reads through their point), sensor_id, scene_id, observed_at, valid_fraction, detection_limit (in the unit of the kind's size), pixel_size_m, detection_id, run_id, invalid_reason (null for a usable look), conditions (wind, albedo and whatever else set detectability, as JSON on the look rather than a table of its own, since they are read with it and differ by sensor)
- `event`: id, kind, source_id, location_id, t_a, t_b, t_c, t_d, status, n_detections, size_mean, size_sigma (in the unit of the kind's size), run_id
- `persistence_estimate`: source_id, period_start, period_end, model_version_id, run_id, pi_on with pi_on_lo and pi_on_hi (level in params), n_looks, n_valid, params; one per source, period and model version. It sits in `monitor` beside the looks it is fitted from, not in the planned `analysis` schema (§11), which holds totals
- `catalog_scene`: id, catalog, collection, sensor (the monitoring name) and scene_id (unique together), t_start, t_end, footprint, scene_cloud (percent over the whole scene; null when the catalog gives none). Metadata only: no pixels, and no `ref.sensor` row needed
- `coverage_extent`: location_id or ref_area_id, sensor, first_day, last_day, searched_at: the days a sensor's catalogs were searched over an area, without holes. It is what separates "nothing passed" from "nobody looked it up"
- `coverage_day`: cell (H3, resolution 7), day (UTC), sensor (the key), scenes (overpasses: scenes of one sensor within the hour count once), held, clear, likely_clear, detection_limit. Derived from the scenes and the looks by the `coverage` step, clipped to the areas searched, and safe to rebuild; coarser cells are aggregated when read, from one cell in seven (the middle ones, which have an index of their own; an area too small for one keeps all its cells), and their `scenes` are sums over cells, not distinct scenes
- `look_estimate`: observation_id (unique), catalog_scene_id, scene_cloud, likely_clear, clear: what the catalog had us expect of a look, beside what the look showed, which is what a calibration of the estimate needs

### lineage

- `recipe`: id, content_hash (h_chain = SHA-256(h_pre ‖ h_model ‖ h_post ‖ h(κ)), computed by the caller; unique), definition, params, model_version_id
- `model_version`: id, kind, registry_hash (unique)
- `model_tag`: kind, name, model_version_id, valid, set_by; one binding per name at a time (exclusion constraint), and moving a tag closes the old row, so promotion keeps its history
- `snapshot`: repo, snapshot_id (unique together), run_id: the data version a run pinned
- `product`: href (`repo#group`, unique), stac_item_id
- `run_io`: run_id, product_id, role (input, output)

From a detection, `repo.detection_lineage` gives its run, recipe hash, model hash and the snapshots pinned by its run or the runs above it (gate S3). Flows write these rows through `geoapps_db.lineage.LineageTracker`, in the step's own transaction, and a pipekit model registry keeps its tags here through `PostgresTagStore` (`LocalModelRegistry(root, tags=PostgresTagStore("detector"))`): the bytes stay in the registry, and promotion keeps its history.

### notify

- `watch`: id, owner, name, geom (a polygon), kind, min_size (in the unit of the kind's size, so it needs a kind)
- `alert`: id, watch_id, rule (detection, overdue, target), state (raised, seen, kept, dismissed), reason. A plume's alert has a detection_id (one per watch and detection); an overdue source's, or a broken target's, has a source_id, since (the last clear look it counts from, one alert per watch, source, rule and spell) and value (o, or the target's days)
- `outbox`: id, alert_id, channel, payload, attempts, sent_at; written for `in_app` only, with no worker that sends
- `feedback`: id, author, about (alert, detection, attribution, facility), about_id, kind, body, action, created_at. Dismissing an alert writes one.
