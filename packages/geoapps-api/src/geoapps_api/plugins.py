"""Plug-in routers (docs/design/06-plug-ins.md, #47).

A plug-in contributes API routes through the ``geoapps.routers`` entry point,
whose target is a ``fastapi.APIRouter``. Each is mounted under
``/api/plugins/<name>/`` with the tag ``<name>``, after geoapps' own routers, so
its routes appear in the OpenAPI schema its web types are generated from. A
router module imports only what the API has (geoapps-core, geoapps-db, FastAPI,
Pydantic): the API runs no steps and no JAX.
"""

from importlib.metadata import entry_points

from fastapi import APIRouter, FastAPI

ROUTER_ENTRY_POINT_GROUP = "geoapps.routers"
PREFIX = "/api/plugins"


def include_plugin_routers(app: FastAPI) -> list[str]:
    """Mount every installed plug-in's router on ``app`` and return the plug-ins' names.

    Raises:
        ValueError: two plug-ins share a name.
        TypeError: an entry point does not name an ``APIRouter``.
    """
    names: list[str] = []
    for ep in entry_points(group=ROUTER_ENTRY_POINT_GROUP):
        if ep.name in names:
            raise ValueError(f"two plug-ins contribute routers under the name {ep.name!r}")
        router = ep.load()
        if not isinstance(router, APIRouter):
            raise TypeError(
                f"entry point {ep.name!r} in {ROUTER_ENTRY_POINT_GROUP} names "
                f"{type(router).__name__}, not a fastapi.APIRouter"
            )
        app.include_router(router, prefix=f"{PREFIX}/{ep.name}", tags=[ep.name])
        names.append(ep.name)
    return names
