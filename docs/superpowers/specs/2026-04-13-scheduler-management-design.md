# Scheduler Management in Settings — Design Spec

**Date:** 2026-04-13  
**Feature:** Add comprehensive scheduler management to the Settings tab  
**Status:** Design Complete

---

## Overview

Add a new "Scheduled Tasks" section to the Settings page that allows users to:
- View all active scheduled tasks and their execution status
- Customize sync intervals (override system defaults)
- Enable/disable individual tasks
- Manually trigger tasks on demand
- View complete execution history and audit trail for each task

This feature gives users fine-grained control over data synchronization and background processing in the trading app.

---

## Data Model

### Database Schema

**Table: `scheduler_tasks`**
Stores user preferences and task configuration.

```sql
CREATE TABLE scheduler_tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id TEXT UNIQUE NOT NULL,           -- e.g., "sync_positions"
  task_name TEXT NOT NULL,                -- display name, e.g., "Sync Positions"
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  interval_seconds INTEGER NOT NULL,      -- user's custom interval
  default_interval_seconds INTEGER NOT NULL,  -- system default (reference only)
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Table: `scheduler_execution_log`**
Complete audit trail of all task executions.

```sql
CREATE TABLE scheduler_execution_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id TEXT NOT NULL,
  status TEXT NOT NULL,                   -- 'success', 'failed', 'running'
  started_at TIMESTAMP NOT NULL,
  completed_at TIMESTAMP,                 -- NULL if still running
  duration_ms INTEGER,                    -- NULL if still running
  data_summary TEXT,                      -- e.g., "5 positions synced, 2 orders"
  error_message TEXT,                     -- NULL if success
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES scheduler_tasks(task_id)
);

CREATE INDEX idx_execution_log_task_id ON scheduler_execution_log(task_id);
CREATE INDEX idx_execution_log_started_at ON scheduler_execution_log(started_at DESC);
```

---

## Backend Architecture

### New API Endpoints

#### `GET /api/scheduler/tasks`
Fetch all scheduled tasks with current configuration and status.

**Response:**
```json
[
  {
    "task_id": "sync_positions",
    "task_name": "Sync Positions",
    "enabled": true,
    "interval_seconds": 30,
    "default_interval_seconds": 30,
    "last_run_at": "2026-04-13T22:45:00Z",
    "last_status": "success",
    "next_run_at": "2026-04-13T22:45:30Z",
    "is_running": false
  },
  {
    "task_id": "sync_trades",
    "task_name": "Sync Trades",
    "enabled": true,
    "interval_seconds": 300,
    "default_interval_seconds": 300,
    "last_run_at": "2026-04-13T22:40:15Z",
    "last_status": "success",
    "next_run_at": "2026-04-13T22:45:15Z",
    "is_running": false
  }
]
```

#### `GET /api/scheduler/tasks/:task_id/history?limit=50&offset=0`
Fetch execution history for a specific task.

**Response:**
```json
[
  {
    "id": 1234,
    "status": "success",
    "started_at": "2026-04-13T22:45:00Z",
    "completed_at": "2026-04-13T22:45:01Z",
    "duration_ms": 1200,
    "data_summary": "5 positions synced",
    "error_message": null
  },
  {
    "id": 1233,
    "status": "success",
    "started_at": "2026-04-13T22:44:30Z",
    "completed_at": "2026-04-13T22:44:31Z",
    "duration_ms": 950,
    "data_summary": "5 positions synced",
    "error_message": null
  }
]
```

#### `POST /api/scheduler/tasks/:task_id/config`
Update task interval and enabled status.

**Request:**
```json
{
  "enabled": true,
  "interval_seconds": 60
}
```

**Response:**
```json
{
  "success": true,
  "message": "Task updated. New interval: 60 seconds."
}
```

#### `POST /api/scheduler/tasks/:task_id/trigger`
Manually queue a task to run (alongside normal schedule, does not interrupt).

**Response:**
```json
{
  "queued": true,
  "will_run_after": "current"
}
```

### Backend Implementation Structure

**New files:**
- `db/models/scheduler.py` — SQLAlchemy models for `SchedulerTask` and `SchedulerExecutionLog`
- `api/routes/scheduler.py` — FastAPI router with the four endpoints above
- `services/scheduler_service.py` — Business logic for:
  - Fetching task status from APScheduler
  - Loading/saving user config from DB
  - Logging executions
  - Calculating next run times

**Modifications to existing files:**
- `scheduler.py` (lifespan):
  - Query `scheduler_tasks` table before scheduling each task
  - Use `enabled` flag to skip disabled tasks
  - Apply custom `interval_seconds` from DB
  - Wrap task execution to log results to `scheduler_execution_log`
  - Populate initial `scheduler_tasks` rows with system defaults on first run
- `app.py`:
  - Include `scheduler.py` router in FastAPI app

---

## Frontend Architecture

### New Component: `SchedulerTask.vue`

Reusable expandable card for a single scheduled task.

**Props:**
- `task` — task object from API (task_id, task_name, enabled, interval_seconds, etc.)
- `onUpdate` — callback when user saves new interval
- `onTrigger` — callback when user clicks "Run Now"

**State:**
- `expanded` — whether card is expanded
- `editInterval` — text field value for custom interval
- `isSaving` — loading state during API call
- `history` — cached execution history
- `historyExpanded` — whether history section is expanded
- `isTriggering` — loading state during manual trigger

**Behavior:**
- Toggle expand/collapse with chevron
- Enable/disable with toggle switch (auto-saves to API)
- Edit interval in text input, click "Update Interval" button
- Show last run status with colored badge
- "Run Now" button queues manual execution
- "Execution History" collapsible section (lazy-load on expand)
- Format timestamps using user's timezone preference

### Modifications to Settings.vue

Add new section after Telegram section:

```vue
<!-- Scheduled Tasks -->
<div class="space-y-3">
  <h2 class="text-xs font-semibold uppercase tracking-widest" style="color: var(--text-muted)">Scheduled Tasks</h2>
  <SchedulerTask v-for="task in schedulerTasks" :key="task.task_id" 
    :task="task" 
    @update="updateTask" 
    @trigger="triggerTask" />
