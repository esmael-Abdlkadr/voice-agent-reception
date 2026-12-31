"""remember callers, and keep a short summary of each call

Revision ID: e7a90c4b1d38
Revises: d52e8b3f6c21
Create Date: 2026-12-31 15:00:00+00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e7a90c4b1d38"
down_revision: Union[str, None] = "d52e8b3f6c21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "callers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("notes", sa.JSON(), nullable=False),
        sa.Column("last_summary", sa.Text(), nullable=False),
        sa.Column("call_count", sa.Integer(), nullable=False),
        sa.Column("last_call_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "key", name="uq_callers_workspace_key"),
    )
    op.add_column("calls", sa.Column("caller_name", sa.String(255), nullable=True))
    op.add_column("calls", sa.Column("summary", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("calls", "summary")
    op.drop_column("calls", "caller_name")
    op.drop_table("callers")
