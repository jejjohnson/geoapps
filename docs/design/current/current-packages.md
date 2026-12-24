# Current state: packages and boundaries

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

geoapps is a uv workspace of Python packages under `packages/`, one package per event kind under `kinds/`, and an npm workspace under `web/`. Packages are split by who may write what, and imports point down the table.

| Path | Owns | Imports | Never imports |
|---|---|---|---|
| `packages/geoapps-core` | rules with no I/O: the kind registry, the result contract (`SceneResult`, generic in its candidates' marks), queue priority, persistence, event chaining, attribution weights, label carry-over, status and verdicts, the instance config | Pydantic | anything with I/O |
| `packages/geoapps-db` | the only writer: models and repository functions per schema (`core`, `ref`, `review`, `attribution`, `monitor`, `notify`, `lineage`), one Alembic revision, the lineage bridges (`LineageTracker`, `PostgresTagStore`), plug-in schemas | `core`, SQLAlchemy, GeoAlchemy2, Alembic | FastAPI, Prefect, JAX |
| `packages/geoapps-steps` | `@etl`, the registry mirrored into `core.etl`, running one job, the kind-agnostic steps (`import_detections`, `attach_sources`) | `db`, `core` | FastAPI, Prefect, GeoStack |
| `packages/geoapps-flows` | the `run-step` flow, one deployment per step, `scheduled-step/<step>` for steps with a schedule | `steps`, the kinds' steps, Prefect | FastAPI |
| `packages/geoapps-api` | FastAPI: one router per tab plus `shell`, `reference` and `jobs`; plug-in routers under `/api/plugins/<name>/`; job submission through Prefect's REST API | `db`, `core`, httpx, pystac-client | `steps`, GeoStack |
| `kinds/ch4-plume` | the methane plume kind, and behind its `compute` extra its steps and `PlumeSceneResult` (the result contract bound to its marks) | `core`; `steps` and GeoStack behind `compute` | `api` |
| `web/packages/shell` | `@geoapps/shell`: the map, tabs, the generated API client, the Jobs tab, the app registry and the five core apps | the API over HTTP | Postgres |

GeoStack enters only through a kind's steps, so no request runs JAX. Nothing imports a kind by name: kinds and steps are found through entry points ([current-plug-ins](current-plug-ins.md)).

## Deployment

`deploy/compose.local.yml` runs one machine: PostGIS (`db`), the migration (`migrate`), the API, the Prefect server, `geoapps-flows serve` (`flows`), titiler and the web build. One `Dockerfile` builds the image for the API, the flows and the migration. The instance is configured by `geoapps.toml` (`InstanceConfig`: name, titiler URL, storage root, STAC or folder sources with their mirror policy and licence, the default executor, and `auth.enabled`, which nothing reads yet).

## Not yet

`geoapps-client` (the notebook client), sign-in through Keycloak, a team profile, eoAPI and MLflow are in the target layout ([05-repository-layout](../05-repository-layout.md)) and do not exist.
