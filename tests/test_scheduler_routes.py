"""Integration tests for Scheduler API routes."""
import pytest
import tempfile
import os
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import NullPool
from fastapi import FastAPI
from fastapi.testclient import TestClient

from db.models import Base
from db.models.scheduler import SchedulerTask, SchedulerExecutionLog
from db.session import get_db
from api.routes.scheduler import router as scheduler_router


@pytest.fixture(scope="function")
def test_db():
    """Create a file-based SQLite database for testing."""
    # Create a temporary file for SQLite database
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)

    # Create engine with NullPool to avoid threading issues
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        poolclass=NullPool,
    )

    # Enable foreign keys for SQLite
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = SessionLocal()
    yield session
    session.close()
    engine.dispose()

    # Clean up
    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture(scope="function")
def test_client(test_db):
    """Create a TestClient with dependency override for get_db."""
    def override_get_db():
        # Return the same session for all calls within a request
        return test_db

    # Create a minimal test app with just the scheduler router
    test_app = FastAPI()
    test_app.dependency_overrides[get_db] = override_get_db
    test_app.include_router(scheduler_router)

    client = TestClient(test_app)
    yield client
    test_app.dependency_overrides.clear()


@pytest.fixture
def sample_task(test_db):
    """Create a sample task in test database."""
    task = SchedulerTask(
        task_id="test_sync_positions",
        task_name="Sync Positions",
        enabled=True,
        interval_seconds=30,
        default_interval_seconds=30,
    )
    test_db.add(task)
    test_db.commit()
    return task


@pytest.fixture
def task_with_history(test_db, sample_task):
    """Create a task with execution history."""
    # Add execution logs
    now = datetime.now(timezone.utc)
    for i in range(3):
        started_at = now - timedelta(minutes=i*10)
        completed_at = started_at + timedelta(seconds=5)
        execution = SchedulerExecutionLog(
            task_id=sample_task.task_id,
            status="success",
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=5000,
            data_summary=f"Synced {i+1} positions",
        )
        test_db.add(execution)
    test_db.commit()
    return sample_task


class TestGetAllTasks:
    """Tests for GET /api/scheduler/tasks endpoint."""

    def test_get_all_tasks_empty(self, test_client):
        """Test get_all_tasks returns empty list when no tasks exist."""
        response = test_client.get("/api/scheduler/tasks")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert data["items"] == []

    def test_get_all_tasks_with_data(self, test_client, sample_task):
        """Test get_all_tasks returns task data with correct structure."""
        response = test_client.get("/api/scheduler/tasks")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) == 1

        task = data["items"][0]
        assert task["task_id"] == "test_sync_positions"
        assert task["task_name"] == "Sync Positions"
        assert task["enabled"] is True
        assert task["interval_seconds"] == 30
        assert task["default_interval_seconds"] == 30
        assert task["is_running"] is False
        assert "next_run_at" in task

    def test_get_all_tasks_multiple(self, test_client, test_db):
        """Test get_all_tasks returns multiple tasks."""
        # Create multiple tasks
        for i in range(3):
            task = SchedulerTask(
                task_id=f"task_{i}",
                task_name=f"Task {i}",
                enabled=True,
                interval_seconds=60 + i*10,
                default_interval_seconds=60 + i*10,
            )
            test_db.add(task)
        test_db.commit()

        response = test_client.get("/api/scheduler/tasks")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 3


