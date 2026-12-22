"""Alerts about a source, not only about a plume (#102).

``notify.alert`` gains the ``rule`` that raised it. A plume's alerts keep their
``detection_id``; an overdue source's, or a broken target's, name the ``source_id``, the last
valid look they count from (``since``) and the number that crossed the rule (``value``).
Downgrading deletes the alerts about sources, which the older schema cannot hold.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "alert",
        sa.Column("rule", sa.String(length=16), server_default="detection", nullable=False),
        schema="notify",
    )
    op.add_column("alert", sa.Column("source_id", sa.BigInteger(), nullable=True), schema="notify")
    op.add_column(
        "alert", sa.Column("since", sa.DateTime(timezone=True), nullable=True), schema="notify"
    )
    op.add_column("alert", sa.Column("value", sa.Float(), nullable=True), schema="notify")
    op.alter_column("alert", "detection_id", nullable=True, schema="notify")
    op.create_index(op.f("ix_alert_source_id"), "alert", ["source_id"], schema="notify")
    op.create_unique_constraint(
        op.f("uq_alert_watch_id_source_id_rule_since"),
        "alert",
        ["watch_id", "source_id", "rule", "since"],
        schema="notify",
    )
    op.create_foreign_key(
        op.f("fk_alert_source_id_source"),
        "alert",
        "source",
        ["source_id"],
        ["id"],
        source_schema="notify",
        referent_schema="ref",
    )
    op.create_check_constraint(
        op.f("ck_alert_rule"),
        "alert",
        "rule IN ('detection', 'overdue', 'target')",
        schema="notify",
    )
    op.create_check_constraint(
        op.f("ck_alert_about"),
        "alert",
        "CASE WHEN rule = 'detection' THEN detection_id IS NOT NULL"
        " ELSE source_id IS NOT NULL AND since IS NOT NULL AND value IS NOT NULL END",
        schema="notify",
    )


def downgrade() -> None:
    op.execute("DELETE FROM notify.alert WHERE rule <> 'detection'")
    op.drop_constraint(op.f("ck_alert_about"), "alert", schema="notify", type_="check")
    op.drop_constraint(op.f("ck_alert_rule"), "alert", schema="notify", type_="check")
    op.drop_constraint(
        op.f("fk_alert_source_id_source"), "alert", schema="notify", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("uq_alert_watch_id_source_id_rule_since"), "alert", schema="notify", type_="unique"
    )
    op.drop_index(op.f("ix_alert_source_id"), table_name="alert", schema="notify")
    op.alter_column("alert", "detection_id", nullable=False, schema="notify")
    op.drop_column("alert", "value", schema="notify")
    op.drop_column("alert", "since", schema="notify")
    op.drop_column("alert", "source_id", schema="notify")
    op.drop_column("alert", "rule", schema="notify")
