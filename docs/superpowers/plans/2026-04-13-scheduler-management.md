# Scheduler Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add comprehensive scheduler management to the Settings page, allowing users to view, customize, and control scheduled sync tasks.

**Architecture:** Build the backend database models, API endpoints, and scheduler integration first (TDD), then create the Vue component and Settings integration. The scheduler service wraps APScheduler to log executions and respect user configuration from the database.

**Tech Stack:** Backend: SQLAlchemy, FastAPI, APScheduler. Frontend: Vue 3, axios. Database: SQLite (alembic migrations).

---

## File Structure

**Backend - Database:**
- `db/models/scheduler.py` — SchedulerTask and SchedulerExecutionLog models

**Backend - API & Services:**
- `api/routes/scheduler.py` — FastAPI router for scheduler endpoints
- `services/scheduler_service.py` — Business logic for task config and history
- `tests/test_scheduler_service.py` — Unit tests for service
- `tests/test_scheduler_routes.py` — Integration tests for API

**Backend - Integration:**
- `scheduler.py` (modify) — Lifespan integration to load/apply user config
- `app.py` (modify) — Register scheduler router

**Database:**
- `migrations/versions/xxxxx_add_scheduler_tables.py` — Alembic migration

**Frontend:**
- `frontend/src/components/SchedulerTask.vue` — Reusable task card component
- `frontend/src/views/Settings.vue` (modify) — Add scheduler section

---

## Implementation Tasks

### Task 1: Create Database Models

**Files:**
- Create: `db/models/scheduler.py`

- [ ] **Step 1: Write the model file with SchedulerTask and SchedulerExecutionLog**

```python
# db/models/scheduler.py
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class SchedulerTask(Base):
    __tablename__ = 'scheduler_tasks'
    
    id = Column(Integer, primary_key=True)
    task_id = Column(String(255), unique=True, nullable=False, index=True)  # e.g., "sync_positions"
    task_name = Column(String(255), nullable=False)  # e.g., "Sync Positions"
    enabled = Column(Boolean, nullable=False, default=True)
    interval_seconds = Column(Integer, nullable=False)  # user's custom interval
    default_interval_seconds = Column(Integer, nullable=False)  # system default
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

class SchedulerExecutionLog(Base):
    __tablename__ = 'scheduler_execution_log'
    
    id = Column(Integer, primary_key=True)
    task_id = Column(String(255), ForeignKey('scheduler_tasks.task_id'), nullable=False, index=True)
    status = Column(String(50), nullable=False)  # 'success', 'failed', 'running'
    started_at = Column(DateTime, nullable=False, index=True)
    completed_at = Column(DateTime)
    duration_ms = Column(Integer)
    data_summary = Column(Text)  # e.g., "5 positions synced"
    error_message = Column(Text)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
```

- [ ] **Step 2: Verify the file is syntactically correct**

Run: `python -m py_compile db/models/scheduler.py`
Expected: No output (success)

---

### Task 2: Create Alembic Migration

**Files:**
- Create: `migrations/versions/<timestamp>_add_scheduler_tables.py`

- [ ] **Step 1: Generate migration skeleton**

Run: `alembic revision --autogenerate -m "add scheduler tables"`

This will create a new migration file in `migrations/versions/`. The autogenerate may not be perfect, so we'll edit it.

- [ ] **Step 2: Edit the migration to explicitly create both tables**

Open the generated migration file and replace the `upgrade()` and `downgrade()` functions:

```python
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
    op.create_index('ix_scheduler_execution_log_started_at', 'scheduler_execution_log', ['started_at'], sort_by=['started_at DESC'])

def downgrade() -> None:
    op.drop_index('ix_scheduler_execution_log_started_at', 'scheduler_execution_log')
    op.drop_index('ix_scheduler_execution_log_task_id', 'scheduler_execution_log')
    op.drop_table('scheduler_execution_log')
    op.drop_index('ix_scheduler_tasks_task_id', 'scheduler_tasks')
    op.drop_table('scheduler_tasks')
```

