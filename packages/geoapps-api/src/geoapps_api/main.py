"""FastAPI application: the contract the shell and geoapps-client both use.

Routes (all under /api), one router per app (``geoapps_api.routers``):
    health, stats, config, kinds, sensors, datasets   shell: what every app reads
    sources, sources/{id}, facilities, events         reference layers and one source's history
    etl, etl/{name}/jobs, jobs/{id}                   registered steps and jobs (H1, K)
    explore/coverage, explore/region/sources, …       Explorer: how well places are seen (#94)
    explore/search                                    Explorer: catalog search only (H2)
    satellites, satellites/{name}/available           Satellites: what each has over a view (#104)
    detections, queue, detections/{id}/verdict, …     Labeller: the queue and verdicts (E)
    watches, alerts, feedback                         Watchlist: watches and alerts (G3)
    sources/{id}/propose, attributions/{id}           Attribution: proposals and decisions (F)
    plugins/<name>/…                                  each installed plug-in's router (#47)

Single-user mode (auth disabled) takes the user name from the ``X-Geoapps-User``
header, defaulting to "local". Sign-in arrives with the authentication design.
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from geoapps_api.plugins import include_plugin_routers
from geoapps_api.routers import attribute, explore, jobs, label, reference, satellites, shell, watch

app = FastAPI(
    title="geoapps",
    version="0.0.1",
    description="Validation, attribution, watchlists and research over remote-sensing events.",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("GEOAPPS_CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    GZipMiddleware, minimum_size=100_000
)  # a basin's cells are megabytes of outlines
for router in (shell, reference, jobs, explore, satellites, label, watch, attribute):
    app.include_router(router.router)
include_plugin_routers(app)


def serve() -> None:
    import uvicorn

    uvicorn.run(
        "geoapps_api.main:app",
        host=os.environ.get("GEOAPPS_API_HOST", "0.0.0.0"),
        port=int(os.environ.get("GEOAPPS_API_PORT", "8000")),
        reload=bool(os.environ.get("GEOAPPS_API_RELOAD")),
    )


def dump_openapi() -> None:
    """Write the OpenAPI schema the web client's types are generated from."""
    import json
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "web/openapi.json"
    with open(path, "w") as f:
        json.dump(app.openapi(), f, indent=2)
        f.write("\n")
    print(f"wrote {path}")