</div>
```

**New script logic in Settings.vue:**
- `schedulerTasks` ref to store task list
- `loadSchedulerTasks()` — fetch from `/api/scheduler/tasks` on mount
- `updateTask(task_id, config)` — POST to `/api/scheduler/tasks/:task_id/config`
- `triggerTask(task_id)` — POST to `/api/scheduler/tasks/:task_id/trigger`
- Polling or WebSocket to update task status in real-time (optional, can be simple refresh button)

### Styling

Follow existing Settings.vue patterns:
- Use glass-bright panels for task cards
- Leverage CSS variables (--text-primary, --glass-border, --input-bg)
- Status badges: green (#34d399) for success, red (#ef4444) for failed, blue (#3b82f6) for running
- Disabled state styling for completed/not-running tasks

---

## Data Flow

### Initialization
1. App starts, FastAPI lifespan runs
2. Backend queries all rows from `scheduler_tasks` table
3. For each task: if `enabled=true`, schedule with `interval_seconds` from DB
4. (On first run, seed `scheduler_tasks` with system defaults from `scheduler.py`)

### User Updates Interval
1. User edits interval in SchedulerTask.vue, clicks "Update Interval"
2. Frontend POST `/api/scheduler/tasks/:task_id/config` with new interval
3. Backend updates `scheduler_tasks` row
4. APScheduler reschedules the task immediately with new interval
5. Frontend shows success toast

### Manual Trigger
1. User clicks "Run Now" in SchedulerTask.vue
2. Frontend POST `/api/scheduler/tasks/:task_id/trigger`
3. Backend enqueues task execution (via APScheduler.add_job or similar queue)
4. Task runs alongside normal schedule (does not interrupt current execution)
5. Execution is logged to `scheduler_execution_log` when complete
6. Frontend shows "Queued ✓" feedback

### Task Execution & Logging
1. When any scheduled task runs:
   - Backend logs `started_at` to DB
   - Task executes
   - Backend logs `completed_at`, `duration_ms`, `data_summary`, `status`, `error_message` (if any)
2. Frontend fetches history lazily when user expands "Execution History" section
3. History shows last 10 by default, "Load More" for pagination

---

## Error Handling

- **Invalid interval:** Backend validates `interval_seconds >= 10` (minimum 10 seconds to prevent hammering)
- **Task not found:** Return 404 if `:task_id` doesn't exist in `scheduler_tasks`
- **Execution failure:** Log error to DB with `status='failed'` and `error_message`; don't crash scheduler
- **Database errors:** Log to app.log, return 500 to frontend, show error toast

---

## Testing Strategy

**Backend:**
- Unit tests for `scheduler_service.py` (config update, history fetch logic)
- Integration tests for all four endpoints (mock APScheduler)
- Test interval validation and bounds
- Test execution logging under success/failure scenarios

**Frontend:**
- Unit tests for `SchedulerTask.vue` (props, computed, emit events)
- Integration test: Settings page loads tasks, updates interval, triggers task
- Visual regression tests for card states (expanded/collapsed, success/failed badges)

---

## Future Considerations

- **Real-time updates:** Currently requires page refresh. Could add WebSocket or polling to live-update task status.
- **Advanced history filtering:** Search/filter history by date range, status, data_summary keywords
- **Task scheduling UI:** Allow users to define custom scheduled tasks (not just customize existing ones)
- **Notifications:** Alert user when a task fails repeatedly

---

## Summary

This design adds complete scheduler management to Settings with minimal backend changes to the lifespan and task execution logic. The frontend provides an intuitive expandable-card UI following existing patterns. Users get visibility and control over data sync operations without touching code.
