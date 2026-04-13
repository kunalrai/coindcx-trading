"""add_user_info_table

Revision ID: 34424971612d
Revises: a6a0a3f37b02
Create Date: 2026-04-12 22:14:22.738325

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '34424971612d'
down_revision: Union[str, Sequence[str], None] = 'a6a0a3f37b02'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Stores the response from POST /exchange/v1/users/info
    # Only one active row — upserted on each sync keyed on coindcx_id
    op.create_table(
        'user_info',
        sa.Column('id',            sa.Integer,                 primary_key=True),
        sa.Column('coindcx_id',    sa.String(64),              nullable=False, unique=True),
        sa.Column('first_name',    sa.String(100)),
        sa.Column('last_name',     sa.String(100)),
        sa.Column('email',         sa.String(200)),
        sa.Column('mobile_number', sa.String(20)),
        sa.Column('synced_at',     sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table('user_info')
