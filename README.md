<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
  <img alt="GeoApps" src="docs/assets/logo-light.svg" width="340">
</picture>

**Six apps over one PostgreSQL database for events that satellites see now and then: from a candidate in a scene to an alert a team can act on, on GeoStack, Prefect and PostGIS.**

<a href="https://github.com/jejjohnson/geoapps/actions/workflows/ci.yml"><img alt="Tests" src="https://github.com/jejjohnson/geoapps/actions/workflows/ci.yml/badge.svg"></a>
<a href="https://github.com/jejjohnson/geoapps/actions/workflows/lint.yml"><img alt="Lint" src="https://github.com/jejjohnson/geoapps/actions/workflows/lint.yml/badge.svg"></a>
<a href="https://github.com/jejjohnson/geoapps/actions/workflows/typecheck.yml"><img alt="Type Check" src="https://github.com/jejjohnson/geoapps/actions/workflows/typecheck.yml/badge.svg"></a>
<a href="https://jejjohnson.github.io/geoapps/"><img alt="Docs" src="https://github.com/jejjohnson/geoapps/actions/workflows/pages.yml/badge.svg"></a>
<img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
<a href="https://docs.astral.sh/uv/"><img alt="uv" src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json"></a>
<a href="https://opensource.org/licenses/MIT"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-yellow.svg"></a>
<a href="https://github.com/astral-sh/ruff"><img alt="Ruff" src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json"></a>

