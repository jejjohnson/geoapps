# Getting started

## With Docker

```bash
cp geoapps.toml.example geoapps.toml
docker compose -f deploy/compose.local.yml up --build
```

Open http://localhost:5173, go to **Jobs** and submit an import step; the **Validate** tab fills with what it brought in. The API docs are at http://localhost:8000/api/docs, and every job is a flow run in Prefect's UI at http://localhost:4200. For a first run on public data, follow [the running example](design/04-running-example-methane.md#id-4-try-it).

## Without Docker

You need [uv](https://docs.astral.sh/uv/), Node 20 or newer, and PostgreSQL with PostGIS 3.4.

```bash
uv sync
cp geoapps.toml.example geoapps.toml
export GEOAPPS_DATABASE_URL=postgresql+psycopg://geoapps:geoapps@localhost:5432/geoapps

uv run geoapps-db upgrade                                             # create schemas and tables
uv run geoapps-steps run import_detections '{"source": "my.geojson", "kind": "ch4_plume"}'
uv run geoapps-api &                                                  # http://localhost:8000/api/docs

cd web && npm install && npm run dev                                  # http://localhost:5173
```

`geoapps-steps run` records the job and runs it in that process. For the **Jobs** panel to launch jobs too, run a Prefect server and the flows beside the API:

```bash
export PREFECT_API_URL=http://127.0.0.1:4200/api                     # the API reads it too
uv run prefect server start &                                         # http://localhost:4200
uv run geoapps-flows serve &                                          # one deployment per step
```

Catalog previews need titiler on port 8001 (`docker compose -f deploy/compose.local.yml up titiler` runs just that).

### Bring your own detections

`import_detections` takes a GeoJSON FeatureCollection, from a path or URL. Each feature's geometry is the kind's shape (or a point when only the location is known), and its properties hold an `observed_at` time and the kind's marks; `GET /api/kinds` lists each kind's marks schema. Every row lands as `predicted` and waits for a verdict.
