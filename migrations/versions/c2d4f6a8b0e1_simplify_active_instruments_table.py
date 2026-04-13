"""simplify_active_instruments_table

Revision ID: c2d4f6a8b0e1
Revises: b1c3e5f7a9d2
Create Date: 2026-04-12 23:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c2d4f6a8b0e1'
down_revision: Union[str, Sequence[str], None] = 'b1c3e5f7a9d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the over-engineered version and replace with a lean table.
    # The API returns only pair strings; no instrument detail fields.
    op.drop_table('active_instruments')

    op.create_table(
        'active_instruments',
        sa.Column('id',              sa.Integer,                 primary_key=True),
        sa.Column('pair',            sa.String(30),              nullable=False, unique=True),
        sa.Column('margin_currency', sa.String(10),              nullable=False, server_default='USDT'),
        sa.Column('synced_at',       sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_active_instruments_margin', 'active_instruments', ['margin_currency'])


def downgrade() -> None:
    op.drop_table('active_instruments')

    op.create_table(
        'active_instruments',
        sa.Column('id',               sa.Integer,        primary_key=True),
        sa.Column('pair',             sa.String(30),     nullable=False, unique=True),
        sa.Column('contract_type',    sa.String(20)),
        sa.Column('status',           sa.String(20)),
        sa.Column('underlying_asset', sa.String(20)),
        sa.Column('quote_currency',   sa.String(10)),
        sa.Column('margin_currency',  sa.String(10)),
        sa.Column('tick_size',        sa.Numeric(20, 8)),
        sa.Column('step_size',        sa.Numeric(20, 8)),
        sa.Column('min_quantity',     sa.Numeric(20, 8)),
        sa.Column('max_quantity',     sa.Numeric(20, 8)),
        sa.Column('min_notional',     sa.Numeric(20, 8)),
        sa.Column('max_leverage',     sa.Numeric(8, 2)),
        sa.Column('default_leverage', sa.Numeric(8, 2)),
        sa.Column('maker_fee',        sa.Numeric(12, 8)),
        sa.Column('taker_fee',        sa.Numeric(12, 8)),
        sa.Column('funding_rate',     sa.Numeric(12, 8)),
        sa.Column('mark_price',       sa.Numeric(20, 8)),
        sa.Column('index_price',      sa.Numeric(20, 8)),
        sa.Column('last_price',       sa.Numeric(20, 8)),
        sa.Column('open_interest',    sa.Numeric(30, 8)),
        sa.Column('expiry_at',        sa.DateTime(timezone=True)),
        sa.Column('synced_at',        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
