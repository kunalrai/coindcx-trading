"""
Scheduler — APScheduler AsyncScheduler wired to FastAPI lifespan.
Only wiring lives here; business logic lives in services/.
"""
import asyncio
import logging
from contextlib import asynccontextmanager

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

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    logged_in = await try_auto_login()
    socket_task        = None
    market_socket_task = None

    async with AsyncScheduler() as scheduler:
        await scheduler.add_schedule(
            sync_active_instruments,
            IntervalTrigger(hours=1),
            id="sync_active_instruments",
        )
        await sync_active_instruments()

        if logged_in:
            await scheduler.add_schedule(
                sync_positions,
                IntervalTrigger(seconds=30),
                id="sync_positions",
            )
            await scheduler.add_schedule(
                sync_limit_orders,
                IntervalTrigger(seconds=30),
                id="sync_limit_orders",
            )
            await scheduler.add_schedule(
                sync_trades,
                IntervalTrigger(minutes=5),
                id="sync_trades",
            )
            await scheduler.add_schedule(
                sync_wallet_transactions,
                IntervalTrigger(minutes=15),
                id="sync_wallet_transactions",
            )
            await scheduler.add_schedule(
                run_signal_check,
                IntervalTrigger(hours=1),
                id="run_signal_check",
            )
            await scheduler.add_schedule(
                save_portfolio_snapshot,
                IntervalTrigger(minutes=5),
                id="save_portfolio_snapshot",
            )
            await sync_positions()
            await sync_limit_orders()
            await sync_trades()
            await sync_wallet_transactions()
            await run_signal_check()          # run once immediately on startup
            await save_portfolio_snapshot()   # initial snapshot on startup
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
