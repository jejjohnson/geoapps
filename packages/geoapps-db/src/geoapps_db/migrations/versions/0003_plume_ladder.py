"""The plume's ladder: rungs, drafts and retracted labels (#129).

``review.detection`` gains a ``rung`` (candidate, labelled, confirmed, public) beside its
``status``, which keeps saying what review decided the detection is. Existing rows climb to the
rung their status implies: ``predicted`` is a candidate, ``validated`` and ``rejected`` are
labelled (one verdict each, so none is confirmed yet). ``review.label`` gains
``self_confirmed`` and the columns that close a retracted verdict, and ``review.draft`` holds
analysts' unsigned outlines.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_geospatial_table(
        "draft",
        sa.Column("detection_id", sa.BigInteger(), nullable=False),
        sa.Column("analyst", sa.String(length=128), nullable=False),
        sa.Column(
            "geom",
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
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "updated_at",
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
        sa.ForeignKeyConstraint(
            ["detection_id"],
            ["review.detection.id"],
            name=op.f("fk_draft_detection_id_detection"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_draft")),
        sa.UniqueConstraint("detection_id", "analyst", name=op.f("uq_draft_detection_id_analyst")),
        schema="review",
    )
    op.create_index(
        op.f("ix_draft_detection_id"), "draft", ["detection_id"], unique=False, schema="review"
    )
    op.add_column(
        "detection",
        sa.Column("rung", sa.String(length=16), server_default="candidate", nullable=False),
        schema="review",
    )
    # every reviewed row had exactly one verdict, so it is labelled; none is confirmed yet
    op.execute("UPDATE review.detection SET rung = 'labelled' WHERE status <> 'predicted'")
    op.create_check_constraint(
        op.f("ck_detection_rung"),
        "detection",
        "rung IN ('candidate', 'labelled', 'confirmed', 'public')",
        schema="review",
    )
    op.create_index(op.f("ix_detection_rung"), "detection", ["rung"], unique=False, schema="review")
    op.add_column(
        "label",
        sa.Column("self_confirmed", sa.Boolean(), server_default="false", nullable=False),
        schema="review",
    )
    op.add_column(
        "label",
        sa.Column("retracted_at", sa.DateTime(timezone=True), nullable=True),
        schema="review",
    )
    op.add_column(
        "label", sa.Column("retracted_by", sa.String(length=128), nullable=True), schema="review"
    )
    op.add_column(
        "label", sa.Column("retraction_reason", sa.Text(), nullable=True), schema="review"
    )


def downgrade() -> None:
    op.drop_column("label", "retraction_reason", schema="review")
    op.drop_column("label", "retracted_by", schema="review")
    op.drop_column("label", "retracted_at", schema="review")
    op.drop_column("label", "self_confirmed", schema="review")
    op.drop_index(op.f("ix_detection_rung"), table_name="detection", schema="review")
    op.drop_constraint(op.f("ck_detection_rung"), "detection", schema="review", type_="check")
    op.drop_column("detection", "rung", schema="review")
    op.drop_index(op.f("ix_draft_detection_id"), table_name="draft", schema="review")
    op.drop_geospatial_table("draft", schema="review")
