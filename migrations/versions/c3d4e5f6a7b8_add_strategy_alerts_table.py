"""add_strategy_alerts_table

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-04-13

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'strategy_alerts',
        sa.Column('id',           sa.Integer,                 primary_key=True),
        sa.Column('pair',         sa.String(32),              nullable=False),
        sa.Column('signal',       sa.String(32),              nullable=False),  # EMA_PULLBACK_LONG
        sa.Column('timeframe',    sa.String(8),               nullable=False),  # 1h
        sa.Column('price',        sa.Numeric(20, 8),          nullable=False),
        sa.Column('ema9_1h',      sa.Numeric(20, 8),          nullable=False),
        sa.Column('ema15_1h',     sa.Numeric(20, 8),          nullable=False),
        sa.Column('volume_ratio', sa.Numeric(10, 4),          nullable=False),
        sa.Column('fired_at',     sa.DateTime(timezone=True), nullable=False),
        sa.Column('notified',     sa.Boolean,                 nullable=False, server_default='false'),
    )
    op.create_index('ix_strategy_alerts_fired_at', 'strategy_alerts', ['fired_at'])
    op.create_index('ix_strategy_alerts_pair',     'strategy_alerts', ['pair'])


def downgrade() -> None:
    op.drop_table('strategy_alerts')
