"""demo mode, pgvector chunks and stored live events

Revision ID: a41c7d2e9f10
Revises: 9154ce66582e
Create Date: 2026-12-31 12:00:00+00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "a41c7d2e9f10"
down_revision: Union[str, None] = "9154ce66582e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column(
        "users", sa.Column("is_guest", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.execute(
        "UPDATE agents SET llm_model = 'openai/gpt-oss-120b' WHERE llm_model LIKE 'llama-%'"
    )
    op.drop_column("knowledge_docs", "qdrant_collection")
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "doc_id",
            sa.Integer(),
            sa.ForeignKey("knowledge_docs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("chunk_idx", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(768), nullable=False),
    )
    op.create_table(
        "live_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("owner_user_id", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "usage_counters",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("usage_counters")
    op.drop_table("live_events")
    op.drop_table("knowledge_chunks")
    op.add_column(
        "knowledge_docs",
        sa.Column("qdrant_collection", sa.String(128), nullable=False, server_default=""),
    )
    op.drop_column("users", "is_guest")
