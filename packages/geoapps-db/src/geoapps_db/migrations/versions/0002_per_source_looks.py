"""Per-source looks and reference areas (#95).

``monitor.observation`` gains a ``source_id``, so a scene over an area holding several sources
records a look at each; ``monitor.location`` gains a point's ``radius_m``, so its polygon can be
redrawn when its source moves; ``ref.source_move`` keeps where a moved source was; and
``ref.area`` holds the basins, countries and concessions a region can be without anyone
monitoring it. Looks recorded before this revision keep a null
``source_id``: ``repo.source_looks`` reads them through their location's source.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_geospatial_table(
        "source_move",
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "from_geom",
            Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "to_geom",
            Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("by", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["ref.source.id"],
            name=op.f("fk_source_move_source_id_source"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_move")),
        schema="ref",
    )
    op.create_index(
        op.f("ix_source_move_source_id"), "source_move", ["source_id"], unique=False, schema="ref"
    )
    op.create_geospatial_table(
        "area",
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column(
            "area",
            Geometry(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("dataset_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "attrs", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('basin', 'country', 'concession')", name=op.f("ck_area_kind")),
        sa.ForeignKeyConstraint(
            ["dataset_id"], ["core.dataset.id"], name=op.f("fk_area_dataset_id_dataset")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_area")),
        sa.UniqueConstraint(
            "kind", "name", "dataset_id", name=op.f("uq_area_kind_name_dataset_id")
        ),
        schema="ref",
    )
    op.create_geospatial_index(
        "idx_area_area",
        "area",
        ["area"],
        unique=False,
        schema="ref",
        postgresql_using="gist",
        postgresql_ops={},
    )
    op.create_index(op.f("ix_area_dataset_id"), "area", ["dataset_id"], unique=False, schema="ref")
    op.create_index(op.f("ix_area_kind"), "area", ["kind"], unique=False, schema="ref")
    op.add_column("location", sa.Column("radius_m", sa.Float(), nullable=True), schema="monitor")
    op.add_column(
        "observation", sa.Column("source_id", sa.BigInteger(), nullable=True), schema="monitor"
    )
    op.create_index(
        op.f("ix_observation_source_id"),
        "observation",
        ["source_id"],
        unique=False,
        schema="monitor",
    )
    op.create_foreign_key(
        op.f("fk_observation_source_id_source"),
        "observation",
        "source",
        ["source_id"],
        ["id"],
        source_schema="monitor",
        referent_schema="ref",
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_observation_source_id_source"), "observation", schema="monitor", type_="foreignkey"
    )
    op.drop_index(op.f("ix_observation_source_id"), table_name="observation", schema="monitor")
    op.drop_column("observation", "source_id", schema="monitor")
    op.drop_column("location", "radius_m", schema="monitor")
    op.drop_index(op.f("ix_area_kind"), table_name="area", schema="ref")
    op.drop_index(op.f("ix_area_dataset_id"), table_name="area", schema="ref")
    op.drop_geospatial_index(
        "idx_area_area",
        table_name="area",
        schema="ref",
        postgresql_using="gist",
        column_name="area",
    )
    op.drop_geospatial_table("area", schema="ref")
    op.drop_index(op.f("ix_source_move_source_id"), table_name="source_move", schema="ref")
    op.drop_geospatial_table("source_move", schema="ref")
