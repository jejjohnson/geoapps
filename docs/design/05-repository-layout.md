# Repository layout: packages by who writes, apps and kinds as plug-ins

Dec 12, 2026 · \@J. Emmanuel Johnson · decided; the moves below are the plan, and the tree marks what exists today

## In short

- **Packages are split by who may write what.** That is the split the [ownership rules](archive/01-design-plan.md#ownership-rules) already make, and it stays: `core` computes, `db` is the only writer, `steps` and `flows` run the work, `api` serves it, `client` and `web` read it.
- **Six apps, one per phase of the methane campaign.** Explorer, Labeller, Model lab, Watchlist, Attribution and Research replace the four numbered apps; the old app 4 splits into the first, third and last of these. An app is a route in the shell and a router in the API, never a package.
- **Every event kind is a package of its own.** Methane plumes move out of `core`, `db` and the workers into `kinds/ch4-plume`, which is also where radtrax and plumax enter, so the core, the database layer and the API install without JAX.
- **Prefect runs every job.** Scheduled pipelines and the jobs people launch from the app both become Prefect flow runs; the Postgres queue and its runner retire, and `core.job` stays as the record of what was asked for.
- **What only reads is borrowed and configured, not written.** eoAPI, Keycloak, the Prefect server and MLflow are services under `deploy/`, with no code of ours inside them.

## The tree

```text
geoapps/
├── packages/
│   ├── geoapps-core/       rules with no I/O: the kind registry, priority,
│   │                       persistence, chaining, attribution weights      today
│   ├── geoapps-db/         the only writer: models, repository functions,
│   │                       migrations, the lineage schema and its bridges  today
│   ├── geoapps-steps/      the step registry and the kind-agnostic steps
│   │                       (import_detections, attach_sources)             today
│   ├── geoapps-flows/      Prefect flows and deployments: discover,
│   │                       monitor, reanalyse, backfill, and one flow per
│   │                       user-run step                                   today, the user-run flow
│   ├── geoapps-api/        FastAPI: one router per app, sign-in through
│   │                       Keycloak, job submission to Prefect            today, without sign-in
│   └── geoapps-client/     the notebook client: search, open, push
│                           scratch layers                                 new
├── kinds/
│   └── ch4-plume/          the methane plume kind: its marks, link rule
│                           and entities, the Eye on Methane import, the
│                           EMIT monitoring flow (radtrax, plumax)          today, without the EMIT flow
├── web/
│   └── src/
│       ├── shell/          map, layer panel, time slider, attribute table,
│       │                   sign-in, the generated API client, Jobs        today, map, tabs, client, Jobs
│       └── apps/           explore · label · lab · watch · attribute ·
│                           research                                       today, four panels
├── deploy/                 compose for one person and for a team; eoAPI,
│                           Keycloak, Prefect server, MLflow               today, the local profile with Prefect
└── docs/design/
```

Dependencies point down the tree, toward storage. `core` imports nothing of ours; `db` imports `core`; `steps` and the kinds import `db` and `core`; `flows` imports `steps` and discovers the kinds; `api` imports `db` and `core` and submits to Prefect without importing `steps`; `client` speaks HTTP only. GeoStack enters through the kinds and nowhere else, so a request never runs JAX.

| Package | Owns | Imports | Never imports |
| --- | --- | --- | --- |
| `geoapps-core` | the kind registry, priority, persistence, event chaining, attribution weights, label carry-over, config | Pydantic | anything with I/O |
| `geoapps-db` | tables, migrations, repository functions, the lineage bridges (`LineageTracker`, the model registry) | `core`, SQLAlchemy, GeoAlchemy2, Alembic | FastAPI, Prefect, JAX |
| `geoapps-steps` | `@etl`, the registry mirrored into `core.etl`, the steps every kind shares | `db`, `core` | FastAPI, Prefect, GeoStack |
| `geoapps-flows` | flows, deployments, schedules and triggers (workstream K) | `steps`, the kinds' steps, Prefect | FastAPI |
| `geoapps-api` | the HTTP contract, roles, job submission | `db`, `core`, the Prefect client | `steps`, GeoStack |
| `geoapps-client` | the researcher's path in and out (workstream I) | httpx, and GeoStack readers when asked | `db`, Postgres |
| `kinds/<kind>` | everything particular to one phenomenon | `core`, and `steps` and GeoStack behind its `compute` extra | `api` |

## Six apps

The four apps of the design plan were drawn before the explorer and the model comparison grew into apps of their own. The [methane campaign](https://jejjohnson.github.io/geoknowledge/campaign-methane) gives each phase its app, and the [Geo-Apps & Serving course](https://jejjohnson.github.io/geoknowledge/course-geo-apps) builds them in that order, so geoapps takes the campaign's six.

| App | Campaign phase | Route and API router | Who uses it | Writes | In the design plan |
| --- | --- | --- | --- | --- | --- |
| Explorer | 0 · Explore | `explore` | analysts; the public, as a static build | nothing, and submits ingest jobs | app 4's explorer (H, J) |
| Labeller | 1 · Reference | `label` | labellers | verdicts and labels | app 1 (E) |
| Model lab | 2 · Learn | `lab` | researchers | model promotion only | app 4's compare view and promotion (J1) |
| Watchlist | 3 · Monitor | `watch` | analysts | watches and dismissals | app 3 (G) |
| Attribution | 4 · Attribute | `attribute` | attributors | entity links | app 2 (F) |
| Research | 5 · Analyse | `research` | researchers and the team's power users | scratch and sandbox streams only | app 4's layers, what-ifs and reports (I, J3, J4) |

The design plan keeps its app numbers where they record how a decision was reached; this table is the translation. Two more fronts reuse the same parts. The **public viewer** is the Explorer built with no API, reading the GeoParquet export and PMTiles straight from storage (workstream B). The **team table**, the grid over the database that analysts and focal points will use in place of spreadsheets, comes later as a seventh route on the same API.

Each app owns a folder under `web/packages/shell/src/apps/` (the `@geoapps/shell` package, since the plug-ins of [06-plug-ins.md](06-plug-ins.md)) and a router module under `geoapps_api/routers/`, and nothing else. Apps share objects through the API, never by importing each other's code, and the shell owns everything they have in common.

## Event kinds are packages

An event kind is everything particular to one phenomenon: its geometry and marks, how its detections chain into events, the entities it may be attributed to, its priority and publication rules, and the steps that find and measure it. Until the second move below, the methane plume sat in three places: `CH4_PLUME` was registered inside `geoapps_core.kinds`, the database defaulted `event_kind` to `ch4_plume`, and the Eye on Methane importer was one of the workers' steps. Rule 15 of the design plan says core code never branches on a kind's name; a default in a column is the same thing in another form.

Each kind becomes a package under `kinds/`, discovered through two entry-point groups, so that nothing imports it by name:

| Entry point | Points at | Needs | Loaded by |
| --- | --- | --- | --- |
| `geoapps.kinds` | the module that calls `register_kind` | `geoapps-core` only | everything, the API included |
| `geoapps.steps` | the module that registers the kind's steps | the `compute` extra: `geoapps-steps`, and GeoStack (radtrax, plumax) | the flows, never the API |

The split is what keeps JAX out of the web process: the API learns a kind's marks schema from the light module, and only a flow run ever imports the heavy one.

```text
kinds/ch4-plume/
├── pyproject.toml          geoapps-ch4-plume; extra "compute" = plumax[geo,population]
└── src/geoapps_ch4_plume/
    ├── kind.py             CH4_PLUME, PlumeMarks           from geoapps_core.kinds
    ├── scene.py            PlumeSceneResult: the result contract with PlumeMarks  from geoapps_core.result
    ├── steps/
    │   ├── demo.py         seed_demo                       from geoapps_steps.registry
    │   ├── eye_on_methane.py import_eye_on_methane         from geoapps_steps.registry
    │   ├── monitor.py      record_emit_scene               #8
    │   ├── emit.py         run_chain: plumax's EmitPlumes on a scene, recorded
    │   └── persistence.py  fit_ch4_persistence (weekly)    plumax's fit_persistence
```

A second kind (oil spills, floods) is then a second folder under `kinds/` and an entry in the workspace, with no change to `core`, `db` or the apps. The walkthroughs say what each one would plug in. A kind, its steps and more can also live in another repository altogether, as a plug-in ([06-plug-ins.md](06-plug-ins.md)).

## Jobs run on Prefect

Two job systems were on the table: the Postgres queue the workers drain today (`FOR UPDATE SKIP LOCKED`), and Prefect, which the campaign's monitoring and training pages already use for the daily flow. Running both would mean two places to look for a failed job, so Prefect runs everything.

| Concern | Owner | Notes |
| --- | --- | --- |
| What a person asked for, with validated parameters | `core.job` | Parameters are still validated against the step's schema before a job row exists (gate H1); the row stores the Prefect flow-run id. |
| Schedules, triggers, retries, concurrency, logs | Prefect | Its run history is for operations and is pruned; it is never read as the record. |
| That a run happened, its version tuple, what it read and wrote | `core.run` and the lineage tables | Written by the steps through `geoapps-db`, as before. |
| Which steps exist and their parameter schemas | the step registry, mirrored into `core.etl` | Unchanged: the shell still renders a form from each schema. |

A user-run step becomes a Prefect deployment of a one-step flow (`run-step/<step>`); the API validates the parameters, writes the `core.job` row and creates a flow run of that deployment through Prefect's REST API, so it imports neither Prefect nor the steps. A job runs once: the flow run marks it running only from queued, so a retried flow run never runs it twice. The scheduled families of workstream K (discovery, monitoring, reanalysis, backfill) are flows with schedules or triggers over the same steps: a step registered with a `schedule` (a cron, in UTC) also gets `scheduled-step/<step>`, whose runs submit a job of the step with its default parameters and run it, so a scheduled run is a `core.job` row like any other (`fit_ch4_persistence` is the first, weekly). Locally, `deploy/compose.local.yml` runs a Prefect server and one process worker beside Postgres, so a one-person instance still needs nothing outside Docker. The runner and `repo.claim_job` retire when the first flow ships.

This supersedes the design plan's recommendation in workstream K (a Postgres job table now, Dagster for reanalysis), which named Prefect as the alternative if pipelines turned out event-driven; the EMIT monitoring flow is.

## What is borrowed

Anything that only reads, or that someone else already maintains, runs as a service configured under `deploy/` and is not wrapped in code of ours. geoapps writes the schema, the rules and the apps; the rest is borrowed.

| Service | Role | Reads | Writes |
| --- | --- | --- | --- |
| eoAPI: titiler-pgstac, stac-fastapi-pgstac, tipg | raster tiles, STAC search, PostGIS vector tiles | pgSTAC, PostGIS, object storage | nothing |
| Keycloak | sign-in (OIDC) and roles | its own realm | its own database |
| Prefect server and workers | schedules, flow runs, retries, logs | the flows' code | its own database |
| MLflow | training runs, sweeps and curves | nothing of ours | its own store; `lineage.run` keeps the MLflow run id |
| PostgreSQL with PostGIS and pgSTAC | the database | | through `geoapps-db` only |

The single-user profile switches sign-in off (workstream M1) and may leave MLflow out; everything else is the same images.

## The order of the moves

Each move is one pull request, small enough to review on its own, and none changes what the apps do.

1. **This page**, with the README and the design plan brought in line (done, #11).
2. **Methane into `kinds/ch4-plume`**: the entry points, the move of `CH4_PLUME`, `mars.py` and the demo plumes, and a migration dropping the `ch4_plume` default (done, #29).
3. **`geoapps-workers` becomes `geoapps-steps`** (done, #30), and `geoapps-flows` arrives with the first flows; the runner retires (done, #31).
4. **The API splits into routers**, one per app, from the single `main.py` (done, #32).
5. **The web splits into `shell/` and `apps/`**, moving four of the five panels to their apps and keeping Jobs, which every app uses, in the shell (done, #33).
6. **`deploy/`** gathers the compose files (done, #34) and adds Keycloak, eoAPI, the Prefect server and MLflow. The Prefect server came with move 3; the other three join `deploy/` with the first code that uses each (sign-in, the pgSTAC catalog, the Model lab), so that no service runs that nothing calls.

The open issues land in the new places: the lineage schema and its bridges (#2, #3, #7) and the evaluation and release tables (#9) in `geoapps-db`; the source's discovery detection (#4), the observation fields (#5) and the persistence estimate (#6) in `geoapps-db` too, read by the kinds; the EMIT monitoring flow (#8) in `kinds/ch4-plume`, on `geoapps-flows`.

## Decisions

| Date | Decision | Instead of |
| --- | --- | --- |
| 12 Dec 2026 | Six apps, one per campaign phase | Four numbered apps, with the explorer and model comparison inside app 4 |
| 12 Dec 2026 | Prefect runs every job | A Postgres job queue, with Dagster later for reanalysis |
| 12 Dec 2026 | Each event kind is a package under `kinds/`, found through entry points | Kinds registered inside `geoapps-core`, their steps among the workers' |
| 16 Dec 2026 | Extensions from other repositories are plug-ins, through the same entry points, three more and a shell package ([06-plug-ins.md](06-plug-ins.md)) | Forking geoapps for a team's own workflow |
