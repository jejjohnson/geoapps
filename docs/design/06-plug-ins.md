# Plug-ins: extending geoapps from another repository

Dec 16, 2026 · \@J. Emmanuel Johnson · decided; the extension points land with #46 to #50 and the template with #51

## In short

- **A plug-in is a repository, not a fork.** It installs on top of one tagged geoapps release and adds to it: an event kind, steps, policies on a kind it does not own, API routes, tables of its own and web apps. geoapps never imports it by name.
- **Six contributions, six entry points.** Two exist already (`geoapps.kinds`, `geoapps.steps`); this page adds `geoapps.kind_extensions`, `geoapps.routers` and `geoapps.migrations`, and turns the shell into a package with an app registry, `@geoapps/shell`.
- **The rules of the platform hold across the boundary.** A plug-in writes core tables only through `geoapps_db.repo`, owns one schema of its own, reads only validated detections downstream, and never changes what a kind stores.
- **One tag, three pins.** A plug-in pins a geoapps release in its Python sources, its web build and its image, and a copier template in this repository generates the plug-in and moves all three pins when geoapps moves on.

## Why plug-ins

geoapps is an open platform for events that remote sensing sees now and then. The people who run it each have their own way of working on top of it: who is told about a plume, how, what happens after, which extra layers an analyst looks at. That part is particular to one team, often not open, and should not have to live in geoapps for the team to use geoapps.

Until this page the only way to add more than a kind and its steps was to edit geoapps itself. The API mounts a fixed tuple of routers, Alembic knows only geoapps' seven schemas, and the shell imports its four apps by name in `web/src/shell/App.tsx`. A plug-in opens those three places, in the same way kinds already open the registry: through entry points that geoapps discovers and never names.

The first plug-in is a private one for the methane campaign's internal workflow (#52). It uses the methane kind, the four apps and the steps as they are, and adds its own outreach app, tables and routes.

## What a plug-in is

```mermaid
flowchart TB
    subgraph plugin["a plug-in repository, at geoapps vX"]
        pkg["geoapps-name (Python)<br/>kinds · steps · extensions · router · schema"]
        web["web/<br/>core apps + its own apps"]
        img["Dockerfile<br/>FROM ghcr.io/jejjohnson/geoapps:vX"]
    end
    subgraph geoapps["geoapps vX"]
        core["geoapps-core · -db · -steps · -flows · -api<br/>(uv git sources at the tag)"]
        shell["@geoapps/shell<br/>(tarball on the release)"]
        image["the image on GHCR"]
    end
    pkg -->|entry points| core
    web --> shell
    img --> image
```

A plug-in is a repository with one Python distribution, `geoapps-<name>` (import name `geoapps_<name>`), and optionally a `web/` and a `deploy/`. It depends on the geoapps packages it uses at one tag and declares what it contributes through entry points in its `pyproject.toml`. Installing it into the same environment as geoapps is all it takes: the registry, the API, the flows and Alembic find it the next time they start.

The `<name>` is the plug-in's identity everywhere: the entry-point name in every group, the route prefix and the schema name. Two installed plug-ins may not share one.

## The six contributions

| Contributes | Entry point | Points at | Loaded by | Today |
| --- | --- | --- | --- | --- |
| An event kind | `geoapps.kinds` | a module that calls `register_kind` | everything, the API included | exists |
| Steps | `geoapps.steps` | a module of `@etl` steps | the steps runner and the flows, never the API | exists |
| Policies on a kind | `geoapps.kind_extensions` | a module that calls `extend_kind` | everything, after every kind | #46 |
| API routes | `geoapps.routers` | a `fastapi.APIRouter` | the API | #47 |
| Its own tables | `geoapps.migrations` | a module with `SCHEMA`, `metadata` and a `migrations/` folder | Alembic, autogenerate, the test reset | #48 |
| Web apps | `@geoapps/shell` | `registerApp(...)` in the plug-in's own web build | the plug-in's web build | #49 |

### Kinds and steps

These two are unchanged. A plug-in that brings a new phenomenon registers its kind in a light module (`geoapps-core` only, so the API can load it) and its steps in another, behind a `compute` extra when they need GeoStack. The rule that core code never branches on a kind's name applies to the plug-in's shared code too.

