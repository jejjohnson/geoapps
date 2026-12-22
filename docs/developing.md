# Developing

## Tests

The pure tests run anywhere. The database tests need a throwaway PostGIS database, because they drop and recreate every geoapps schema.

```bash
uv run poe test                                        # the database tests skip without the URL
GEOAPPS_TEST_DATABASE_URL=postgresql+psycopg://geoapps:geoapps@localhost:5432/geoapps_test uv run poe test
uv run poe check                                       # lint, format, types, tests and the web build, as CI runs them
```

`uv run poe` lists every task. The rules for agents and contributors (the package map, the contracts, the checks before a commit, review and PR conventions) are in [`AGENTS.md`](https://github.com/jejjohnson/geoapps/blob/main/AGENTS.md), and in the files under `.claude/rules/` that it points to.

Tests are named after the design plan's gates, so a failing test points at the decision it protects:

| Gate | What the test checks |
|---|---|
| A1 | migrations go head → base → head, and the models match head exactly |
| A2 | 10,000 random role links leave no overlap; a source sits on one facility at a time (exclusion constraints) |
| A3 | with 3 operator changes, "who operated it on date X?" is right on 1,000 of 1,000 random dates |
| E1 | a label carries over to a reprocessed shape when IoU ≥ 0.5 |
| E4 | a rejected detection raises no alert; only a confirmed one reaches watches |
| E5 | queue priority decays by e⁻¹ one λ past the window; detections whose window is closing always alert |
| F1 | a candidate source directly downwind of the detection scores zero |
| G3, H5 | looks needed to verify that something stopped; the persistence posterior |
| H1 | invalid step parameters return 422 and create no job |
| K1 | resubmitting a job with the same key returns the same job |
| L2 | marks are validated against the event kind before a row exists |
| — | events chain by a gap rule, or split at a clear look; persistence counts only looks able to see the threshold |
| — | importing the same bytes is a no-op; a re-import never rewrites a reviewed detection |

## Changing the API

The web client's types come from the backend's OpenAPI schema, so a renamed field breaks `npm run build` rather than the page:

```bash
uv run geoapps-openapi web/openapi.json && (cd web && npm run gen:api)
```

## Changing the schema

```bash
uv run geoapps-db revision -m "add attribution links"  # autogenerate from the models
uv run geoapps-db upgrade
```

The history starts at one migration, `0001_initial_schema`, since the walking skeleton's six were squashed on 15 Dec 2026 ([data model §2](design/03-data-model.md#id-2-schemas)). A database created before that is dropped and created again; from here on a shipped migration is never edited, and every change is a new revision.
