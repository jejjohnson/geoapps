# Current state: plug-ins

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

A plug-in is a repository that installs on top of one tagged geoapps release (today `v0.0.1`) and adds to it through entry points; geoapps never imports it by name. The design and its rules are [06-plug-ins](../06-plug-ins.md); this page lists what exists.

| Contributes | Entry point | Loaded by | On `main` |
|---|---|---|---|
| An event kind | `geoapps.kinds` | everything, the API included | yes |
| Steps | `geoapps.steps` | the steps runner and the flows, never the API | yes |
| Policies on a kind | `geoapps.kind_extensions` | everything, after every kind | yes (#46) |
| API routes | `geoapps.routers`, mounted under `/api/plugins/<name>/` | the API | yes (#47) |
| Its own tables | `geoapps.migrations`, one schema as an Alembic branch | Alembic, autogenerate, the test reset | yes (#48) |
| Web apps | `registerApp(...)` from `@geoapps/shell` in the plug-in's own web build | the plug-in's web build | yes (#49) |

A plug-in writes only its own schema, through its own repository module, and its revisions touch no core table (`geoapps_db.testing.core_tables_written_by` checks it).

## The template

`template/` and `copier.yml` generate and update plug-ins (`copier copy --vcs-ref v0.0.1 gh:jejjohnson/geoapps <name>`). CI's `template` job renders it with every part on and runs the generated repository's checks against the working tree. Each release publishes what plug-ins build on: the image `ghcr.io/jejjohnson/geoapps:<tag>` and the shell tarball.

## Plug-ins that exist

`geoapps-mars` (private), generated from `v0.0.1` with every part on: the stubs the template writes (a `mars_hello` step, notes on a source under `/api/plugins/mars/`, a `mars.note` table and a MARS tab), and none of the team's workflow yet.

## Not yet

`geoapps.sheets` (the team table) is decided for the target ([the team table](../target/apps/target-team-table.md), [plug-ins](../target/core/target-plug-ins.md)); outreach stays inside a plug-in and is not a contribution.