### Kind extensions

A plug-in may change how a kind it does not own is handled, but not what it stores:

```python
# geoapps_outreach/kinds.py, the target of [project.entry-points."geoapps.kind_extensions"]
from geoapps_core.kinds import PublishPolicy, extend_kind

extend_kind("ch4_plume", publish=PublishPolicy(allowed=True, delay_hours=72))
```

`extend_kind(name, **changes)` replaces the registered kind with `dataclasses.replace(kind, **changes)`. Only the policy fields may change (`title`, `validation`, `publish`). The marks, the geometry, the link rule, the entities and the size define the rows a kind writes, so changing them from outside would make the same table mean different things on two instances; `extend_kind` refuses them. Extensions load after every kind, and extending a kind that is not installed is an error rather than a silent no-op. When two extensions change the same field the one loaded last wins, and entry-point order is nothing to build on, so plug-ins should not overlap.

### Routers

```toml
[project.entry-points."geoapps.routers"]
outreach = "geoapps_outreach.api:router"
```

The API mounts each router under `/api/plugins/<name>/` with the tag `<name>`, after its own routers, so its routes appear in the OpenAPI schema the plug-in's web types are generated from. The API image runs no JAX, so a router module imports only what the API has: `geoapps-core`, `geoapps-db`, FastAPI and Pydantic. Work that needs more is a step, submitted as a job like any other.

### Schemas

A plug-in that keeps state of its own (contacts, threads, its own review states) owns exactly one schema, named after it, and migrates it as an Alembic branch next to geoapps' revisions:

```text
geoapps_outreach/db/
├── __init__.py      SCHEMA = "outreach"; metadata, its own MetaData (geoapps' NAMING)
├── models.py        its tables, all in SCHEMA; a foreign key to a core table
│                    points at the core Column (ForeignKey(Source.__table__.c.id))
├── repo.py          the only code that writes them
└── migrations/
    └── versions/    its revisions; the first has branch_labels = ("outreach",)
                     and depends_on the geoapps revision it needs
```

`geoapps-db upgrade` goes to every head, and `geoapps-db revision -m "..." --plugin outreach` autogenerates the plug-in's next revision on its branch (its first one with the `CREATE SCHEMA` and `DROP SCHEMA` lines autogenerate leaves out, and `depends_on` the current geoapps head). The drift test (A1) and `geoapps_db.testing.reset_database` include every installed plug-in's schema. A plug-in's revisions create, change and drop tables in its own schema only, and `geoapps_db.testing.core_tables_written_by` checks it: it renders the branch as SQL without running it and lists every core table named outside a foreign key, which a plug-in's own test asserts is empty.

### Web apps

