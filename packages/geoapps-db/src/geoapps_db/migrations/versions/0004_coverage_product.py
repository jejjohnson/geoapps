"""The coverage product, and the catalog scenes it is counted from (#97).

``monitor.catalog_scene`` holds what the catalogs list over the places we watch;
``monitor.coverage_day`` the overpasses per day, H3 cell and sensor, held or not;
``monitor.coverage_extent`` which days were searched over which area; and
``monitor.look_estimate`` what a catalog had us expect of a look beside what it showed.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_geospatial_table(
        "catalog_scene",
        sa.Column("catalog", sa.String(length=128), nullable=False),
        sa.Column("collection", sa.String(length=256), nullable=False),
        sa.Column("sensor", sa.String(length=128), nullable=False),
        sa.Column("scene_id", sa.String(length=256), nullable=False),
        sa.Column("t_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("t_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "footprint",
            Geometry(
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("scene_cloud", sa.Float(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("t_start <= t_end", name=op.f("ck_catalog_scene_interval")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_catalog_scene")),
        sa.UniqueConstraint("sensor", "scene_id", name=op.f("uq_catalog_scene_sensor_scene_id")),
        schema="monitor",
    )
    op.create_geospatial_index(
        "idx_catalog_scene_footprint",
        "catalog_scene",
        ["footprint"],
        unique=False,
        schema="monitor",
        postgresql_using="gist",
        postgresql_ops={},
    )
    op.create_index(
        op.f("ix_catalog_scene_t_start"),
        "catalog_scene",
        ["t_start"],
        unique=False,
        schema="monitor",
    )
    op.create_table(
        "coverage_day",
        sa.Column("cell", sa.String(length=16), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("sensor", sa.String(length=128), nullable=False),
        sa.Column("scenes", sa.Integer(), nullable=False),
        sa.Column("held", sa.Integer(), nullable=False),
        sa.Column("clear", sa.Integer(), nullable=False),
        sa.Column("likely_clear", sa.Integer(), nullable=False),
        sa.Column("detection_limit", sa.Float(), nullable=True),
        sa.CheckConstraint(
            "clear <= held AND held + likely_clear <= scenes", name=op.f("ck_coverage_day_counts")
        ),
        sa.PrimaryKeyConstraint("cell", "day", "sensor", name=op.f("pk_coverage_day")),
        schema="monitor",
    )
    op.create_table(
        "coverage_extent",
        sa.Column("location_id", sa.BigInteger(), nullable=True),
        sa.Column("ref_area_id", sa.BigInteger(), nullable=True),
        sa.Column("sensor", sa.String(length=128), nullable=False),
        sa.Column("first_day", sa.Date(), nullable=False),
        sa.Column("last_day", sa.Date(), nullable=False),
        sa.Column(
            "searched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("first_day <= last_day", name=op.f("ck_coverage_extent_days")),
        sa.CheckConstraint(
            "num_nonnulls(location_id, ref_area_id) = 1", name=op.f("ck_coverage_extent_one_area")
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["monitor.location.id"],
            name=op.f("fk_coverage_extent_location_id_location"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ref_area_id"],
            ["ref.area.id"],
            name=op.f("fk_coverage_extent_ref_area_id_area"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_coverage_extent")),
        schema="monitor",
    )
    op.create_index(
        op.f("ix_coverage_extent_location_id_ref_area_id_sensor"),
        "coverage_extent",
        ["location_id", "ref_area_id", "sensor"],
        unique=True,
        schema="monitor",
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(
        op.f("ix_coverage_extent_ref_area_id"),
        "coverage_extent",
        ["ref_area_id"],
        unique=False,
        schema="monitor",
    )
    op.create_table(
        "look_estimate",
        sa.Column("observation_id", sa.BigInteger(), nullable=False),
        sa.Column("catalog_scene_id", sa.BigInteger(), nullable=False),
        sa.Column("scene_cloud", sa.Float(), nullable=False),
        sa.Column("likely_clear", sa.Boolean(), nullable=False),
        sa.Column("clear", sa.Boolean(), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["catalog_scene_id"],
            ["monitor.catalog_scene.id"],
            name=op.f("fk_look_estimate_catalog_scene_id_catalog_scene"),
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["monitor.observation.id"],
            name=op.f("fk_look_estimate_observation_id_observation"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_look_estimate")),
        sa.UniqueConstraint("observation_id", name=op.f("uq_look_estimate_observation_id")),
        schema="monitor",
    )
    op.create_index(
        op.f("ix_look_estimate_catalog_scene_id"),
        "look_estimate",
        ["catalog_scene_id"],
        unique=False,
        schema="monitor",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_look_estimate_catalog_scene_id"), table_name="look_estimate", schema="monitor"
    )
    op.drop_table("look_estimate", schema="monitor")
    op.drop_index(
        op.f("ix_coverage_extent_ref_area_id"), table_name="coverage_extent", schema="monitor"
    )
    op.drop_index(
        op.f("ix_coverage_extent_location_id_ref_area_id_sensor"),
        table_name="coverage_extent",
        schema="monitor",
        postgresql_nulls_not_distinct=True,
    )
    op.drop_table("coverage_extent", schema="monitor")
    op.drop_table("coverage_day", schema="monitor")
    op.drop_index(op.f("ix_catalog_scene_t_start"), table_name="catalog_scene", schema="monitor")
    op.drop_geospatial_index(
        "idx_catalog_scene_footprint",
        table_name="catalog_scene",
        schema="monitor",
        postgresql_using="gist",
        column_name="footprint",
    )
    op.drop_geospatial_table("catalog_scene", schema="monitor")