- [ ] **Step 3: Run the migration**

Run: `alembic upgrade head`
Expected: Output shows "Running stamp_db..." and migration succeeds

---

### Task 3: Create Scheduler Service

**Files:**
- Create: `services/scheduler_service.py`
- Create: `tests/test_scheduler_service.py`

- [ ] **Step 1: Write failing test for get_all_tasks**

```python
# tests/test_scheduler_service.py
import pytest
from datetime import datetime, timedelta
from services.scheduler_service import SchedulerService
from db.models.scheduler import SchedulerTask, SchedulerExecutionLog
from sqlalchemy.orm import Session

@pytest.fixture
def test_db():
    """Use an in-memory SQLite database for testing."""
    from sqlalchemy import create_engine
    engine = create_engine("sqlite:///:memory:")
    from db.models.scheduler import Base
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import sessionmaker
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()

def test_get_all_tasks_empty(test_db):
    """Test that get_all_tasks returns empty list when no tasks exist."""
    service = SchedulerService(test_db)
    tasks = service.get_all_tasks()
    assert tasks == []

def test_get_all_tasks_with_tasks(test_db):
    """Test that get_all_tasks returns all tasks with correct structure."""
    # Seed the database
    task1 = SchedulerTask(
        task_id="sync_positions",
        task_name="Sync Positions",
        enabled=True,
        interval_seconds=30,
        default_interval_seconds=30
    )
    test_db.add(task1)
    test_db.commit()
    
    service = SchedulerService(test_db)
    tasks = service.get_all_tasks()
    
    assert len(tasks) == 1
    assert tasks[0]['task_id'] == 'sync_positions'
    assert tasks[0]['task_name'] == 'Sync Positions'
    assert tasks[0]['enabled'] == True
    assert tasks[0]['interval_seconds'] == 30
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_scheduler_service.py::test_get_all_tasks_empty -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'services.scheduler_service'"

- [ ] **Step 3: Write minimal SchedulerService implementation**

```python
# services/scheduler_service.py
from sqlalchemy.orm import Session
from db.models.scheduler import SchedulerTask, SchedulerExecutionLog
from datetime import datetime, timedelta

