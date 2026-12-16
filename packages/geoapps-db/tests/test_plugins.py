"""Plug-in schemas (#48): a plug-in's tables migrate, compare and reset with the core's.

The stand-in plug-in lives in ``plugin_fixture/geoapps_testplug``; its entry point is
patched into ``geoapps_db.plugins`` rather than installed.
"""

import os
import sys
import textwrap
from pathlib import Path

import pytest
from sqlalchemy import MetaData, Table, create_engine, inspect

from geoapps_db import plugins

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
FIXTURE = Path(__file__).parent / "plugin_fixture"


class _EntryPoint:
    def __init__(self, name, module):
        self.name, self._module = name, module

    def load(self):
        return self._module


def _install(monkeypatch, *eps):
    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda group: list(eps) if group == plugins.MIGRATIONS_ENTRY_POINT_GROUP else [],
    )


@pytest.fixture()
def testplug(monkeypatch):
    monkeypatch.syspath_prepend(str(FIXTURE))
    import geoapps_testplug

    _install(monkeypatch, _EntryPoint("testplug", geoapps_testplug))
    return geoapps_testplug


@pytest.fixture()
def url():
    if not URL:
        pytest.skip("set GEOAPPS_TEST_DATABASE_URL to run database tests")
    return URL


def test_a1_plugin_branch_round_trips_and_matches_its_models(testplug, url):
    """A1 with a plug-in: every head → base → every head, and both metadatas match the database."""
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from geoapps_db.autogen import include_name, include_object
    from geoapps_db.cli import alembic_config
    from geoapps_db.models import Base
    from geoapps_db.testing import reset_database

    reset_database(url)
    engine = create_engine(url)
    assert "note" in inspect(engine).get_table_names(schema="testplug")
    cfg = alembic_config(url)
    command.downgrade(cfg, "base")
    assert "testplug" not in inspect(engine).get_schema_names()
    command.upgrade(cfg, "heads")
    with engine.connect() as conn:
        ctx = MigrationContext.configure(
            conn,
            opts={
                "include_schemas": True,
                "include_name": include_name,
                "include_object": include_object,
            },
        )
        assert compare_metadata(ctx, [Base.metadata, testplug.metadata]) == []
    engine.dispose()


def test_plugin_revisions_stay_in_their_schema(testplug, url):
    from geoapps_db.testing import core_tables_written_by, reset_database

    reset_database(url)
    # the note's foreign key points at ref.source, which a plug-in may do
    assert core_tables_written_by("testplug", url) == set()


def test_a_plugin_revision_that_writes_core_is_caught(monkeypatch, tmp_path, url):
    """A hand-written revision that changes a detection's status would bypass record_verdict."""
    package = tmp_path / "geoapps_badplug"
    versions = package / "migrations" / "versions"
    versions.mkdir(parents=True)
    (package / "__init__.py").write_text(
        "from sqlalchemy import MetaData\nSCHEMA = 'badplug'\nmetadata = MetaData(schema=SCHEMA)\n"
    )
    (versions / "0001_bad.py").write_text(
        textwrap.dedent(
            """
            from alembic import op

            revision = "bad0001"
            down_revision = None
            branch_labels = ("badplug",)
            depends_on = "0001"


            def upgrade():
                op.execute("CREATE SCHEMA IF NOT EXISTS badplug")
                op.execute("UPDATE review.detection SET status = 'validated'")


            def downgrade():
                op.execute("DROP SCHEMA IF EXISTS badplug")
            """
        )
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    import geoapps_badplug

    _install(monkeypatch, _EntryPoint("badplug", geoapps_badplug))
    from geoapps_db.testing import core_tables_written_by

    assert core_tables_written_by("badplug", url) == {"review.detection"}
    sys.modules.pop("geoapps_badplug", None)


def test_plugin_schema_contract(monkeypatch, testplug):
    """A plug-in's schema is its own: not a core schema, not shared, and holding all its tables."""
    assert plugins.all_schemas()[-1] == "testplug"

    class _Claims:
        SCHEMA = "review"
        metadata = MetaData()
        __file__ = testplug.__file__

    _install(monkeypatch, _EntryPoint("claims", _Claims))
    with pytest.raises(plugins.PluginSchemaError, match="core schema"):
        plugins.plugin_schemas()

    _install(monkeypatch, _EntryPoint("testplug", testplug), _EntryPoint("again", testplug))
    with pytest.raises(plugins.PluginSchemaError, match="share"):
        plugins.plugin_schemas()

    class _Stray:
        SCHEMA = "stray"
        metadata = MetaData()
        __file__ = testplug.__file__

    Table("misplaced", _Stray.metadata, schema="public")
    _install(monkeypatch, _EntryPoint("stray", _Stray))
    with pytest.raises(plugins.PluginSchemaError, match="outside"):
        plugins.plugin_schemas()
