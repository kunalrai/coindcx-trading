"""create_initial_schema

Revision ID: a6a0a3f37b02
Revises:
Create Date: 2026-04-12 20:13:50.062769

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a6a0a3f37b02'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    # ------------------------------------------------------------------
    # portfolio
    # Snapshot every 1 min. Derived from summing positions data since
    # CoinDCX has no dedicated futures wallet endpoint.
    # ------------------------------------------------------------------
    op.create_table(
        'portfolio',
        sa.Column('id',                    sa.Integer,                  primary_key=True),
        sa.Column('snapshot_at',           sa.DateTime(timezone=True),  nullable=False),
        # From /users/balances — USDT row
        sa.Column('spot_usdt_balance',     sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('spot_usdt_locked',      sa.Numeric(20, 8),           nullable=False, server_default='0'),
        # Derived from summing all positions
        sa.Column('total_locked_margin',   sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('total_order_margin',    sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('total_user_margin',     sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('total_futures_margin',  sa.Numeric(20, 8),           nullable=False, server_default='0'),
        # Count of positions with active_pos != 0
        sa.Column('active_positions_count',sa.Integer,                  nullable=False, server_default='0'),
    )
    op.create_index('ix_portfolio_snapshot_at', 'portfolio', ['snapshot_at'])

    # ------------------------------------------------------------------
    # positions
    # Direct mapping from /derivatives/futures/positions response.
    # One row per pair, upserted on each sync (keyed on position_id).
    # ------------------------------------------------------------------
    op.create_table(
        'positions',
        sa.Column('id',                    sa.Integer,                  primary_key=True),
        sa.Column('position_id',           sa.String(64),               nullable=False, unique=True),  # API "id" field
        sa.Column('pair',                  sa.String(30),               nullable=False),               # e.g. B-ETH_USDT
        sa.Column('active_pos',            sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('inactive_pos_buy',      sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('inactive_pos_sell',     sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('avg_price',             sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('liquidation_price',     sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('locked_margin',         sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('locked_user_margin',    sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('locked_order_margin',   sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('maintenance_margin',    sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('mark_price',            sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('leverage',              sa.Numeric(8, 2),            nullable=False, server_default='1'),
        sa.Column('margin_type',           sa.String(10),               nullable=False, server_default='isolated'),
        sa.Column('take_profit_trigger',   sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('stop_loss_trigger',     sa.Numeric(20, 8),           nullable=False, server_default='0'),
        sa.Column('margin_currency',       sa.String(10),               nullable=False, server_default='USDT'),
        sa.Column('api_updated_at',        sa.BigInteger),               # epoch ms from API "updated_at"
        sa.Column('synced_at',             sa.DateTime(timezone=True),  nullable=False),
    )
    op.create_index('ix_positions_pair',      'positions', ['pair'])
    op.create_index('ix_positions_active',    'positions', ['active_pos'])
    op.create_index('ix_positions_synced_at', 'positions', ['synced_at'])

    # ------------------------------------------------------------------
    # transactions
    # From /derivatives/futures/trades. fill_id is the unique trade key.
    # ------------------------------------------------------------------
    op.create_table(
        'transactions',
        sa.Column('id',                       sa.Integer,                 primary_key=True),
        sa.Column('fill_id',                  sa.String(64),              nullable=False, unique=True),
        sa.Column('order_id',                 sa.String(64),              nullable=False),
        sa.Column('pair',                     sa.String(30),              nullable=False),
        sa.Column('side',                     sa.String(10),              nullable=False),  # buy / sell
        sa.Column('price',                    sa.Numeric(20, 8),          nullable=False),
        sa.Column('quantity',                 sa.Numeric(20, 8),          nullable=False),
        sa.Column('fee_amount',               sa.Numeric(20, 8),          nullable=False, server_default='0'),
        sa.Column('is_maker',                 sa.Boolean,                 nullable=False, server_default='false'),
        sa.Column('settlement_price',         sa.Numeric(20, 8),          nullable=False, server_default='1'),
        sa.Column('margin_currency',          sa.String(10),              nullable=False, server_default='USDT'),
        sa.Column('executed_at',              sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_transactions_pair',        'transactions', ['pair'])
    op.create_index('ix_transactions_order_id',    'transactions', ['order_id'])
    op.create_index('ix_transactions_executed_at', 'transactions', ['executed_at'])

    # ------------------------------------------------------------------
    # ohlcv
    # Candlestick data per pair + interval. Unique on pair+interval+open_time.
    # ------------------------------------------------------------------
    op.create_table(
        'ohlcv',
        sa.Column('id',        sa.Integer,                 primary_key=True),
        sa.Column('pair',      sa.String(30),              nullable=False),
        sa.Column('interval',  sa.String(5),               nullable=False),  # 1m 5m 15m 1h 4h 1d
        sa.Column('open_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('open',      sa.Numeric(20, 8),          nullable=False),
        sa.Column('high',      sa.Numeric(20, 8),          nullable=False),
        sa.Column('low',       sa.Numeric(20, 8),          nullable=False),
        sa.Column('close',     sa.Numeric(20, 8),          nullable=False),
        sa.Column('volume',    sa.Numeric(30, 8),          nullable=False),
        sa.UniqueConstraint('pair', 'interval', 'open_time', name='uq_ohlcv_pair_interval_time'),
    )
    op.create_index('ix_ohlcv_pair_interval', 'ohlcv', ['pair', 'interval'])

    # ------------------------------------------------------------------
    # watchlist
    # Pairs the user wants to track.
    # ------------------------------------------------------------------
    op.create_table(
        'watchlist',
        sa.Column('id',       sa.Integer,                 primary_key=True),
        sa.Column('pair',     sa.String(30),              nullable=False, unique=True),
        sa.Column('active',   sa.Boolean,                 nullable=False, server_default='true'),
        sa.Column('added_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # ------------------------------------------------------------------
    # funding_rates
    # Captured per pair each sync cycle.
    # ------------------------------------------------------------------
    op.create_table(
        'funding_rates',
        sa.Column('id',          sa.Integer,                 primary_key=True),
        sa.Column('pair',        sa.String(30),              nullable=False),
        sa.Column('rate',        sa.Numeric(12, 8),          nullable=False),
        sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('pair', 'captured_at', name='uq_funding_pair_time'),
    )
    op.create_index('ix_funding_rates_pair', 'funding_rates', ['pair'])

    # ------------------------------------------------------------------
    # alerts
    # User-defined price / margin alerts.
    # ------------------------------------------------------------------
    op.create_table(
        'alerts',
        sa.Column('id',           sa.Integer,                 primary_key=True),
        sa.Column('pair',         sa.String(30),              nullable=False),
        sa.Column('alert_type',   sa.String(20),              nullable=False),  # PRICE / MARGIN
        sa.Column('condition',    sa.String(10),              nullable=False),  # ABOVE / BELOW
        sa.Column('value',        sa.Numeric(20, 8),          nullable=False),
        sa.Column('triggered',    sa.Boolean,                 nullable=False, server_default='false'),
        sa.Column('created_at',   sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('triggered_at', sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table('alerts')
    op.drop_table('funding_rates')
    op.drop_table('watchlist')
    op.drop_table('ohlcv')
    op.drop_table('transactions')
    op.drop_table('positions')
    op.drop_table('portfolio')
