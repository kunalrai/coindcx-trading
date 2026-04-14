"""Unit tests for SchedulerService."""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import Base
from db.models.scheduler import SchedulerTask, SchedulerExecutionLog
from services.scheduler_service import SchedulerService


@pytest.fixture
def test_db():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def scheduler_service(test_db):
    """Create a SchedulerService instance with test database."""
    return SchedulerService(db=test_db)


class TestGetAllTasks:
    """Tests for get_all_tasks method."""

    def test_get_all_tasks_empty(self, scheduler_service):
        """Test get_all_tasks returns empty list when no tasks exist."""
        tasks = scheduler_service.get_all_tasks()
        assert tasks == []

    def test_get_all_tasks_with_tasks(self, scheduler_service, test_db):
        """Test get_all_tasks returns correct task structure."""
        # Create a task
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        tasks = scheduler_service.get_all_tasks()

        assert len(tasks) == 1
        task_dict = tasks[0]

        # Verify structure
        assert task_dict["task_id"] == "test_task"
        assert task_dict["task_name"] == "Test Task"
        assert task_dict["enabled"] is True
        assert task_dict["interval_seconds"] == 60
        assert task_dict["default_interval_seconds"] == 60
        assert task_dict["last_run_at"] is None
        assert task_dict["last_status"] is None
        assert task_dict["next_run_at"] is not None
        assert task_dict["is_running"] is False

    def test_get_all_tasks_with_execution_history(self, scheduler_service, test_db):
        """Test get_all_tasks includes last execution info."""
        # Create a task
        task = SchedulerTask(
            task_id="sync_task",
            task_name="Sync Task",
            enabled=True,
            interval_seconds=30,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        # Create execution log
        now = datetime.now(timezone.utc)
        execution = SchedulerExecutionLog(
            task_id="sync_task",
            status="success",
            started_at=now,
            completed_at=now + timedelta(seconds=5),
            duration_ms=5000,
        )
        test_db.add(execution)
        test_db.commit()

        tasks = scheduler_service.get_all_tasks()

        assert len(tasks) == 1
        task_dict = tasks[0]

        assert task_dict["last_status"] == "success"
        assert task_dict["last_run_at"] is not None
        # next_run_at should be last_run_at + interval_seconds
        assert task_dict["next_run_at"] is not None


class TestGetTaskHistory:
    """Tests for get_task_history method."""

    def test_get_task_history_empty(self, scheduler_service, test_db):
        """Test get_task_history returns empty list when no executions."""
        # Create a task first
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        history = scheduler_service.get_task_history("test_task")
        assert history == []

    def test_get_task_history_with_executions(self, scheduler_service, test_db):
        """Test get_task_history returns executions in DESC order."""
        # Create a task
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        # Create multiple execution logs
        now = datetime.now(timezone.utc)
        for i in range(3):
            execution = SchedulerExecutionLog(
                task_id="test_task",
                status="success" if i < 2 else "failed",
                started_at=now - timedelta(seconds=i * 100),
                completed_at=now - timedelta(seconds=i * 100) + timedelta(seconds=5),
                duration_ms=5000,
            )
            test_db.add(execution)
        test_db.commit()

        history = scheduler_service.get_task_history("test_task")

        assert len(history) == 3
        # Should be ordered DESC by started_at (most recent first)
        # i=0 started_at=now (status=success) is most recent
        # i=1 started_at=now-100s (status=success)
        # i=2 started_at=now-200s (status=failed) is oldest
        assert history[0]["status"] == "success"
        assert history[1]["status"] == "success"
        assert history[2]["status"] == "failed"

        # Verify structure
        for item in history:
            assert "id" in item
            assert "status" in item
            assert "started_at" in item
            assert "completed_at" in item
            assert "duration_ms" in item
            assert "data_summary" in item
            assert "error_message" in item

    def test_get_task_history_with_limit(self, scheduler_service, test_db):
        """Test get_task_history respects limit and offset."""
        # Create a task
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        # Create 10 execution logs
        now = datetime.now(timezone.utc)
        for i in range(10):
            execution = SchedulerExecutionLog(
                task_id="test_task",
                status="success",
                started_at=now - timedelta(seconds=i * 100),
                completed_at=now - timedelta(seconds=i * 100) + timedelta(seconds=5),
                duration_ms=5000,
            )
            test_db.add(execution)
        test_db.commit()

        # Test limit
        history = scheduler_service.get_task_history("test_task", limit=3)
        assert len(history) == 3

        # Test offset
        history = scheduler_service.get_task_history("test_task", limit=3, offset=2)
        assert len(history) == 3


class TestUpdateTaskConfig:
    """Tests for update_task_config method."""

    def test_update_task_config_interval(self, scheduler_service, test_db):
        """Test update_task_config updates interval in DB."""
        # Create a task
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        result = scheduler_service.update_task_config("test_task", interval_seconds=120)

        assert result["task_id"] == "test_task"
        assert result["interval_seconds"] == 120
        assert result["enabled"] is True

        # Verify in DB
        updated_task = test_db.query(SchedulerTask).filter_by(task_id="test_task").first()
        assert updated_task.interval_seconds == 120

    def test_update_task_config_enabled(self, scheduler_service, test_db):
        """Test update_task_config updates enabled flag."""
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        result = scheduler_service.update_task_config("test_task", enabled=False)

        assert result["enabled"] is False

        # Verify in DB
        updated_task = test_db.query(SchedulerTask).filter_by(task_id="test_task").first()
        assert updated_task.enabled is False

    def test_update_task_config_invalid_interval_too_low(self, scheduler_service, test_db):
        """Test update_task_config rejects interval < 10."""
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        with pytest.raises(ValueError, match="interval_seconds must be at least 10"):
            scheduler_service.update_task_config("test_task", interval_seconds=5)

    def test_update_task_config_invalid_interval_zero(self, scheduler_service, test_db):
        """Test update_task_config rejects interval of 0."""
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        with pytest.raises(ValueError, match="interval_seconds must be at least 10"):
            scheduler_service.update_task_config("test_task", interval_seconds=0)

    def test_update_task_config_interval_10_valid(self, scheduler_service, test_db):
        """Test update_task_config accepts interval of 10 (minimum)."""
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        result = scheduler_service.update_task_config("test_task", interval_seconds=10)
        assert result["interval_seconds"] == 10


class TestLogExecution:
    """Tests for log_execution method."""

    def test_log_execution_success(self, scheduler_service, test_db):
        """Test log_execution creates execution record."""
        # Create a task first
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        now = datetime.now(timezone.utc)
        result = scheduler_service.log_execution(
            task_id="test_task",
            status="success",
            started_at=now,
            completed_at=now + timedelta(seconds=5),
            duration_ms=5000,
            data_summary="Synced 10 items",
        )

        assert result["task_id"] == "test_task"
        assert result["status"] == "success"
        assert result["duration_ms"] == 5000
        assert result["data_summary"] == "Synced 10 items"

        # Verify in DB
        log = test_db.query(SchedulerExecutionLog).filter_by(task_id="test_task").first()
        assert log is not None
        assert log.status == "success"
        assert log.duration_ms == 5000

    def test_log_execution_with_error(self, scheduler_service, test_db):
        """Test log_execution with error message."""
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        now = datetime.now(timezone.utc)
        result = scheduler_service.log_execution(
            task_id="test_task",
            status="failed",
            started_at=now,
            completed_at=now + timedelta(seconds=2),
            duration_ms=2000,
            error_message="Connection timeout",
        )

        assert result["status"] == "failed"
        assert result["error_message"] == "Connection timeout"

    def test_log_execution_iso_format(self, scheduler_service, test_db):
        """Test log_execution returns ISO format datetime strings."""
        task = SchedulerTask(
            task_id="test_task",
            task_name="Test Task",
            enabled=True,
            interval_seconds=60,
            default_interval_seconds=60,
        )
        test_db.add(task)
        test_db.commit()

        now = datetime.now(timezone.utc)
        result = scheduler_service.log_execution(
            task_id="test_task",
            status="success",
            started_at=now,
            completed_at=now + timedelta(seconds=5),
            duration_ms=5000,
        )

        # Should be ISO format strings
        assert isinstance(result["started_at"], str)
        assert isinstance(result["completed_at"], str)
        # Should be ISO format (contains T for datetime separator)
        assert "T" in result["started_at"]
        # Verify it's parseable as ISO format datetime
        datetime.fromisoformat(result["started_at"])


class TestInitDefaultTasks:
    """Tests for init_default_tasks method."""

    def test_init_default_tasks_creates_tasks(self, scheduler_service, test_db):
        """Test init_default_tasks creates all default tasks."""
        scheduler_service.init_default_tasks()

        tasks = test_db.query(SchedulerTask).all()
        assert len(tasks) == 7

        task_ids = {t.task_id for t in tasks}
        expected_ids = {
            "sync_active_instruments",
            "sync_positions",
            "sync_limit_orders",
            "sync_trades",
            "sync_wallet_transactions",
            "run_signal_check",
            "save_portfolio_snapshot",
        }
        assert task_ids == expected_ids

    def test_init_default_tasks_correct_intervals(self, scheduler_service, test_db):
        """Test init_default_tasks sets correct intervals."""
        scheduler_service.init_default_tasks()

        tasks = {t.task_id: t for t in test_db.query(SchedulerTask).all()}

        assert tasks["sync_active_instruments"].interval_seconds == 3600
        assert tasks["sync_positions"].interval_seconds == 30
        assert tasks["sync_limit_orders"].interval_seconds == 30
        assert tasks["sync_trades"].interval_seconds == 300
        assert tasks["sync_wallet_transactions"].interval_seconds == 900
        assert tasks["run_signal_check"].interval_seconds == 3600
        assert tasks["save_portfolio_snapshot"].interval_seconds == 300

    def test_init_default_tasks_idempotent(self, scheduler_service, test_db):
        """Test init_default_tasks is idempotent (can be called multiple times)."""
        scheduler_service.init_default_tasks()
        count1 = test_db.query(SchedulerTask).count()

        scheduler_service.init_default_tasks()
        count2 = test_db.query(SchedulerTask).count()

        assert count1 == count2 == 7

    def test_init_default_tasks_enabled_by_default(self, scheduler_service, test_db):
        """Test init_default_tasks creates tasks as enabled."""
        scheduler_service.init_default_tasks()

        tasks = test_db.query(SchedulerTask).all()
        for task in tasks:
            assert task.enabled is True
