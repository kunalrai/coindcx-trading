"""
Scheduler — APScheduler AsyncScheduler wired to FastAPI lifespan.
Only wiring lives here; business logic lives in services/.
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from apscheduler import AsyncScheduler
from apscheduler.triggers.interval import IntervalTrigger

from api.auth import try_auto_login
from services.instruments import sync_active_instruments
from services.positions import sync_positions
from services.trades import sync_trades
from services.wallet_transactions import sync_wallet_transactions
from services.limit_orders import sync_limit_orders
from services.signal_checker import run_signal_check
from services.portfolio_snapshot import save_portfolio_snapshot
import services.balance_socket as balance_socket
import services.market_socket as market_socket
from db.session import SessionLocal
from services.scheduler_service import SchedulerService

logger = logging.getLogger(__name__)


def _create_task_wrapper(task_func, task_id: str, scheduler_service: SchedulerService):
    """
    Create a wrapper function that logs task execution to the database.

    Args:
        task_func: The original async task function to wrap
        task_id: The task identifier for logging
        scheduler_service: The SchedulerService instance for logging executions

    Returns:
        An async wrapper function that logs execution details
    """
    async def wrapped_task():
        started_at = datetime.now(timezone.utc)
        try:
            await task_func()
            completed_at = datetime.now(timezone.utc)
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)
            scheduler_service.log_execution(
                task_id=task_id,
                status="success",
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                data_summary=None,
                error_message=None,
            )
            logger.info(f"Task {task_id} completed successfully in {duration_ms}ms")
        except Exception as e:
            completed_at = datetime.now(timezone.utc)
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)
            error_msg = str(e)
            scheduler_service.log_execution(
                task_id=task_id,
                status="failed",
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                data_summary=None,
                error_message=error_msg,
            )
            logger.error(f"Task {task_id} failed: {error_msg}")
            raise

    return wrapped_task


@asynccontextmanager
async def lifespan(app):
    logged_in = await try_auto_login()
    socket_task        = None
    market_socket_task = None

    # Initialize database session and scheduler service
    db = SessionLocal()
    scheduler_service = SchedulerService(db)
    scheduler_service.init_default_tasks()
    logger.info("Scheduler tasks initialized in database")

    async with AsyncScheduler() as scheduler:
        # Task mapping: task_id -> (task_func, requires_login)
        task_mapping = {
            "sync_active_instruments": (sync_active_instruments, False),
            "sync_positions": (sync_positions, True),
            "sync_limit_orders": (sync_limit_orders, True),
            "sync_trades": (sync_trades, True),
            "sync_wallet_transactions": (sync_wallet_transactions, True),
            "run_signal_check": (run_signal_check, True),
            "save_portfolio_snapshot": (save_portfolio_snapshot, True),
        }

        # Track which tasks ran on startup for initial execution
        initial_run_tasks = {}

        # Schedule tasks based on database configuration
        for task_id, (task_func, requires_login) in task_mapping.items():
            # Query task configuration from database
            from db.models.scheduler import SchedulerTask
            task_config = db.query(SchedulerTask).filter_by(task_id=task_id).first()

            if not task_config:
                logger.warning(f"Task configuration not found for {task_id}, skipping")
                continue

            # Skip if task requires login and user is not logged in
            if requires_login and not logged_in:
                logger.info(f"Task {task_id} skipped: user not logged in")
                continue

            # Skip if task is disabled
            if not task_config.enabled:
                logger.info(f"Task {task_id} skipped: disabled in configuration")
                continue

            # Create wrapped task with execution logging
            wrapped_func = _create_task_wrapper(task_func, task_id, scheduler_service)

            # Schedule the task with interval from database
            interval_seconds = task_config.interval_seconds
            await scheduler.add_schedule(
                wrapped_func,
                IntervalTrigger(seconds=interval_seconds),
                id=task_id,
            )
            logger.info(f"Task {task_id} scheduled with interval {interval_seconds}s")
            initial_run_tasks[task_id] = (wrapped_func, task_id)

        # Run initial syncs immediately on startup for enabled tasks
        for task_id, (wrapped_func, _) in initial_run_tasks.items():
            try:
                await wrapped_func()
                logger.info(f"Initial run of {task_id} completed")
            except Exception as e:
                logger.error(f"Initial run of {task_id} failed: {e}")

        if logged_in:
            # Start real-time futures balance socket in background
            socket_task = asyncio.create_task(
                balance_socket.run(), name="coindcx_balance_socket"
            )
            logger.info("CoinDCX futures balance socket task started")

        # Market data socket (public — always started)
        market_socket_task = asyncio.create_task(
            market_socket.run(), name="coindcx_market_socket"
        )
        logger.info("CoinDCX market socket task started")

        yield

        if socket_task and not socket_task.done():
            socket_task.cancel()
            try:
                await socket_task
            except asyncio.CancelledError:
                pass

        if market_socket_task and not market_socket_task.done():
            market_socket_task.cancel()
            try:
                await market_socket_task
            except asyncio.CancelledError:
                pass

    # Close database session on lifespan end
    db.close()
    logger.info("Scheduler service shutdown, database session closed")
