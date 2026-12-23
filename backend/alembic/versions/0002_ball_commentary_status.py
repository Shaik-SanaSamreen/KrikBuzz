"""Add commentary status and error tracking to balls.

Revision ID: 0002_ball_commentary_status
Revises: 0001_initial_schema
Create Date: 2026-12-24 01:26:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_ball_commentary_status"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "balls",
        sa.Column(
            "commentary_status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
    )
    op.add_column(
        "balls",
        sa.Column("commentary_error", sa.Text(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_balls_commentary_status_valid"),
        "balls",
        "commentary_status IN ('pending', 'completed', 'failed', 'skipped')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_balls_commentary_status_valid"), "balls", type_="check")
    op.drop_column("balls", "commentary_error")
    op.drop_column("balls", "commentary_status")
