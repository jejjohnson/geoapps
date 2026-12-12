"""Lineage and monitoring: the lineage schema, run parents and recipes, and what the daily flow records.

Option A of jejjohnson/geoapps#1 (#2 to #6): lineage.recipe, snapshot, product, run_io,
model_version and model_tag (tag bindings with a valid range, one at a time per name);
core.run gains parent_id and recipe_id; ref.source names its discovery detection (added
after both tables, since review.detection points back at ref.source); monitor.location
carries chain overrides, monitor.observation why a look was unusable and the scene's
conditions; monitor.persistence_estimate holds π_on per source, period and model version.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-12 23:57:50.925832
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS lineage")
    op.create_table(
        "model_version",
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("registry_hash", sa.String(length=64), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_version")),
        sa.UniqueConstraint("registry_hash", name=op.f("uq_model_version_registry_hash")),
        schema="lineage",
    )
    op.create_index(
        op.f("ix_model_version_kind"), "model_version", ["kind"], unique=False, schema="lineage"
    )
    op.create_table(
        "product",
        sa.Column("href", sa.String(length=1024), nullable=False),
        sa.Column("stac_item_id", sa.String(length=256), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product")),
        sa.UniqueConstraint("href", name=op.f("uq_product_href")),
        schema="lineage",
    )
    op.create_table(
        "model_tag",
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("model_version_id", sa.BigInteger(), nullable=False),
        sa.Column("set_by", sa.String(length=128), server_default="system", nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("valid", postgresql.TSTZRANGE(), server_default="(,)", nullable=False),
        postgresql.ExcludeConstraint(
            (sa.column("kind"), "="),
            (sa.column("name"), "="),
            (sa.column("valid"), "&&"),
            using="gist",
            name="ex_model_tag_one_binding",
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["lineage.model_version.id"],
            name=op.f("fk_model_tag_model_version_id_model_version"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_tag")),
        schema="lineage",
    )
    op.create_table(
        "recipe",
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "definition",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "params", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("model_version_id", sa.BigInteger(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["lineage.model_version.id"],
            name=op.f("fk_recipe_model_version_id_model_version"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recipe")),
        sa.UniqueConstraint("content_hash", name=op.f("uq_recipe_content_hash")),
        schema="lineage",
    )
    op.create_index(
        op.f("ix_recipe_model_version_id"),
        "recipe",
        ["model_version_id"],
        unique=False,
        schema="lineage",
    )
    op.create_table(
        "run_io",
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("product_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sa.String(length=8), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('input', 'output')", name=op.f("ck_run_io_role")),
        sa.ForeignKeyConstraint(
            ["product_id"], ["lineage.product.id"], name=op.f("fk_run_io_product_id_product")
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["core.run.id"], name=op.f("fk_run_io_run_id_run"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_run_io")),
        sa.UniqueConstraint(
            "run_id", "product_id", "role", name=op.f("uq_run_io_run_id_product_id_role")
        ),
        schema="lineage",
    )
    op.create_index(
        op.f("ix_run_io_product_id"), "run_io", ["product_id"], unique=False, schema="lineage"
    )
    op.create_index(op.f("ix_run_io_run_id"), "run_io", ["run_id"], unique=False, schema="lineage")
    op.create_table(
        "snapshot",
        sa.Column("repo", sa.String(length=512), nullable=False),
        sa.Column("snapshot_id", sa.String(length=128), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["core.run.id"], name=op.f("fk_snapshot_run_id_run")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_snapshot")),
        sa.UniqueConstraint("repo", "snapshot_id", name=op.f("uq_snapshot_repo_snapshot_id")),
        schema="lineage",
    )
    op.create_index(
        op.f("ix_snapshot_run_id"), "snapshot", ["run_id"], unique=False, schema="lineage"
    )
    op.create_table(
        "persistence_estimate",
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_version_id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=True),
        sa.Column("pi_on", sa.Float(), nullable=False),
        sa.Column("pi_on_lo", sa.Float(), nullable=True),
        sa.Column("pi_on_hi", sa.Float(), nullable=True),
        sa.Column("n_looks", sa.Integer(), nullable=False),
        sa.Column("n_valid", sa.Integer(), nullable=False),
        sa.Column(
            "params", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("n_valid <= n_looks", name=op.f("ck_persistence_estimate_looks")),
        sa.CheckConstraint(
            "period_start < period_end", name=op.f("ck_persistence_estimate_period")
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["lineage.model_version.id"],
            name=op.f("fk_persistence_estimate_model_version_id_model_version"),
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["core.run.id"], name=op.f("fk_persistence_estimate_run_id_run")
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["ref.source.id"],
            name=op.f("fk_persistence_estimate_source_id_source"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_persistence_estimate")),
        sa.UniqueConstraint(
            "source_id",
            "period_start",
            "period_end",
            "model_version_id",
            name=op.f("uq_persistence_estimate_source_id_period_start_period_end_model_version_id"),
        ),
        schema="monitor",
    )
    op.create_index(
        op.f("ix_persistence_estimate_source_id"),
        "persistence_estimate",
        ["source_id"],
        unique=False,
        schema="monitor",
    )
    op.add_column("run", sa.Column("parent_id", sa.BigInteger(), nullable=True), schema="core")
    op.add_column("run", sa.Column("recipe_id", sa.BigInteger(), nullable=True), schema="core")
    op.create_index(op.f("ix_run_parent_id"), "run", ["parent_id"], unique=False, schema="core")
    op.create_index(op.f("ix_run_recipe_id"), "run", ["recipe_id"], unique=False, schema="core")
    op.create_foreign_key(
        op.f("fk_run_recipe_id_recipe"),
        "run",
        "recipe",
        ["recipe_id"],
        ["id"],
        source_schema="core",
        referent_schema="lineage",
    )
    op.create_foreign_key(
        op.f("fk_run_parent_id_run"),
        "run",
        "run",
        ["parent_id"],
        ["id"],
        source_schema="core",
        referent_schema="core",
        ondelete="RESTRICT",
    )
    op.add_column(
        "location",
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        schema="monitor",
    )
    op.add_column(
        "observation", sa.Column("invalid_reason", sa.Text(), nullable=True), schema="monitor"
    )
    op.add_column(
        "observation",
        sa.Column("conditions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        schema="monitor",
    )
    op.add_column(
        "source", sa.Column("discovery_detection_id", sa.BigInteger(), nullable=True), schema="ref"
    )
    op.create_foreign_key(
        op.f("fk_source_discovery_detection_id_detection"),
        "source",
        "detection",
        ["discovery_detection_id"],
        ["id"],
        source_schema="ref",
        referent_schema="review",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_source_discovery_detection_id_detection"),
        "source",
        schema="ref",
        type_="foreignkey",
    )
    op.drop_column("source", "discovery_detection_id", schema="ref")
    op.drop_column("observation", "conditions", schema="monitor")
    op.drop_column("observation", "invalid_reason", schema="monitor")
    op.drop_column("location", "params", schema="monitor")
    op.drop_constraint(op.f("fk_run_parent_id_run"), "run", schema="core", type_="foreignkey")
    op.drop_constraint(op.f("fk_run_recipe_id_recipe"), "run", schema="core", type_="foreignkey")
    op.drop_index(op.f("ix_run_recipe_id"), table_name="run", schema="core")
    op.drop_index(op.f("ix_run_parent_id"), table_name="run", schema="core")
    op.drop_column("run", "recipe_id", schema="core")
    op.drop_column("run", "parent_id", schema="core")
    op.drop_index(
        op.f("ix_persistence_estimate_source_id"),
        table_name="persistence_estimate",
        schema="monitor",
    )
    op.drop_table("persistence_estimate", schema="monitor")
    op.drop_index(op.f("ix_snapshot_run_id"), table_name="snapshot", schema="lineage")
    op.drop_table("snapshot", schema="lineage")
    op.drop_index(op.f("ix_run_io_run_id"), table_name="run_io", schema="lineage")
    op.drop_index(op.f("ix_run_io_product_id"), table_name="run_io", schema="lineage")
    op.drop_table("run_io", schema="lineage")
    op.drop_index(op.f("ix_recipe_model_version_id"), table_name="recipe", schema="lineage")
    op.drop_table("recipe", schema="lineage")
    op.drop_table("model_tag", schema="lineage")
    op.drop_table("product", schema="lineage")
    op.drop_index(op.f("ix_model_version_kind"), table_name="model_version", schema="lineage")
    op.drop_table("model_version", schema="lineage")
    op.execute("DROP SCHEMA IF EXISTS lineage")
