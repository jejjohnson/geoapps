"""No default event kind: a source names the kind that found it (docs/design/05-repository-layout.md).

ref.source.event_kind defaulted to ch4_plume, a kind's name written into the
schema; the methane kind is now a package of its own, so the default goes and
every insert names its kind (rule 15).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12 12:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("source", "event_kind", server_default=None, schema="ref")


def downgrade() -> None:
    op.alter_column("source", "event_kind", server_default="ch4_plume", schema="ref")
