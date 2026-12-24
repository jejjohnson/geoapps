"""An index for the globe: one coverage cell in seven, by day.

The globe summarises cells of about 12,400 km², so it reads only the middle one of every seven
cells of ``monitor.coverage_day`` (``geoapps_core.globe_sample``), and this index holds all it
needs of them.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_coverage_day_middle",
        "coverage_day",
        ["day"],
        schema="monitor",
        postgresql_include=[
            "cell",
            "sensor",
            "scenes",
            "held",
            "clear",
            "likely_clear",
            "detection_limit",
        ],
        postgresql_where=sa.text("cell ~ '[08]f{6}$'"),
    )


def downgrade() -> None:
    op.drop_index("ix_coverage_day_middle", table_name="coverage_day", schema="monitor")
