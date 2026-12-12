"""Jobs run as Prefect flow runs: core.job records the flow run that executes it (docs/design/05-repository-layout.md).

The Postgres queue and its SKIP LOCKED claim retire; core.job stays as the record of
what a person asked for, and Prefect's own run history is pruned.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12 23:30:00.000000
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
        "job", sa.Column("flow_run_id", sa.String(length=64), nullable=True), schema="core"
    )


def downgrade() -> None:
    op.drop_column("job", "flow_run_id", schema="core")
