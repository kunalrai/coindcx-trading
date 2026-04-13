"""
Scheduler models for task management and execution logging.
"""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, ForeignKey, Index
from sqlalchemy.sql import func

from db.models import Base


class SchedulerTask(Base):
    """
    Stores user preferences for scheduled task intervals and configuration.
    Overrides system defaults with custom interval preferences per task.
    """
    __tablename__ = "scheduler_tasks"

    id = Column(Integer, primary_key=True)
    task_id = Column(String(255), unique=True, nullable=False, index=True)
    task_name = Column(String(255), nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    interval_seconds = Column(Integer, nullable=False)
    default_interval_seconds = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)


class SchedulerExecutionLog(Base):
    """
    Audit trail for scheduler task executions.
    Tracks completion status, duration, and error information for each task run.
    """
    __tablename__ = "scheduler_execution_logs"

    id = Column(Integer, primary_key=True)
    task_id = Column(String(255), ForeignKey("scheduler_tasks.task_id"), nullable=False, index=True)
    status = Column(String(50), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    data_summary = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
