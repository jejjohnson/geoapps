"""Plug-in schemas: tables a plug-in owns, migrated as Alembic branches (#48).

A plug-in that keeps state of its own contributes a module through the
``geoapps.migrations`` entry point (docs/design/06-plug-ins.md). The module
exposes ``SCHEMA``, the one schema it owns, and ``metadata``, its own
``MetaData`` whose tables all live in that schema (foreign keys to core tables
point at the core ``Column`` objects, so the two metadatas need not merge). Its
revisions live beside it in ``migrations/versions/``; the first carries
``branch_labels = (<name>,)`` and ``depends_on`` the geoapps revision it needs.

Alembic, autogenerate, the drift test (A1) and ``geoapps_db.testing`` use
``plugin_schemas`` and ``all_schemas`` so an installed plug-in is migrated,
compared and reset with the core. A plug-in writes only its own schema.
"""

from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from sqlalchemy import MetaData

from geoapps_db.models import SCHEMAS

MIGRATIONS_ENTRY_POINT_GROUP = "geoapps.migrations"


class PluginSchemaError(ValueError):
    """A plug-in's schema module breaks the contract: a name, a schema or a table out of place."""


@dataclass(frozen=True)
class PluginSchema:
    """One installed plug-in's schema: its name, the schema it owns, its tables and its revisions."""

    name: str  # the entry-point name, also the Alembic branch label
    schema: str  # the one schema it owns
    metadata: MetaData  # its tables, all in ``schema``
    versions: Path  # its revisions


def plugin_schemas() -> list[PluginSchema]:
    """Every installed plug-in's schema, checked against the contract.

    Raises:
        PluginSchemaError: two plug-ins share a name or a schema, a plug-in claims a core
            schema, a table lies outside its plug-in's schema, or the revisions folder is missing.
    """
    found: list[PluginSchema] = []
    for ep in entry_points(group=MIGRATIONS_ENTRY_POINT_GROUP):
        module = ep.load()
        schema, metadata = module.SCHEMA, module.metadata
        versions = Path(module.__file__).parent / "migrations" / "versions"
        if schema in SCHEMAS:
            raise PluginSchemaError(f"plug-in {ep.name!r} claims the core schema {schema!r}")
        for other in found:
            if ep.name == other.name or schema == other.schema:
                raise PluginSchemaError(
                    f"plug-ins {other.name!r} and {ep.name!r} share a name or a schema"
                )
        stray = sorted(t.fullname for t in metadata.tables.values() if t.schema != schema)
        if stray:
            raise PluginSchemaError(f"plug-in {ep.name!r} has tables outside {schema!r}: {stray}")
        if not versions.is_dir():
            raise PluginSchemaError(f"plug-in {ep.name!r} has no revisions folder at {versions}")
        found.append(PluginSchema(ep.name, schema, metadata, versions))
    return found


def all_schemas() -> tuple[str, ...]:
    """The core schemas, then every installed plug-in's."""
    return SCHEMAS + tuple(p.schema for p in plugin_schemas())
