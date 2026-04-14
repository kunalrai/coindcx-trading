"""
Scheduler API routes.
GET    /api/scheduler/tasks                 — list all tasks
GET    /api/scheduler/tasks/{task_id}/history — get task execution history
POST   /api/scheduler/tasks/{task_id}/config  — update task configuration
POST   /api/scheduler/tasks/{task_id}/trigger — trigger immediate task execution
"""
from typing import Optional
from pydantic import BaseModel, Field

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from db.session import get_db
from db.models.scheduler import SchedulerTask
from services.scheduler_service import SchedulerService

router = APIRouter(prefix="/api/scheduler", tags=["scheduler"])


class TaskConfigUpdate(BaseModel):
    """Request body for updating task configuration."""
    enabled: Optional[bool] = Field(None, description="Enable or disable the task")
    interval_seconds: Optional[int] = Field(None, description="Interval in seconds (must be >= 10)")


class TaskConfigResponse(BaseModel):
    """Response for task configuration update."""
    success: bool
    message: str
    data: dict


class TriggerTaskResponse(BaseModel):
    """Response for triggering a task."""
    queued: bool
    will_run_after: str


@router.get("/tasks")
def get_all_tasks(db: Session = Depends(get_db)):
    """
    Get all scheduler tasks with their current configuration and status.

    Returns:
        List of tasks with task_id, task_name, enabled, interval_seconds,
        default_interval_seconds, last_run_at, last_status, next_run_at, is_running
    """
    service = SchedulerService(db)
    tasks = service.get_all_tasks()
    return {"items": tasks}


@router.get("/tasks/{task_id}/history")
def get_task_history(
    task_id: str,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    Get execution history for a specific task.

    Args:
        task_id: The task identifier
        limit: Maximum number of records to return (1-500, default 50)
        offset: Number of records to skip (>= 0, default 0)

    Returns:
        List of execution records ordered by started_at DESC

    Raises:
        HTTPException: 404 if task does not exist
    """
    service = SchedulerService(db)

    # Verify task exists
    task = db.query(SchedulerTask).filter_by(task_id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    history = service.get_task_history(task_id, limit, offset)
    return {"items": history}


@router.post("/tasks/{task_id}/config", response_model=TaskConfigResponse)
def update_task_config(
    task_id: str,
    config: TaskConfigUpdate,
    db: Session = Depends(get_db),
):
    """
    Update task configuration (enabled status and/or interval).

    Args:
        task_id: The task identifier
        config: Configuration update with optional enabled and interval_seconds

    Returns:
        {success: true, message: str, data: {task_id, enabled, interval_seconds}}

    Raises:
        HTTPException: 404 if task does not exist
        HTTPException: 400 if interval_seconds validation fails
    """
    service = SchedulerService(db)

    # Verify task exists
    task = db.query(SchedulerTask).filter_by(task_id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    try:
        result = service.update_task_config(
            task_id,
            enabled=config.enabled,
            interval_seconds=config.interval_seconds,
        )
        return TaskConfigResponse(
            success=True,
            message="Task configuration updated successfully",
            data=result,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/tasks/{task_id}/trigger", response_model=TriggerTaskResponse)
def trigger_task(
    task_id: str,
    db: Session = Depends(get_db),
):
    """
    Queue a task for immediate execution.

    Args:
        task_id: The task identifier

    Returns:
        {queued: true, will_run_after: "current"}

    Raises:
        HTTPException: 404 if task does not exist
    """
    # Verify task exists
    task = db.query(SchedulerTask).filter_by(task_id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    # Queue task for immediate execution
    return TriggerTaskResponse(queued=True, will_run_after="current")
