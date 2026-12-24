---
paths:
  - "packages/**"
  - "kinds/**"
  - "web/**"
  - "template/**"
  - "scripts/**"
---

# Code

## Module map

Packages are split by who may write what, and imports only point down this table.

| Path | Owns |
|---|---|
| `packages/geoapps-core` | Science and rules with no I/O: the event-kind registry, queue priority, persistence, event chaining, attribution weights, label carry-over, the instance config |
| `packages/geoapps-db` | The only code that writes to Postgres: SQLAlchemy models and repository functions, one module per schema (`core`, `ref`, `review`, `attribution`, `monitor`, `notify`, `lineage`), re-exported from `geoapps_db.models` and `geoapps_db.repo`; the lineage bridges (`geoapps_db.lineage`: `LineageTracker`, and `PostgresTagStore`, pipekit's `TagStore` over `lineage.model_tag`); the Alembic migration (one initial revision since 15 Dec 2026) |
| `packages/geoapps-steps` | Registered steps (`@etl`) with typed parameters, the kind-agnostic ones (`import_detections`, `attach_sources`) here and each kind's in its package; the registry mirrored into `core.etl`; running one job (`geoapps_steps.jobs`), whoever calls it |
| `packages/geoapps-flows` | Prefect: the `run-step` flow every job runs as, one deployment per step (`geoapps-flows serve`), and `scheduled-step/<step>` for every step registered with a `schedule` |
| `packages/geoapps-api` | FastAPI: the HTTP contract, one router per app in `geoapps_api.routers` (plus `shell`, `reference` and `jobs`, which every app shares), each installed plug-in's router under `/api/plugins/<name>/` (`geoapps_api.plugins`), job submission (a flow run through Prefect's REST API, never an import of Prefect or the steps), the OpenAPI schema the web app's types are generated from |
| `kinds/ch4-plume` | The methane plume kind: `CH4_PLUME` and its marks (needs `geoapps-core` only), and behind its `compute` extra its steps (`import_eye_on_methane`, `seed_demo`, `seed_permian`, `record_emit_scene`) and the `SceneResult` contract the EMIT chain hands to geoapps (`scene.py`); found through the `geoapps.kinds` and `geoapps.steps` entry points |
| `web/` | An npm workspace. `packages/shell` is `@geoapps/shell`: the shell (the MapLibre map, tabs, the generated API client in `src/api/`, the Jobs panel), the app registry (`registerApp`), the five core apps in `src/apps/<app>/` (each imports the shell and never another app), the styles and the offline basemap in `public/`; `src/main.tsx` is geoapps' own build, which registers the core apps. A plug-in's web build uses the same package from the release tarball. Types generated from the OpenAPI schema |
| `docs/`, `myst.yml` | The docs site: getting started, concepts, reference, and `docs/design/`, the design documents; the logo and figures under `docs/assets/` and `docs/images/` |
| `template/`, `copier.yml` | The copier template that generates and updates plug-ins ([`06-plug-ins.md`](../../docs/design/06-plug-ins.md)); `.github/scripts/check-template.sh` (`uv run poe template-check`, and CI's `template` job) renders it with every part on and runs the generated repository's checks against this tree |
| `scripts/` | `capabilities.py` (the capability index), `review_guidelines.py` (Copilot's copy of "Review guidelines"), `er_diagrams.py` (the data model's ER diagrams) |
| `tests/` | Repository-level tests: the capability index, the review guidelines and the data model's ER diagrams are current |
| `deploy/`, `Dockerfile` | `deploy/compose.local.yml`: PostGIS, migrations, api, the Prefect server and `geoapps-flows serve`, titiler and web on one machine; `Dockerfile`, one image for the api, the flows and migrations |

## What it is built on

Each foundation brings a rule. Breaking one runs fine on a laptop and fails with two users, after a reprocessing or in CI.

| Foundation | geoapps uses it for | The rule it brings |
|---|---|---|
| **PostgreSQL + PostGIS** (`btree_gist`, exclusion constraints) | Every row: detections, labels, entities, watches, runs | Facts that change over time carry a `valid tstzrange`; a change closes the old range and opens a new row. The database enforces what it can (no two operators of one asset at once). |
| **SQLAlchemy 2 + GeoAlchemy2 + Alembic** | Models, queries, migrations | Never edit a shipped migration; add one. The models match head exactly (gate A1). |
| **FastAPI + Pydantic** | The HTTP contract | The OpenAPI schema is the contract: after changing it, regenerate the web types (`uv run poe openapi`), or the web build fails. |
| **React + TypeScript + MapLibre** | The shell and the apps | The web app talks to the API, titiler and the public files, never to Postgres. |
| **titiler** | Raster tiles from COGs | Pixels stay on object storage; rows point at them by URI. |

## Reuse before you write

| You are about to write… | Use instead |
|---|---|
| A query in a route or a step | a function in `geoapps_db.repo` |
| A status change on a detection | `repo.record_verdict` |
| A distance, bearing or attribution weight | `geoapps_core.attribution` |
| Persistence, chaining or event bounds | `geoapps_core.persistence`, `geoapps_core.events` |
| A branch on an event kind's name | the kind's registration (`geoapps_core.kinds`): its marks, link rule and entities |
| A script that loads data | a registered step (`@etl`) with a Pydantic parameter model |

## The contracts

### 1. Writes go through `geoapps-db`

- Models and repository functions live in one module per schema and are re-exported from `geoapps_db.models` and `geoapps_db.repo`.
- Imported data records its `core.dataset` (URL, licence, checksum) and an xref per provider record id.
- Facts that change over time carry `valid tstzrange`; history is new rows, never an update in place.
- A plug-in owns one schema, migrated as an Alembic branch (`geoapps.migrations`, `geoapps-db revision --plugin <name>`); its revisions touch no core table, which `geoapps_db.testing.core_tables_written_by` checks.

### 2. Nothing predicted goes downstream

- Every detection is born `predicted`. Only `repo.record_verdict` changes its status, and only a validated detection raises alerts, joins events or reaches attribution and exports (gate E4).

### 3. Event kinds plug in

- A kind is a package under `kinds/` that registers its geometry, marks, link rule, entities and policies (`geoapps_core.register_kind`) in a light module, and its steps in another; core code, the schema and apps never branch on a kind's name or default to one. A second kind is a second folder, with no change to `core`, `db` or the apps.
- A plug-in in another repository may change a kind's policies (`title`, `validation`, `publish`) through `geoapps_core.extend_kind` and the `geoapps.kind_extensions` entry point, never what it stores; code that reads a kind's policies asks `get_kind` rather than holding the module's constant ([`06-plug-ins.md`](../../docs/design/06-plug-ins.md)).

### 4. Steps are registered and typed

- Steps are registered with `@etl(name=..., params=SomePydanticModel)`. Parameters are validated before a job exists (gate H1), and a failed step rolls back everything it wrote.
- A job is a `core.job` row and runs once, as a Prefect flow run of `run-step/<step>` (or in-process with `geoapps-steps run`); the row, not Prefect's pruned history, is the record.

## House style: Python

`python-style` is the house style. Its general rules hold here:

- Python 3.12+, type hints on every public function, `X | None` over `Optional`, specific exceptions with `raise … from …`, pure functions with side effects isolated in `geoapps-db`, the steps and the API.
- Every module opens with a docstring saying what it holds, in one or two sentences, and names the workstream or gate it serves.
- Names are descriptive (`posterior_precision`, not `Lam`); the symbol lives only in the equation comment.
- Extract only real duplicates (code that must change together); code that merely looks alike stays separate.

One departure, on purpose: **shape and equation comments sit to the right of array code** (`t = np.asarray(t_det, dtype=float)  # (K,)`), where `python-style` puts them above the line. That is why ruff's line length is 100 and long comment lines are allowed (`pyproject.toml`). Other comments go above the line and say why, not what.

**CLIs and scripts** use `cyclopts` for arguments and `loguru` for output in new code; `scripts/capabilities.py` still uses `argparse` and `print`, and the packages' CLIs predate the rule; move them over when you next change them.
