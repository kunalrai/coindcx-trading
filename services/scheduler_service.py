"""SchedulerService for managing scheduled tasks and their execution logs."""
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from db.models.scheduler import SchedulerTask, SchedulerExecutionLog


class SchedulerService:
    """Service for managing scheduler tasks and execution history."""

    def __init__(self, db: Session):
        """Initialize SchedulerService with database session."""
        self.db = db

    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """
        Get all scheduler tasks with their configuration and execution status.

        Returns:
            List of task dicts with:
            - task_id, task_name, enabled, interval_seconds, default_interval_seconds
            - last_run_at (ISO string or None), last_status, next_run_at (ISO string)
            - is_running (False for now)
        """
        tasks = self.db.query(SchedulerTask).all()
        result = []

        for task in tasks:
            # Get last execution
            last_execution = (
                self.db.query(SchedulerExecutionLog)
                .filter_by(task_id=task.task_id)
                .order_by(SchedulerExecutionLog.started_at.desc())
                .first()
            )

            # Calculate next_run_at
            if last_execution and last_execution.started_at:
                next_run_at = last_execution.started_at + timedelta(
                    seconds=task.interval_seconds
                )
            else:
                # If no execution history, next run is now
                next_run_at = datetime.now(timezone.utc)

            task_dict = {
                "task_id": task.task_id,
                "task_name": task.task_name,
                "enabled": task.enabled,
                "interval_seconds": task.interval_seconds,
                "default_interval_seconds": task.default_interval_seconds,
                "last_run_at": last_execution.started_at.isoformat() if last_execution else None,
                "last_status": last_execution.status if last_execution else None,
                "next_run_at": next_run_at.isoformat(),
                "is_running": False,
            }
            result.append(task_dict)

        return result

    def get_task_history(
        self, task_id: str, limit: int = 50, offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Get execution history for a specific task.

        Args:
            task_id: The task identifier
            limit: Maximum number of records to return (default 50)
            offset: Number of records to skip (default 0)

        Returns:
            List of execution dicts ordered by started_at DESC
        """
        executions = (
            self.db.query(SchedulerExecutionLog)
            .filter_by(task_id=task_id)
            .order_by(SchedulerExecutionLog.started_at.desc())
            .limit(limit)
            .offset(offset)
            .all()
        )

        result = []
        for execution in executions:
            exec_dict = {
                "id": execution.id,
                "status": execution.status,
                "started_at": execution.started_at.isoformat(),
                "completed_at": execution.completed_at.isoformat()
                if execution.completed_at
                else None,
                "duration_ms": execution.duration_ms,
                "data_summary": execution.data_summary,
                "error_message": execution.error_message,
            }
            result.append(exec_dict)

        return result

    def update_task_config(
        self,
        task_id: str,
        enabled: Optional[bool] = None,
        interval_seconds: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Update task configuration.

        Args:
            task_id: The task identifier
            enabled: Whether the task is enabled
            interval_seconds: Interval in seconds (must be >= 10)

        Returns:
            Dict with task_id, enabled, interval_seconds

        Raises:
            ValueError: If interval_seconds is less than 10
        """
        if interval_seconds is not None and interval_seconds < 10:
            raise ValueError("interval_seconds must be at least 10")

        task = self.db.query(SchedulerTask).filter_by(task_id=task_id).first()

        if enabled is not None:
            task.enabled = enabled

        if interval_seconds is not None:
            task.interval_seconds = interval_seconds

        self.db.commit()

        return {
            "task_id": task.task_id,
            "enabled": task.enabled,
            "interval_seconds": task.interval_seconds,
        }

    def log_execution(
        self,
        task_id: str,
        status: str,
        started_at: datetime,
        completed_at: Optional[datetime] = None,
        duration_ms: Optional[int] = None,
        data_summary: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Log a task execution.

        Args:
            task_id: The task identifier
            status: Execution status (e.g., 'success', 'failed')
            started_at: When the execution started
            completed_at: When the execution completed (optional)
            duration_ms: Execution duration in milliseconds (optional)
            data_summary: Summary of data processed (optional)
            error_message: Error message if failed (optional)

        Returns:
            Dict with execution details in ISO format
        """
        execution = SchedulerExecutionLog(
            task_id=task_id,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            data_summary=data_summary,
            error_message=error_message,
        )
        self.db.add(execution)
        self.db.commit()

        return {
            "id": execution.id,
            "task_id": execution.task_id,
            "status": execution.status,
            "started_at": execution.started_at.isoformat(),
            "completed_at": execution.completed_at.isoformat()
            if execution.completed_at
            else None,
            "duration_ms": execution.duration_ms,
            "data_summary": execution.data_summary,
            "error_message": execution.error_message,
        }

    def init_default_tasks(self) -> None:
        """
        Initialize default tasks if they don't already exist in the database.

        Creates the following tasks:
        - sync_active_instruments: 3600s
        - sync_positions: 30s
        - sync_limit_orders: 30s
        - sync_trades: 300s
        - sync_wallet_transactions: 900s
        - run_signal_check: 3600s
        - save_portfolio_snapshot: 300s
        """
        default_tasks = [
            ("sync_active_instruments", "Sync Active Instruments", 3600),
            ("sync_positions", "Sync Positions", 30),
            ("sync_limit_orders", "Sync Limit Orders", 30),
            ("sync_trades", "Sync Trades", 300),
            ("sync_wallet_transactions", "Sync Wallet Transactions", 900),
            ("run_signal_check", "Run Signal Check", 3600),
            ("save_portfolio_snapshot", "Save Portfolio Snapshot", 300),
        ]

        for task_id, task_name, interval_seconds in default_tasks:
            existing = self.db.query(SchedulerTask).filter_by(
                task_id=task_id
            ).first()

            if not existing:
                task = SchedulerTask(
                    task_id=task_id,
                    task_name=task_name,
                    enabled=True,
                    interval_seconds=interval_seconds,
                    default_interval_seconds=interval_seconds,
                )
                self.db.add(task)

        self.db.commit()
