"""Add village/tehsil/district birth fields and calculation invalidation columns."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7a3c9b1d402"
down_revision: str | None = "d4f2a8c1e905"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for tbl in ("customers", "customer_birth_profiles"):
        op.add_column(tbl, sa.Column("village", sa.String(length=120), nullable=True))
        op.add_column(tbl, sa.Column("tehsil", sa.String(length=120), nullable=True))
        op.add_column(tbl, sa.Column("district", sa.String(length=120), nullable=True))

    for tbl in ("calculation_runs", "life_analysis_runs"):
        op.add_column(
            tbl,
            sa.Column("is_invalidated", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
        op.add_column(tbl, sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True))
        op.add_column(tbl, sa.Column("invalidated_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    for tbl in ("life_analysis_runs", "calculation_runs"):
        op.drop_column(tbl, "invalidated_reason")
        op.drop_column(tbl, "invalidated_at")
        op.drop_column(tbl, "is_invalidated")

    for tbl in ("customer_birth_profiles", "customers"):
        op.drop_column(tbl, "district")
        op.drop_column(tbl, "tehsil")
        op.drop_column(tbl, "village")
