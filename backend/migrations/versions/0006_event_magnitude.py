"""add magnitude to intel_events for earth observer (public USGS feed)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-07
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("intel_events", sa.Column("magnitude", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("intel_events") as batch:
        batch.drop_column("magnitude")
