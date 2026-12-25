"""Add blockchain_hash, blockchain_block_index, and blockchain_status to optimization_runs.

Revision ID: 0005_opt_run_blockchain_hash
Revises: 0004_bookings_reviews_notif
Create Date: 2026-12-25 20:22:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_opt_run_blockchain_hash"
down_revision: Union[str, Sequence[str], None] = "0004_bookings_reviews_notif"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "optimization_runs",
        sa.Column("blockchain_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "optimization_runs",
        sa.Column("blockchain_block_index", sa.Integer(), nullable=True),
    )
    op.add_column(
        "optimization_runs",
        sa.Column("blockchain_status", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_optimization_runs_blockchain_hash",
        "optimization_runs",
        ["blockchain_hash"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_optimization_runs_blockchain_hash", table_name="optimization_runs")
    op.drop_column("optimization_runs", "blockchain_status")
    op.drop_column("optimization_runs", "blockchain_block_index")
    op.drop_column("optimization_runs", "blockchain_hash")
