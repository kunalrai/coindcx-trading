"""add_limit_orders_table

Revision ID: a1b2c3d4e5f6
Revises: f3a1b9c2d4e5
Create Date: 2026-04-13

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'f3a1b9c2d4e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'limit_orders',
        sa.Column('id',                  sa.Integer,                 primary_key=True),
        # CoinDCX position_id — unique per trading pair
        sa.Column('position_id',         sa.String(64),              nullable=False),
        sa.Column('pair',                sa.String(32),              nullable=False),
        sa.Column('side',                sa.String(8),               nullable=False),  # BUY / SELL
        sa.Column('size',                sa.Numeric(20, 8),          nullable=False, server_default='0'),
        sa.Column('leverage',            sa.Numeric(10, 2),          nullable=False, server_default='1'),
        sa.Column('margin_type',         sa.String(16),              nullable=False, server_default='isolated'),
        sa.Column('locked_order_margin', sa.Numeric(20, 8),          nullable=False, server_default='0'),
        sa.Column('margin_currency',     sa.String(16),              nullable=False, server_default='USDT'),
        # OPEN → FILLED or CANCELLED when it disappears from the API
        sa.Column('status',              sa.String(16),              nullable=False, server_default='OPEN'),
        sa.Column('api_updated_at',      sa.BigInteger,              nullable=True),
        sa.Column('first_seen_at',       sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_seen_at',        sa.DateTime(timezone=True), nullable=False),
        sa.Column('closed_at',           sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_limit_orders_pair',   'limit_orders', ['pair'])
    op.create_index('ix_limit_orders_status', 'limit_orders', ['status'])
    # Unique: one open order per pair+side at a time
    op.create_unique_constraint(
        'uq_limit_orders_position_side',
        'limit_orders', ['position_id', 'side']
    )


def downgrade() -> None:
    op.drop_table('limit_orders')
