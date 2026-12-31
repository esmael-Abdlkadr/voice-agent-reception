"""room types with a number of rooms, and bookings that hold one

Revision ID: d52e8b3f6c21
Revises: a41c7d2e9f10
Create Date: 2026-12-31 14:00:00+00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d52e8b3f6c21"
down_revision: Union[str, None] = "a41c7d2e9f10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "room_types",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("max_guests", sa.Integer(), nullable=False),
        sa.Column("nightly_rate", sa.Integer(), nullable=False),
    )
    op.add_column(
        "reservations",
        sa.Column(
            "room_type_id",
            sa.Integer(),
            sa.ForeignKey("room_types.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_reservations_room_type_dates",
        "reservations",
        ["room_type_id", "check_in", "check_out"],
    )


def downgrade() -> None:
    op.drop_index("ix_reservations_room_type_dates", table_name="reservations")
    op.drop_column("reservations", "room_type_id")
    op.drop_table("room_types")
