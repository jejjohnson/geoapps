"""Helpers for test suites that run against a throwaway PostGIS database.

geoapps' own tests and a plug-in's (docs/design/06-plug-ins.md) use the same
two: ``reset_database`` before each database test, and
``core_tables_written_by`` to check that a plug-in's revisions stay in its schema.
"""

import io
import re

from sqlalchemy import create_engine, text

from geoapps_db.models import SCHEMAS
from geoapps_db.plugins import all_schemas

# a qualified name in a core schema, unless it follows REFERENCES (a foreign key may point at core)
_CORE_NAME = re.compile(
    r"(?<!REFERENCES )\b(" + "|".join(SCHEMAS) + r")\.(\w+)",
)


def reset_database(url: str) -> None:
    """Drop every geoapps schema, core and plug-in, and replay every branch's revisions."""
    engine = create_engine(url)
    with engine.begin() as conn:
        # plug-in schemas come last in all_schemas() and point at core, so they go first
        for schema in reversed(all_schemas()):
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
    engine.dispose()
    from alembic import command

    from geoapps_db.cli import alembic_config

    command.upgrade(alembic_config(url), "heads")


def core_tables_written_by(plugin: str, url: str) -> set[str]:
    """The core tables a plug-in's revisions would create, change or write, from their SQL.

    Renders the plug-in's branch as SQL (Alembic's offline mode, so nothing runs) from the
    geoapps head it depends on, and returns every core-qualified name in it other than
    the Alembic version table and foreign-key targets. A plug-in's own test asserts it is
    empty: a plug-in writes only its own schema.
    """
    from alembic import command

    from geoapps_db.cli import alembic_config, core_head

    buffer = io.StringIO()
    cfg = alembic_config(url)
    cfg.output_buffer = buffer
    command.upgrade(cfg, f"{core_head(cfg)}:{plugin}@head", sql=True)
    names = {f"{schema}.{table}" for schema, table in _CORE_NAME.findall(buffer.getvalue())}
    return names - {"core.alembic_version"}