📖 [Documentation](https://jejjohnson.github.io/geoapps/) ·
🚀 [Getting started](https://jejjohnson.github.io/geoapps/getting-started/) ·
🧭 [Design](docs/design/design-index.md) ·
🗺️ [System map](https://jejjohnson.github.io/geostack/system-map) ·
🛰️ [GeoStack](https://github.com/jejjohnson/geostack)

</div>

---

Machine detection over satellite archives produces candidates, not facts. A methane plume in an EMIT scene may be real or a bright roof; it may be there on the next pass or not; and it matters because of the well pad it sits on and the company that operates it. Turning candidates into something people can act on takes the same steps whatever the phenomenon: a person decides what is real, real detections chain into events, events are attributed to the places and organisations behind them, and everyone who cares is told.

GeoApps does those steps once, as six apps over one PostgreSQL database, and each kind of event (methane plumes today; other trace gases, oil spills, floods, heavy rain and tropical cyclones designed) plugs in what is particular to it. Every row says who decided it and from which data, and history is kept as rows, never overwritten, so "who operated this site on that date?" has an answer.

Nothing here is a model or a retrieval. The science comes from [GeoStack](https://github.com/jejjohnson/geostack): the EMIT methane chain is `plumax.pipelines.EmitPlumes` and the persistence fit is `plumax.population.fit_persistence`, both run inside registered steps; Prefect runs every job; PostGIS holds the rows; FastAPI, React and MapLibre show them.

How GeoApps sits beside the knowledge base ([GeoKnowledge](https://github.com/jejjohnson/geoknowledge)), the bench ([GeoBench](https://github.com/jejjohnson/geobench)) and the libraries is on the [system map](https://jejjohnson.github.io/geostack/system-map), the entry page the four repositories share.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/readme/geoapps_overview/geoapps_overview-dark.png">
    <img alt="The path every event takes in GeoApps: a look by a sensor, a detection born predicted, a person's verdict, an event chained over time, the entities behind it, and an estimate and an alert, with the step that moves each one on; the six apps, one per phase, four of them built today; and the layers underneath: geoapps-db as the only writer, steps run as Prefect flows, GeoStack's chain and persistence fit, and the web app" src="docs/images/readme/geoapps_overview/geoapps_overview-light.png" width="100%">
  </picture>
</p>

## 🌟 Highlights

- 🗄️ **One writer**: only `geoapps_db.repo` writes to Postgres; facts that change over time carry a `valid` range, and exclusion constraints keep two operators off one asset at once.
- ✅ **Nothing predicted goes downstream**: every detection is born `predicted`, only `repo.record_verdict` changes it, and only validated detections reach events, alerts, attribution and persistence (gate E4).
- 🧩 **Event kinds plug in**: a kind is a package under `kinds/` that registers its geometry, marks, link rule and entities through entry points; core code never branches on a kind's name.
- ⚙️ **Every job is a flow run**: registered steps with typed parameters, validated before a job exists; each job is a `core.job` row and a Prefect flow run, and a step registered with a cron runs on its own.
- 🧬 **Lineage to the pixel**: each detection leads to its run, the recipe hash of the chain that found it, the model version and the Icechunk snapshots it read (`LineageTracker`, `PostgresTagStore`).
- 🛰️ **GeoStack inside the steps, never in the API**: the EMIT chain and the persistence fit run behind the methane kind's `compute` extra, so no request runs JAX.
- 🗺️ **A typed map client**: the web app's types are generated from the API's OpenAPI schema, and an offline Natural Earth basemap takes over when the remote ones can't be reached.

## 📐 Six apps on one platform

One app per phase of the [methane campaign](https://jejjohnson.github.io/geoknowledge/campaign-methane), all views over the same rows:

| App | Phase | What it is for | Today |
|---|---|---|---|
| Explorer | Explore | See how often each place gets a clear look, which sources are overdue one, and what each overpass showed; preview a public catalog | built |
| Labeller | Reference | A person has the final say on every predicted detection | built |
| Model lab | Learn | Compare detector versions on frozen label sets, and promote one | planned |
| Watchlist | Monitor | Watch an area, a site or a kind of event; confirmed detections raise alerts | built |
| Attribution | Attribute | A confirmed detection reaches the entities behind it, each link valid over time | built |
| Research | Analyse | Totals, what-if reruns in a sandbox, reports and a notebook client | planned |

GeoApps is an app, not a dataset: each instance brings its own data, storage and compute, and one person on a laptop and a small team run the same code with different configuration.

## 📥 Run it

With Docker, the whole stack on one machine (PostGIS, migrations, the API, Prefect and its flows, titiler and the web app):

```bash
cp geoapps.toml.example geoapps.toml
docker compose -f deploy/compose.local.yml up --build
```

Open http://localhost:5173, go to **Jobs** and submit an import step; the **Validate** tab fills with what it brought in. The API docs are at http://localhost:8000/api/docs, and every job is a flow run in Prefect at http://localhost:4200. [Getting started](https://jejjohnson.github.io/geoapps/getting-started/) runs each piece by hand with [uv](https://docs.astral.sh/uv/), Node 20+ and PostgreSQL with PostGIS 3.4, and imports your own detections; [the running example](docs/design/04-running-example-methane.md#4-try-it) does a first run on public methane plumes.

## 🧩 Event kinds

A kind registers the geometry of one snapshot, the marks a detection measures (validated before a row exists), the rule that links detections into events, the entities it may be attributed to, and whether validated events may be exported.

| Kind | Snapshot | Linked into events by | Attributed to | Status |
|---|---|---|---|---|
| [Methane plumes](docs/design/04-running-example-methane.md) | outline + source point | same source over passes | facility, operator, government | `kinds/ch4-plume` |
| [Other trace gases](docs/design/walkthroughs/01-other-trace-gases.md) (CO₂, NO₂, SO₂) | outline + source point | same source over passes | facility, operator, government | designed |
| [Oil spills](docs/design/walkthroughs/02-oil-spills.md) | slick outline | overlap after drift | vessel, platform, pipeline | designed |
| [Floods](docs/design/walkthroughs/03-floods.md) | flood extent per pass | overlap within a basin | basin, admin region | designed |
| [Heavy rain](docs/design/walkthroughs/04-heavy-rain.md) | footprint per time step | contiguous in space and time | basin, admin region | designed |
| [Tropical cyclones](docs/design/walkthroughs/05-tropical-cyclones.md) | centre + wind radii | the system's tracker | landfall regions | designed |

Sensitive kinds, such as conflict events, are out of scope.

## 🔌 Plug-ins

A team's own workflow on top of geoapps lives in a repository of its own, a plug-in, and geoapps never imports it by name. A plug-in can add an event kind, steps, policies on a kind it does not own, routes under `/api/plugins/<name>/`, tables in a schema of its own and tabs on the shell, and it builds on one tagged release. The template in this repository generates one and keeps it current:

```bash
copier copy --vcs-ref v0.0.1 gh:jejjohnson/geoapps geoapps-outreach   # generate
copier update --vcs-ref v0.0.2                                        # later, inside it
```

The contract is [the plug-in design](docs/design/06-plug-ins.md).

## 🔬 What is in the box

| Package | Holds |
|---|---|
| `geoapps-core` | Science and rules with no I/O: the event-kind registry, queue priority, persistence, event chaining, attribution weights, label carry-over, the instance config |
| `geoapps-db` | The only code that writes to Postgres: SQLAlchemy models and repository functions for seven schemas (`core`, `ref`, `review`, `attribution`, `monitor`, `notify`, `lineage`), the lineage bridges and the Alembic migration |
| `geoapps-steps` | Registered steps with typed parameters (`import_detections`, `attach_sources`, and each kind's), and running one job |
| `geoapps-flows` | Prefect: `run-step/<step>` for every step, and `scheduled-step/<step>` for steps with a schedule |
| `geoapps-api` | FastAPI, one router per app, job submission through Prefect's REST API, and the OpenAPI schema the web types come from |
| `kinds/ch4-plume` | The methane plume kind; behind its `compute` extra, the Eye on Methane import, the EMIT chain's recording and the weekly persistence fit |
| `web/` | The React + TypeScript shell as the package `@geoapps/shell` (map, tabs, Jobs panel, generated API client, the app registry and the four core apps), which plug-ins install too |

[What is built](https://jejjohnson.github.io/geoapps/whats-built/) lists every registered step and what is not built yet.

## 📖 Documentation

- **[The site](https://jejjohnson.github.io/geoapps/)**: getting started, the concepts (the problem, the apps, event kinds, analysis) and the reference pages.
- **[Design](docs/design/design-index.md)**: the current state (what the code does), the target core every app shares, one page per app and the roadmap.
- **[Design plan](docs/design/archive/01-design-plan.md)** (October 2026, archived): the apps, ownership rules, data placement, the stack, and workstreams A to M with their gates.
- **[End-to-end pipeline](docs/design/02-end-to-end-pipeline.md)**: one event from scene to alert in 14 steps.
- **[Data model](docs/design/03-data-model.md)**: datasets, detections, sources, events, facilities, assets and orgs, with validity ranges, provenance and the constraints the database enforces.
- **[Repository layout](docs/design/05-repository-layout.md)**: packages by who writes, apps and kinds as plug-ins, Prefect for every job.
- **[`AGENTS.md`](AGENTS.md)**: the boundaries, the checks before a pull request, review and PR conventions, and which file in `.claude/rules/` holds the contracts and the detailed rules.

## 🌐 Ecosystem

| Concern | Owner |
|---|---|
| The EMIT methane chain: matched filter, threshold, vetting, IME flux, footprints, recipe hashes | [plumax](https://github.com/jejjohnson/plumax) (`plumax.pipelines.EmitPlumes`) |
| Persistence: π_on from overpass records, with its interval | [plumax](https://github.com/jejjohnson/plumax) (`plumax.population.fit_persistence`) |
| Radiative transfer, the unit absorption target and the matched filter | [radtrax](https://github.com/jejjohnson/radtrax) |
| Carriers, operators, COGs and catalogues | [geotoolz](https://github.com/jejjohnson/geotoolz) |
| Lineage stores and the model registry protocol | [pipekit](https://github.com/jejjohnson/pipekit) (`pipekit-experiment`) |
| The campaign the six apps follow, and the courses that use it | [GeoKnowledge](https://github.com/jejjohnson/geoknowledge) |

GeoApps sits on top: it imports GeoStack inside a kind's steps, and nothing in GeoStack imports it.

## 🌳 Repository layout

```
packages/
  geoapps-core      rules with no I/O
  geoapps-db        models, repository functions, the migration      ← the only writer
  geoapps-steps     registered steps, running one job
  geoapps-flows     Prefect deployments
  geoapps-api       FastAPI, one router per app
kinds/
  ch4-plume         the methane plume kind and its steps
web/                React + TypeScript + MapLibre: the @geoapps/shell package, src/main.tsx
docs/               the site (myst.yml), design documents, logo and figures
deploy/             compose.local.yml: the stack on one machine
template/, copier.yml  the plug-in template
```

## ⚙️ Development

```bash
uv run poe install          # every dependency group, the web app and the pre-commit hooks
uv run poe check            # lint, format, types, tests and the web build, as CI runs them
uv run poe docs             # the docs site into _build/html (npm install -g mystmd)
uv run poe                  # every task
```

The database tests need a throwaway PostGIS database (`GEOAPPS_TEST_DATABASE_URL`), because they drop and recreate every geoapps schema; without it they skip. [Developing](https://jejjohnson.github.io/geoapps/developing/) has the gate each test protects, and how to change the API and the schema.

## 📄 License

MIT, see [`LICENSE`](LICENSE).
