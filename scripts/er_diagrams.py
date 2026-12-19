"""Write the data model's Mermaid ER diagrams from geoapps-db's SQLAlchemy models.

``docs/design/current/current-data-model.md`` draws the tables that exist: one
diagram of the domain tables and one per schema, with every column and its keys.
This script writes them between two markers in that page, from
``geoapps_db.models.Base.metadata``, so they cannot drift from the models.

Usage::

    uv run poe er-diagrams                           # rewrite the diagrams
    uv run python scripts/er_diagrams.py --check     # fail if stale

``tests/test_er_diagrams.py`` runs the check.
"""

from __future__ import annotations

from pathlib import Path

import cyclopts
from loguru import logger
from sqlalchemy import Column, Table, UniqueConstraint

from geoapps_db.models import Base

REPO = Path(__file__).resolve().parent.parent
PAGE = REPO / "docs" / "design" / "current" / "current-data-model.md"
START = (
    "<!-- er-diagrams:start (written by scripts/er_diagrams.py from the models; do not edit) -->"
)
END = "<!-- er-diagrams:end -->"

# The schemas in reading order: the record of runs, then the objects from a scene
# to the organisations behind a source, then the bookkeeping of lineage.
SCHEMAS = ("core", "ref", "review", "attribution", "monitor", "notify", "lineage")

# The domain diagram's tables: the chain from a sensor's scene to a detection, its
# source, the facility and organisations behind it, with monitoring and watches.
DOMAIN = (
    "ref.sensor",
    "ref.source",
    "ref.facility",
    "review.detection",
    "review.label",
    "monitor.location",
    "monitor.observation",
    "monitor.event",
    "notify.watch",
    "notify.alert",
    "attribution.source_facility",
    "attribution.facility_asset",
    "attribution.asset",
    "attribution.org_asset",
    "attribution.org",
    "attribution.facility_government",
)

TYPES = {
    "biginteger": "bigint",
    "integer": "int",
    "string": "text",
    "datetime": "timestamptz",
    "boolean": "bool",
}


def entity(table: Table) -> str:
    """Return a table's Mermaid name: ``review.detection`` is ``review_detection``."""
    return f"{table.schema}_{table.name}"


def qualified(table: Table) -> str:
    """Return a table's name with its schema, ``review.detection``."""
    return f"{table.schema}.{table.name}"


def column_type(column: Column) -> str:
    """Return a column's type as one lower-case word."""
    name = type(column.type).__name__.lower()
    return TYPES.get(name, name)


def column_line(column: Column, unique: set[str]) -> str:
    """Return one attribute line: its type, its name and its keys (PK, FK, UK)."""
    keys = []
    if column.primary_key:
        keys.append("PK")
    if column.foreign_keys:
        keys.append("FK")
    if column.name in unique and not column.primary_key:
        keys.append("UK")
    suffix = f" {','.join(keys)}" if keys else ""
    return f"        {column_type(column)} {column.name}{suffix}"


def attributes(table: Table) -> list[str]:
    """Return a table's attribute lines: keys first, then the columns in table order."""
    unique = {
        column.name
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint) and len(constraint.columns) == 1
        for column in constraint.columns
    }
    unique |= {column.name for column in table.columns if column.unique}
    ordered = sorted(table.columns, key=lambda c: (not c.primary_key, not c.foreign_keys))
    return [column_line(column, unique) for column in ordered]


def relationships(tables: list[Table], keep: set[str] | None = None) -> list[str]:
    """Return one line per foreign key of ``tables``.

    Args:
        tables: The tables whose foreign keys are drawn.
        keep: If given, only foreign keys between two tables named here (and not
            from a table to itself) are drawn.

    Returns:
        Lines such as ``ref_source |o--o{ review_detection : "source_id"``, where
        ``||`` is a required key and ``|o`` a nullable one.
    """
    lines = []
    for table in tables:
        for column in table.columns:
            for key in column.foreign_keys:
                parent = key.column.table
                if keep is not None and (
                    qualified(parent) not in keep or qualified(table) not in keep or parent is table
                ):
                    continue
                end = "|o" if column.nullable else "||"
                lines.append(f'    {entity(parent)} {end}--o{{ {entity(table)} : "{column.name}"')
    return lines


def schema_diagram(schema: str, tables: list[Table]) -> str:
    """Return the diagram of one schema: its tables with columns, others as bare boxes."""
    mine = [table for table in tables if table.schema == schema]
    lines = ["erDiagram"]
    for table in mine:
        lines.append(f"    {entity(table)} {{")
        lines.extend(attributes(table))
        lines.append("    }")
    others = {
        key.column.table
        for table in mine
        for column in table.columns
        for key in column.foreign_keys
        if key.column.table.schema != schema
    }
    lines.extend(f"    {entity(table)}" for table in sorted(others, key=qualified))
    lines.extend(relationships(mine))
    return "\n".join(lines)


def render_block(tables: list[Table]) -> str:
    """Return every diagram, as the Markdown that goes between the markers."""
    domain = [table for table in tables if qualified(table) in DOMAIN]
    parts = [
        "### The domain tables",
        "",
        "The chain from a sensor's scene to a detection, its source, the facility behind it and the organisations behind that, with the watches and monitoring around it. Every row a step writes also names its `core.run`, and imported rows their `core.dataset` and `core.assertion`; those links are left out here and drawn in each schema's diagram.",
        "",
        "```mermaid",
        "\n".join(["erDiagram", *relationships(domain, set(DOMAIN))]),
        "```",
    ]
    for schema in SCHEMAS:
        parts += [
            "",
            f"### {schema}",
            "",
            f"Every table of `{schema}` with its columns; tables of other schemas that `{schema}` points at are drawn as bare boxes.",
            "",
            "```mermaid",
            schema_diagram(schema, tables),
            "```",
        ]
    return "\n".join(parts)


def render(page: str, tables: list[Table]) -> str:
    """Return the page with the diagrams written between its markers.

    Args:
        page: The text of the data model page.
        tables: The tables to draw.

    Returns:
        The new text of the page.

    Raises:
        ValueError: If the page lacks either marker.
    """
    if START not in page or END not in page:
        raise ValueError(f"{PAGE.name} has no er-diagrams markers")
    before = page[: page.index(START)]
    after = page[page.index(END) + len(END) :]
    return f"{before}{START}\n\n{render_block(tables)}\n\n{END}{after}"


def tables() -> list[Table]:
    """Return geoapps' own tables, in schema then name order."""
    known = [table for table in Base.metadata.tables.values() if table.schema in SCHEMAS]
    return sorted(known, key=lambda t: (SCHEMAS.index(t.schema), t.name))


app = cyclopts.App(help=__doc__.splitlines()[0], result_action="return_value")


@app.default
def main(*, check: bool = False) -> int:
    """Write the diagrams, or check that they are current.

    Args:
        check: Report stale diagrams instead of rewriting them.

    Returns:
        ``0`` when the diagrams are current or were written, ``1`` when
        ``check`` finds them stale.
    """
    current = PAGE.read_text(encoding="utf-8")
    expected = render(current, tables())
    if current == expected:
        logger.success("{} is current", PAGE.relative_to(REPO))
        return 0
    if check:
        logger.error("{} is stale: run `uv run poe er-diagrams`", PAGE.relative_to(REPO))
        return 1
    PAGE.write_text(expected, encoding="utf-8")
    logger.success("wrote {}", PAGE.relative_to(REPO))
    return 0


if __name__ == "__main__":
    raise SystemExit(app())
