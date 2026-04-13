"""add scheduler tables

Revision ID: 5a635f2ae831
Revises: c3d4e5f6a7b8
Create Date: 2026-04-13 23:18:45.963134

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5a635f2ae831'
down_revision: Union[str, Sequence[str], None] = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create scheduler_tasks table
    op.create_table(
        'scheduler_tasks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('task_id', sa.String(255), nullable=False),
        sa.Column('task_name', sa.String(255), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('interval_seconds', sa.Integer(), nullable=False),
        sa.Column('default_interval_seconds', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('task_id')
    )
    op.create_index('ix_scheduler_tasks_task_id', 'scheduler_tasks', ['task_id'])

    # Create scheduler_execution_log table
    op.create_table(
        'scheduler_execution_log',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('task_id', sa.String(255), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime()),
        sa.Column('duration_ms', sa.Integer()),
        sa.Column('data_summary', sa.Text()),
        sa.Column('error_message', sa.Text()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['task_id'], ['scheduler_tasks.task_id']),
    )
    op.create_index('ix_scheduler_execution_log_task_id', 'scheduler_execution_log', ['task_id'])
    op.create_index('ix_scheduler_execution_log_started_at', 'scheduler_execution_log', ['started_at'])


def downgrade() -> None:
    op.drop_index('ix_scheduler_execution_log_started_at', 'scheduler_execution_log')
    op.drop_index('ix_scheduler_execution_log_task_id', 'scheduler_execution_log')
    op.drop_table('scheduler_execution_log')
    op.drop_index('ix_scheduler_tasks_task_id', 'scheduler_tasks')
    op.drop_table('scheduler_tasks')
