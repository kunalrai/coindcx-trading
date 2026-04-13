"""add_active_instruments_table

Revision ID: b1c3e5f7a9d2
Revises: 34424971612d
Create Date: 2026-04-12 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b1c3e5f7a9d2'
down_revision: Union[str, Sequence[str], None] = '34424971612d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # active_instruments
    # From GET /exchange/v1/derivatives/futures/data/active_instruments
    # Filtered by margin_currency_short_name (e.g. USDT).
    # Full refresh on each sync — rows upserted keyed on pair.
    # ------------------------------------------------------------------
    op.create_table(
        'active_instruments',
        sa.Column('id',                         sa.Integer,        primary_key=True),
        sa.Column('pair',                        sa.String(30),     nullable=False, unique=True),  # e.g. B-BTC_USDT
        sa.Column('contract_type',               sa.String(20)),    # perpetual / quarterly / etc.
        sa.Column('status',                      sa.String(20)),    # active / suspended
        sa.Column('underlying_asset',            sa.String(20)),    # base asset, e.g. BTC
        sa.Column('quote_currency',              sa.String(10)),    # e.g. USDT
        sa.Column('margin_currency',             sa.String(10)),    # e.g. USDT
        sa.Column('tick_size',                   sa.Numeric(20, 8)),
        sa.Column('step_size',                   sa.Numeric(20, 8)),  # minimum order quantity increment
        sa.Column('min_quantity',                sa.Numeric(20, 8)),
        sa.Column('max_quantity',                sa.Numeric(20, 8)),
        sa.Column('min_notional',                sa.Numeric(20, 8)),
        sa.Column('max_leverage',                sa.Numeric(8, 2)),
        sa.Column('default_leverage',            sa.Numeric(8, 2)),
        sa.Column('maker_fee',                   sa.Numeric(12, 8)),
        sa.Column('taker_fee',                   sa.Numeric(12, 8)),
        sa.Column('funding_rate',                sa.Numeric(12, 8)),
        sa.Column('mark_price',                  sa.Numeric(20, 8)),
        sa.Column('index_price',                 sa.Numeric(20, 8)),
        sa.Column('last_price',                  sa.Numeric(20, 8)),
        sa.Column('open_interest',               sa.Numeric(30, 8)),
        sa.Column('expiry_at',                   sa.DateTime(timezone=True)),  # null for perpetuals
        sa.Column('synced_at',                   sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_active_instruments_underlying', 'active_instruments', ['underlying_asset'])
    op.create_index('ix_active_instruments_margin',     'active_instruments', ['margin_currency'])


def downgrade() -> None:
    op.drop_table('active_instruments')
