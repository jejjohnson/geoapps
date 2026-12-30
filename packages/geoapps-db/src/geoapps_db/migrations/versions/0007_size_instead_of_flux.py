"""A size in the kind's own unit, instead of a flux in kg/h.

``notify.watch.min_q_kg_h`` becomes ``min_size`` and ``monitor.event.q_mean_kg_h`` and
``q_sigma_kg_h`` become ``size_mean`` and ``size_sigma``, each in the unit of the row's kind; no
number changes. A minimum now needs a kind to give its unit, so a watch of any kind that had one
becomes a watch of methane plumes, the only kind that minimum ever measured. Downgrading brings
the old names back and leaves such a watch on methane plumes.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RENAMED = (
    ("notify", "watch", "min_q_kg_h", "min_size"),
    ("monitor", "event", "q_mean_kg_h", "size_mean"),
    ("monitor", "event", "q_sigma_kg_h", "size_sigma"),
)


def upgrade() -> None:
    for schema, table, old, new in RENAMED:
        op.alter_column(table, old, new_column_name=new, schema=schema)
    op.execute(
        "UPDATE notify.watch SET kind = 'ch4_plume' WHERE kind IS NULL AND min_size IS NOT NULL"
    )
    op.create_check_constraint(
        op.f("ck_watch_min_size"), "watch", "min_size IS NULL OR kind IS NOT NULL", schema="notify"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_watch_min_size"), "watch", schema="notify", type_="check")
    for schema, table, old, new in RENAMED:
        op.alter_column(table, new, new_column_name=old, schema=schema)
