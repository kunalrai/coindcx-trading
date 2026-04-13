"""add_futures_balance_to_portfolio

Revision ID: f3a1b9c2d4e5
Revises: 7f0e12e253f3
Create Date: 2026-04-13

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f3a1b9c2d4e5'
down_revision: Union[str, Sequence[str], None] = '7f0e12e253f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('portfolio', sa.Column(
        'futures_balance', sa.Numeric(20, 8), nullable=False, server_default='0'
    ))
    op.add_column('portfolio', sa.Column(
        'futures_available', sa.Numeric(20, 8), nullable=False, server_default='0'
    ))


def downgrade() -> None:
    op.drop_column('portfolio', 'futures_available')
    op.drop_column('portfolio', 'futures_balance')