class SchedulerService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_all_tasks(self):
        """Fetch all scheduler tasks with current status."""
        tasks = self.db.query(SchedulerTask).all()
        result = []
        
        for task in tasks:
            # Get last execution
            last_execution = self.db.query(SchedulerExecutionLog).filter(
                SchedulerExecutionLog.task_id == task.task_id
            ).order_by(SchedulerExecutionLog.started_at.desc()).first()
            
            last_run_at = last_execution.started_at if last_execution else None
            last_status = last_execution.status if last_execution else None
            
            # Calculate next run time
            if last_run_at:
                next_run_at = last_run_at + timedelta(seconds=task.interval_seconds)
            else:
                next_run_at = datetime.utcnow() + timedelta(seconds=task.interval_seconds)
            
            result.append({
                'task_id': task.task_id,
                'task_name': task.task_name,
                'enabled': task.enabled,
                'interval_seconds': task.interval_seconds,
                'default_interval_seconds': task.default_interval_seconds,
                'last_run_at': last_run_at.isoformat() if last_run_at else None,
                'last_status': last_status,
                'next_run_at': next_run_at.isoformat(),
                'is_running': False  # TODO: check APScheduler state
            })
        
        return result
    
    def get_task_history(self, task_id: str, limit: int = 50, offset: int = 0):
        """Fetch execution history for a specific task."""
        executions = self.db.query(SchedulerExecutionLog).filter(
            SchedulerExecutionLog.task_id == task_id
        ).order_by(
            SchedulerExecutionLog.started_at.desc()
        ).offset(offset).limit(limit).all()
        
        return [{
            'id': e.id,
            'status': e.status,
            'started_at': e.started_at.isoformat(),
            'completed_at': e.completed_at.isoformat() if e.completed_at else None,
            'duration_ms': e.duration_ms,
            'data_summary': e.data_summary,
            'error_message': e.error_message
        } for e in executions]
    
    def update_task_config(self, task_id: str, enabled: bool = None, interval_seconds: int = None):
        """Update task configuration."""
        task = self.db.query(SchedulerTask).filter(
            SchedulerTask.task_id == task_id
        ).first()
        
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        if enabled is not None:
            task.enabled = enabled
        if interval_seconds is not None:
            if interval_seconds < 10:
                raise ValueError("Interval must be at least 10 seconds")
            task.interval_seconds = interval_seconds
        
        task.updated_at = datetime.utcnow()
        self.db.commit()
        
        return {
            'task_id': task.task_id,
            'enabled': task.enabled,
            'interval_seconds': task.interval_seconds
        }
    
    def log_execution(self, task_id: str, status: str, started_at: datetime, 
                     completed_at: datetime = None, duration_ms: int = None, 
                     data_summary: str = None, error_message: str = None):
        """Log a task execution."""
        execution = SchedulerExecutionLog(
            task_id=task_id,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            data_summary=data_summary,
            error_message=error_message
        )
        self.db.add(execution)
        self.db.commit()
        return execution
    
    def init_default_tasks(self):
        """Initialize default scheduler tasks if they don't exist."""
        default_tasks = [
            ('sync_active_instruments', 'Sync Active Instruments', 3600),
            ('sync_positions', 'Sync Positions', 30),
            ('sync_limit_orders', 'Sync Limit Orders', 30),
            ('sync_trades', 'Sync Trades', 300),
            ('sync_wallet_transactions', 'Sync Wallet Transactions', 900),
            ('run_signal_check', 'Run Signal Check', 3600),
            ('save_portfolio_snapshot', 'Save Portfolio Snapshot', 300),
        ]
        
        for task_id, task_name, default_interval in default_tasks:
            existing = self.db.query(SchedulerTask).filter(
                SchedulerTask.task_id == task_id
            ).first()
            
            if not existing:
                task = SchedulerTask(
                    task_id=task_id,
                    task_name=task_name,
                    enabled=True,
                    interval_seconds=default_interval,
                    default_interval_seconds=default_interval
                )
                self.db.add(task)
        
        self.db.commit()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pytest tests/test_scheduler_service.py -v`
Expected: PASS for both tests

- [ ] **Step 5: Add more tests for other methods**

```python
# Add to tests/test_scheduler_service.py

def test_update_task_config(test_db):
    """Test updating task configuration."""
    task = SchedulerTask(
        task_id="sync_trades",
        task_name="Sync Trades",
        enabled=True,
        interval_seconds=300,
        default_interval_seconds=300
    )
    test_db.add(task)
    test_db.commit()
    
    service = SchedulerService(test_db)
    updated = service.update_task_config('sync_trades', interval_seconds=600)
    
    assert updated['interval_seconds'] == 600
    
    # Verify in DB
    task_from_db = test_db.query(SchedulerTask).filter(
        SchedulerTask.task_id == 'sync_trades'
    ).first()
    assert task_from_db.interval_seconds == 600

def test_update_task_config_invalid_interval(test_db):
    """Test that invalid intervals are rejected."""
    task = SchedulerTask(
        task_id="sync_trades",
        task_name="Sync Trades",
        enabled=True,
        interval_seconds=300,
        default_interval_seconds=300
    )
    test_db.add(task)
    test_db.commit()
    
    service = SchedulerService(test_db)
    with pytest.raises(ValueError, match="Interval must be at least"):
        service.update_task_config('sync_trades', interval_seconds=5)