class TestGetTaskHistory:
    """Tests for GET /api/scheduler/tasks/{task_id}/history endpoint."""

    def test_get_task_history_empty(self, test_client, sample_task):
        """Test get_task_history returns empty list when no history exists."""
        response = test_client.get(f"/api/scheduler/tasks/{sample_task.task_id}/history")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert data["items"] == []

    def test_get_task_history_with_data(self, test_client, task_with_history):
        """Test get_task_history returns execution records."""
        response = test_client.get(f"/api/scheduler/tasks/{task_with_history.task_id}/history")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) == 3

        # Verify first record (most recent, which is i=0 with "Synced 1 positions")
        record = data["items"][0]
        assert record["status"] == "success"
        assert record["duration_ms"] == 5000
        assert record["data_summary"] == "Synced 1 positions"
        assert record["error_message"] is None
        assert "started_at" in record
        assert "completed_at" in record

    def test_get_task_history_with_limit(self, test_client, task_with_history):
        """Test get_task_history respects limit parameter."""
        response = test_client.get(
            f"/api/scheduler/tasks/{task_with_history.task_id}/history?limit=2"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2

    def test_get_task_history_with_offset(self, test_client, task_with_history):
        """Test get_task_history respects offset parameter."""
        response = test_client.get(
            f"/api/scheduler/tasks/{task_with_history.task_id}/history?limit=2&offset=1"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2

    def test_get_task_history_task_not_found(self, test_client):
        """Test get_task_history returns 404 for non-existent task."""
        response = test_client.get("/api/scheduler/tasks/nonexistent_task/history")
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_get_task_history_limit_validation(self, test_client, sample_task):
        """Test get_task_history validates limit parameter (1-500)."""
        # Test with limit > 500 (should fail validation)
        response = test_client.get(
            f"/api/scheduler/tasks/{sample_task.task_id}/history?limit=501"
        )
        assert response.status_code == 422  # Validation error

    def test_get_task_history_offset_validation(self, test_client, sample_task):
        """Test get_task_history validates offset parameter (>= 0)."""
        # Test with negative offset (should fail validation)
        response = test_client.get(
            f"/api/scheduler/tasks/{sample_task.task_id}/history?offset=-1"
        )
        assert response.status_code == 422  # Validation error


class TestUpdateTaskConfig:
    """Tests for POST /api/scheduler/tasks/{task_id}/config endpoint."""

    def test_update_task_config_enabled(self, test_client, sample_task):
        """Test updating task enabled status."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/config",
            json={"enabled": False}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "message" in data
        assert data["data"]["task_id"] == sample_task.task_id
        assert data["data"]["enabled"] is False
        assert data["data"]["interval_seconds"] == 30

    def test_update_task_config_interval(self, test_client, sample_task):
        """Test updating task interval."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/config",
            json={"interval_seconds": 60}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["interval_seconds"] == 60

    def test_update_task_config_both(self, test_client, sample_task):
        """Test updating both enabled and interval."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/config",
            json={"enabled": False, "interval_seconds": 120}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["enabled"] is False
        assert data["data"]["interval_seconds"] == 120

    def test_update_task_config_invalid_interval(self, test_client, sample_task):
        """Test updating with invalid interval (< 10) returns 400."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/config",
            json={"interval_seconds": 5}
        )
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "must be at least 10" in data["detail"].lower()

    def test_update_task_config_zero_interval(self, test_client, sample_task):
        """Test updating with zero interval returns 400."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/config",
            json={"interval_seconds": 0}
        )
        assert response.status_code == 400

    def test_update_task_config_task_not_found(self, test_client):
        """Test update returns 404 for non-existent task."""
        response = test_client.post(
            "/api/scheduler/tasks/nonexistent_task/config",
            json={"enabled": False}
        )
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_update_task_config_empty_body(self, test_client, sample_task):
        """Test updating with empty body (no changes)."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/config",
            json={}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


class TestTriggerTask:
    """Tests for POST /api/scheduler/tasks/{task_id}/trigger endpoint."""

    def test_trigger_task_success(self, test_client, sample_task):
        """Test triggering a task successfully."""
        response = test_client.post(
            f"/api/scheduler/tasks/{sample_task.task_id}/trigger"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["queued"] is True
        assert data["will_run_after"] == "current"

    def test_trigger_task_not_found(self, test_client):
        """Test trigger returns 404 for non-existent task."""
        response = test_client.post(
            "/api/scheduler/tasks/nonexistent_task/trigger"
        )
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()


class TestErrorHandling:
    """Tests for error handling across all endpoints."""

    def test_404_errors_consistent(self, test_client):
        """Test that all endpoints return consistent 404 errors for missing tasks."""
        missing_task_id = "this_task_does_not_exist"

        # Test all endpoints that take task_id
        endpoints = [
            f"/api/scheduler/tasks/{missing_task_id}/history",
            f"/api/scheduler/tasks/{missing_task_id}/config",
            f"/api/scheduler/tasks/{missing_task_id}/trigger",
        ]

        for endpoint in endpoints:
            if "config" in endpoint:
                response = test_client.post(endpoint, json={})
            elif "trigger" in endpoint:
                response = test_client.post(endpoint)
            else:
                response = test_client.get(endpoint)

            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
            assert missing_task_id in data["detail"]