The shell is the package `@geoapps/shell`, in `web/packages/shell`. It exports the shell (`App`), the API client (with `call`, for a plug-in's own routes), the app registry and the four core apps, ships its styles as `@geoapps/shell/styles.css`, and carries the offline basemap and the favicon in `public/`, which a plug-in's Vite config uses as its `publicDir`:

```tsx
import { App, coreApps, registerApp } from "@geoapps/shell";
import { OutreachPanel } from "./OutreachPanel";

registerApp(...coreApps);
registerApp({ id: "outreach", label: "Outreach", Panel: OutreachPanel });
```

Each panel receives a `ShellContext`: the configuration, the user, the map's bounds and zoom, the shared layers (detections, the queue, sources, facilities, watches, alerts, datasets), the installed event kinds, the selection, and `select`, `setSelected`, `selectSource`, `focus`, `setTab`, `changed(message)`, `say(message)`, the map overlays (`setScenes`, `setCogTiles`, `setCells`), and `setStage`, which draws the panel's own layers in place of the shared ones until it is set to null. A panel may also draw over the map and along the bottom of the page, with a React portal into `mapSlot` and `bottomSlot`. Apps are drawn in registration order, with Jobs last, which belongs to the shell. geoapps' own `web/` is then the smallest plug-in of all, the four core apps and nothing else. A plug-in's web build is its own Vite app, and generates its types from the OpenAPI schema of an API with the plug-in installed.

## What a plug-in may not do

The platform's rules were written for code in this repository; they hold for a plug-in in the same words.

1. **Write a core schema except through `geoapps_db.repo`.** It may read core tables through the repository functions, and writes only its own schema, through its own `repo` module.
2. **Let a predicted detection go downstream** (E4). Anything a plug-in builds on detections (an outreach thread, a report) reads validated rows only, and a status change goes through `repo.record_verdict`.
3. **Update history in place.** A fact that changes over time in its own schema carries `valid tstzrange` and closes it, as the core tables do.
4. **Change what a kind stores** (see Kind extensions above).
5. **Import another plug-in, or a private name of geoapps** (`_src`, a leading underscore). Plug-ins compose through geoapps, not through each other.
6. **Edit a shipped revision**, its own or anyone else's.

## Versioning: one tag, three pins

A plug-in builds against one geoapps release, and names it in three places:

| Pin | Where | What it is |
| --- | --- | --- |
| Python | `[tool.uv.sources]` | `geoapps-core = { git = "https://github.com/jejjohnson/geoapps", tag = "v0.0.1", subdirectory = "packages/geoapps-core" }`, and the same for each package it uses |
| Web | `web/package.json` | `"@geoapps/shell": "https://github.com/jejjohnson/geoapps/releases/download/v0.0.1/geoapps-shell-0.0.1.tgz"` |
| Image | `Dockerfile` | `FROM ghcr.io/jejjohnson/geoapps:v0.0.1`, then the plug-in installed on top with `uv pip install --no-sources .` |

Every release publishes the last two (#50); the first comes free with the tag. Nothing goes to PyPI or the npm registry yet: git tags and release assets need no account and no secret beyond the workflow's token, and they are enough while the plug-ins are ours. A plug-in that depends on a kind's `compute` extra also copies geoapps' `override-dependencies` and plumax's sources, because uv applies those only from the root of the project being installed.

## The template

The template is a [copier](https://copier.readthedocs.io) template that lives in this repository (`template/`, with `copier.yml` at the root and `_subdirectory: template`), so a template and the platform it targets carry one version:

```bash
copier copy --vcs-ref v0.0.1 gh:jejjohnson/geoapps geoapps-outreach   # generate
copier update --vcs-ref v0.0.2                                        # later, inside it
```

It asks for the plug-in's name, a title, a one-line description, its author, its licence (MIT or proprietary), and which of the six parts to include; the package and distribution names follow from the name. It generates the package with the entry points for those parts and a stub of each, tests that run against a throwaway PostGIS with `geoapps_db.testing`, a `web/` on `@geoapps/shell`, a Dockerfile and a `deploy/compose.yml` modelled on geoapps' local profile, CI, a README, and an AGENTS.md and CLAUDE.md that carry the rules on this page. The three pins are template variables, so `copier update` moves them together and keeps whatever the plug-in changed since.

A CI job in geoapps (`template`, running `.github/scripts/check-template.sh`, also `uv run poe template-check`) renders the template with every part switched on and runs the generated repository's lint, tests and web build against the working tree: its Python sources point at the checkout and its shell at a tarball packed from it, through a variable (`geoapps_path`) that exists for this check only. A change to the platform that breaks the template then fails here, before a release, rather than in a plug-in afterwards. The generated tests check what this page asks: each part is found through its entry point, the routes answer, the models match the revisions (A1), and the revisions write no core table.

## Decisions

| Date | Decision | Instead of |
| --- | --- | --- |
| 16 Dec 2026 | Extension points are entry points, as kinds and steps already are | A plug-in list in the instance config, or a fork |
| 16 Dec 2026 | A kind extension changes policies only | Overriding a kind wholesale, which would let two instances store different marks under one kind name |
| 16 Dec 2026 | A plug-in owns one schema, migrated as an Alembic branch | Plug-in tables in core schemas, or a database of their own |
| 16 Dec 2026 | Routes under `/api/plugins/<name>/` | Routes anywhere under `/api`, where two plug-ins or a later core router could collide |
| 16 Dec 2026 | The template is copier, in this repository | A separate template repository (drifts from the version it targets), or cookiecutter (generates once, cannot update) |
| 16 Dec 2026 | Python from git tags, the shell as a release tarball, the image on GHCR | PyPI and the npm registry, which need accounts and secrets and buy nothing while the plug-ins are ours |