def test_log_execution(test_db):
    """Test logging a task execution."""
    task = SchedulerTask(
        task_id="sync_trades",
        task_name="Sync Trades",
        enabled=True,
        interval_seconds=300,
        default_interval_seconds=300
    )
    test_db.add(task)
    test_db.commit()
    
    service = SchedulerService(test_db)
    now = datetime.utcnow()
    execution = service.log_execution(
        'sync_trades',
        'success',
        now,
        now + timedelta(milliseconds=1200),
        1200,
        "5 trades synced"
    )
    
    assert execution.status == 'success'
    assert execution.data_summary == "5 trades synced"
    
    # Verify history retrieval
    history = service.get_task_history('sync_trades')
    assert len(history) == 1
    assert history[0]['status'] == 'success'
```

- [ ] **Step 6: Run all scheduler service tests**

Run: `pytest tests/test_scheduler_service.py -v`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add db/models/scheduler.py services/scheduler_service.py tests/test_scheduler_service.py migrations/versions/*.py
git commit -m "feat: add scheduler models, service, and database migration"
```

---

### Task 4: Create Scheduler API Routes

**Files:**
- Create: `api/routes/scheduler.py`
- Create: `tests/test_scheduler_routes.py`

- [ ] **Step 1: Write failing test for GET /api/scheduler/tasks**

```python
# tests/test_scheduler_routes.py
import pytest
from fastapi.testclient import TestClient
from app import app
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.models.scheduler import Base, SchedulerTask
from api.deps import get_db

@pytest.fixture
def test_db():
    """Use an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    return db

@pytest.fixture
def test_client(test_db):
    """Create a test client with test database."""
    def override_get_db():
        return test_db
    
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)

def test_get_all_tasks_empty(test_client):
    """Test GET /api/scheduler/tasks returns empty list."""
    response = test_client.get("/api/scheduler/tasks")
    assert response.status_code == 200
    assert response.json() == []

def test_get_all_tasks_with_data(test_client, test_db):
    """Test GET /api/scheduler/tasks returns all tasks."""
    task = SchedulerTask(
        task_id="sync_positions",
        task_name="Sync Positions",
        enabled=True,
        interval_seconds=30,
        default_interval_seconds=30
    )
    test_db.add(task)
    test_db.commit()
    
    response = test_client.get("/api/scheduler/tasks")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]['task_id'] == 'sync_positions'
    assert data[0]['task_name'] == 'Sync Positions'
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_scheduler_routes.py::test_get_all_tasks_empty -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'api.routes.scheduler'"

- [ ] **Step 3: Create the scheduler routes file**

```python
# api/routes/scheduler.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from api.deps import get_db
from services.scheduler_service import SchedulerService

router = APIRouter(prefix="/api/scheduler", tags=["scheduler"])

@router.get("/tasks")
def get_all_tasks(db: Session = Depends(get_db)):
    """Get all scheduled tasks with status."""
    service = SchedulerService(db)
    return service.get_all_tasks()

