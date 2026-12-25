"""MFA recovery codes (hashed, single use)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-07
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mfa_recovery_codes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_mfa_recovery_username", "mfa_recovery_codes", ["username"])


def downgrade() -> None:
    op.drop_index("ix_mfa_recovery_username", table_name="mfa_recovery_codes")
    op.drop_table("mfa_recovery_codes")
