"""add_settings_table

Revision ID: e70dca5d70d8
Revises: c2d4f6a8b0e1
Create Date: 2026-04-12 22:54:41.789601

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e70dca5d70d8'
down_revision: Union[str, Sequence[str], None] = 'c2d4f6a8b0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'settings',
        sa.Column('key',        sa.String(64),  primary_key=True),
        sa.Column('value',      sa.Text,        nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table('settings')
