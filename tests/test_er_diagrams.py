"""The data model's ER diagrams (docs/design/current/current-data-model.md) are current.

``scripts/er_diagrams.py`` writes them from geoapps-db's models; a schema change
that forgets to rerun it leaves the page describing tables that no longer exist.
The check imports only the models, so it sits in the fast tier.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "er_diagrams.py"
if not SCRIPT.is_file():
    # A built distribution ships tests/ without the repository root.
    pytest.skip("scripts/er_diagrams.py is not present", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("er_diagrams", SCRIPT)
assert _spec is not None and _spec.loader is not None
er_diagrams = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(er_diagrams)


def test_er_diagrams_are_current() -> None:
    current = er_diagrams.PAGE.read_text(encoding="utf-8")
    assert current == er_diagrams.render(current, er_diagrams.tables()), (
        "the ER diagrams are stale: run `uv run poe er-diagrams` and commit the page."
    )


def test_every_table_is_drawn_once_with_its_keys() -> None:
    tables = er_diagrams.tables()
    block = er_diagrams.render_block(tables)
    for table in tables:
        assert block.count(f"    {er_diagrams.entity(table)} {{") == 1, table.fullname
    # review.detection's id is its key, and its source a nullable foreign key
    assert "bigint id PK" in block
    assert 'ref_source |o--o{ review_detection : "source_id"' in block


def test_a_page_without_markers_is_refused() -> None:
    with pytest.raises(ValueError, match="markers"):
        er_diagrams.render("# no markers here\n", [])
