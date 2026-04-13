"""add_order_prices_to_limit_orders

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-04-13

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('limit_orders', sa.Column('order_id',          sa.String(64),     nullable=True))
    op.add_column('limit_orders', sa.Column('price',             sa.Numeric(20, 8), nullable=True))
    op.add_column('limit_orders', sa.Column('take_profit_price', sa.Numeric(20, 8), nullable=True))
    op.add_column('limit_orders', sa.Column('stop_loss_price',   sa.Numeric(20, 8), nullable=True))
    op.add_column('limit_orders', sa.Column('total_quantity',    sa.Numeric(20, 8), nullable=True))
    op.add_column('limit_orders', sa.Column('remaining_quantity',sa.Numeric(20, 8), nullable=True))


def downgrade() -> None:
    for col in ('order_id','price','take_profit_price','stop_loss_price','total_quantity','remaining_quantity'):
        op.drop_column('limit_orders', col)
