"""add pin_sha256 to hosts for Aetheria certificate pinning

Revision ID: a1b2c3d4e5f6
Revises: f3a91c2d7e40
Create Date: 2026-12-29 00:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "f3a91c2d7e40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hosts", sa.Column("pin_sha256", sa.String(length=128), nullable=True))


def downgrade() -> None:
    op.drop_column("hosts", "pin_sha256")
