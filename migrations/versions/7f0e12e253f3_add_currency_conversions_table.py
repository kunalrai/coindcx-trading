"""add_currency_conversions_table

Revision ID: 7f0e12e253f3
Revises: ae578748efe1
Create Date: 2026-04-13 06:46:41.244721

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7f0e12e253f3'
down_revision: Union[str, Sequence[str], None] = 'ae578748efe1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'currency_conversions',
        sa.Column('id',            sa.Integer,                  primary_key=True),
        sa.Column('from_currency', sa.String(20),               nullable=False),
        sa.Column('to_currency',   sa.String(20),               nullable=False),
        sa.Column('rate',          sa.Numeric(30, 10),          nullable=False),
        sa.Column('captured_at',   sa.DateTime(timezone=True),  nullable=False),
        sa.UniqueConstraint('from_currency', 'to_currency', 'captured_at',
                            name='uq_conversion_pair_time'),
    )
    op.create_index('ix_currency_conversions_captured_at', 'currency_conversions', ['captured_at'])
    op.create_index('ix_currency_conversions_pair',        'currency_conversions', ['from_currency', 'to_currency'])


def downgrade() -> None:
    op.drop_index('ix_currency_conversions_pair',        'currency_conversions')
    op.drop_index('ix_currency_conversions_captured_at', 'currency_conversions')
    op.drop_table('currency_conversions')
