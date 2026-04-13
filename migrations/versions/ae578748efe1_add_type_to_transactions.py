"""add_type_to_transactions

Revision ID: ae578748efe1
Revises: e70dca5d70d8
Create Date: 2026-04-13 06:29:29.668649

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ae578748efe1'
down_revision: Union[str, Sequence[str], None] = 'e70dca5d70d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'transactions',
        sa.Column('type', sa.String(20), nullable=False, server_default='TRADE'),
    )
    op.create_index('ix_transactions_type', 'transactions', ['type'])


def downgrade() -> None:
    op.drop_index('ix_transactions_type', 'transactions')
    op.drop_column('transactions', 'type')