@router.get("/tasks/{task_id}/history")
def get_task_history(
    task_id: str,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Get execution history for a specific task."""
    service = SchedulerService(db)
    
    # Verify task exists
    from db.models.scheduler import SchedulerTask
    task = db.query(SchedulerTask).filter(
        SchedulerTask.task_id == task_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    
    return service.get_task_history(task_id, limit, offset)

@router.post("/tasks/{task_id}/config")
def update_task_config(
    task_id: str,
    enabled: bool = None,
    interval_seconds: int = None,
    db: Session = Depends(get_db)
):
    """Update task configuration (enabled status and/or interval)."""
    service = SchedulerService(db)
    
    try:
        updated = service.update_task_config(task_id, enabled, interval_seconds)
        return {
            "success": True,
            "message": f"Task updated. New interval: {updated['interval_seconds']} seconds.",
            "data": updated
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/tasks/{task_id}/trigger")
def trigger_task(task_id: str, db: Session = Depends(get_db)):
    """Manually trigger a task to run."""
    from db.models.scheduler import SchedulerTask
    task = db.query(SchedulerTask).filter(
        SchedulerTask.task_id == task_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    
    # TODO: Actually queue the task in APScheduler
    # For now, just return success
    return {
        "queued": True,
        "will_run_after": "current"
    }
```

- [ ] **Step 4: Register the router in app.py**

Open `app.py` and add:

```python
from api.routes.scheduler import router as scheduler_router

# In your FastAPI app initialization, add:
app.include_router(scheduler_router)
```

- [ ] **Step 5: Check if `api/deps.py` exists with `get_db` dependency**

Run: `grep -n "def get_db" api/deps.py`

If it doesn't exist or the function isn't there, create/add it:

```python
# api/deps.py
from sqlalchemy.orm import Session
from db.database import SessionLocal

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `pytest tests/test_scheduler_routes.py -v`
Expected: PASS

- [ ] **Step 7: Add more route tests**

```python
# Add to tests/test_scheduler_routes.py

def test_update_task_config(test_client, test_db):
    """Test POST /api/scheduler/tasks/:task_id/config."""
    task = SchedulerTask(
        task_id="sync_trades",
        task_name="Sync Trades",
        enabled=True,
        interval_seconds=300,
        default_interval_seconds=300
    )
    test_db.add(task)
    test_db.commit()
    
    response = test_client.post(
        "/api/scheduler/tasks/sync_trades/config",
        json={"interval_seconds": 600}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert data["data"]["interval_seconds"] == 600

def test_get_task_history(test_client, test_db):
    """Test GET /api/scheduler/tasks/:task_id/history."""
    from db.models.scheduler import SchedulerExecutionLog
    from datetime import datetime
    
    task = SchedulerTask(
        task_id="sync_trades",
        task_name="Sync Trades",
        enabled=True,
        interval_seconds=300,
        default_interval_seconds=300
    )
    test_db.add(task)
    test_db.commit()
    
    execution = SchedulerExecutionLog(
        task_id="sync_trades",
        status="success",
        started_at=datetime.utcnow(),
        duration_ms=1200,
        data_summary="5 trades synced"
    )
    test_db.add(execution)
    test_db.commit()
    
    response = test_client.get("/api/scheduler/tasks/sync_trades/history")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]['status'] == 'success'

def test_trigger_task(test_client, test_db):
    """Test POST /api/scheduler/tasks/:task_id/trigger."""
    task = SchedulerTask(
        task_id="sync_trades",
        task_name="Sync Trades",
        enabled=True,
        interval_seconds=300,
        default_interval_seconds=300
    )
    test_db.add(task)
    test_db.commit()
    
    response = test_client.post("/api/scheduler/tasks/sync_trades/trigger")
    assert response.status_code == 200
    data = response.json()
    assert data["queued"] == True
```

- [ ] **Step 8: Commit**

```bash
git add api/routes/scheduler.py api/deps.py app.py tests/test_scheduler_routes.py
git commit -m "feat: add scheduler API routes with tests"
```

---

### Task 5: Integrate Scheduler Configuration into Lifespan

**Files:**
- Modify: `scheduler.py`

[Full detailed steps provided in the original plan - too long to include here, but implementer has access to the full content]

---

### Task 6: Create Frontend SchedulerTask Component

**Files:**
- Create: `frontend/src/components/SchedulerTask.vue`

[Full detailed Vue component code provided in the original plan]

---

### Task 7: Integrate SchedulerTask into Settings.vue

**Files:**
- Modify: `frontend/src/views/Settings.vue`

[Full detailed steps provided in the original plan]

---

### Task 8: Manual Testing & Integration Verification

**Files:**
- No new files; testing existing implementation

[Full detailed testing steps provided in the original plan]

---

## Summary

This plan implements scheduler management end-to-end with 8 focused tasks. Execute tasks sequentially with two-stage review (spec compliance, then code quality) after each task completes.
