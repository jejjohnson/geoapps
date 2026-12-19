# Target: deployment and data placement

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; workstreams B, C and M of the design plan

geoapps is an app, not a dataset: each instance brings its own data, storage, compute and users, and one person on a laptop and a small team run the same code.

- **One database for one person or many.** PostgreSQL with PostGIS (and pgSTAC) in both profiles; single-user mode only switches sign-in off, and nothing else branches on the profile.
- **Two profiles.** Local (one machine, Docker Compose, today's `compose.local.yml`) and team (managed Postgres, more workers, Keycloak, eoAPI, MLflow).
- **Rasters stay on object storage.** titiler serves COGs (`/cog`), mosaics over pgSTAC (`/searches`) and Zarr cubes (titiler.xarray, `/md`); Postgres holds only items, footprints and validity masks.
- **Sources are configuration.** Public STAC catalogs, private buckets and local folders, each with a licence and a mirror policy (full, crop, reference); private data stays private, and the code enforces licences it does not choose.
- **Jobs go to a configured executor**: the local machine, a container or cloud batch, running the same steps.
- **The public catalog is a one-way export**, off unless the instance enables it: dated GeoParquet and PMTiles from `public_*` views of public plumes only (the top of the ladder), with a pointer flipped after validation. The **public viewer** is the Explorer built with no API, reading that export.
- **The researcher's way in and out** is `geoapps-client`: search, open, push scratch layers to a sandbox stream, opened from the app with the current view.
