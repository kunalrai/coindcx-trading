"""
Scheduled portfolio snapshot — saves spot + futures balance to the portfolio table.
Called by the APScheduler every 5 minutes; no HTTP request needed.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from db.session import SessionLocal
from services.coindcx import get_balances, get_futures_wallet, get_positions

logger = logging.getLogger(__name__)


async def save_portfolio_snapshot() -> None:
    """Fetch live balances from CoinDCX and persist a snapshot row."""
    try:
        balances       = await get_balances()
        positions      = await get_positions()
    except Exception as exc:
        logger.warning("portfolio snapshot skipped — CoinDCX error: %s", exc)
        return

    try:
        futures_wallet = await get_futures_wallet()
    except Exception as exc:
        logger.debug("portfolio snapshot: futures wallet unavailable: %s", exc)
        futures_wallet = {}

    # Spot USDT
    usdt        = next((b for b in balances if b.get("currency") == "USDT"), {})
    spot_balance = Decimal(str(usdt.get("balance",        0)))
    spot_locked  = Decimal(str(usdt.get("locked_balance", 0)))

    # Margin aggregation
    _margin_fields = ("active_pos", "locked_margin", "locked_user_margin", "locked_order_margin")
    with_margin = [
        p for p in positions
        if any(Decimal(str(p.get(f, 0))) != 0 for f in _margin_fields)
    ]
    active_positions = [p for p in with_margin if Decimal(str(p.get("active_pos", 0))) != 0]

    total_locked_margin  = sum(Decimal(str(p.get("locked_margin",       0))) for p in with_margin)
    total_user_margin    = sum(Decimal(str(p.get("locked_user_margin",  0))) for p in with_margin)
    total_order_margin   = sum(Decimal(str(p.get("locked_order_margin", 0))) for p in with_margin)
    total_futures_margin = total_locked_margin + total_order_margin

    # Futures wallet
    if isinstance(futures_wallet, list):
        _fw = next((w for w in futures_wallet if w.get("currency_short_name") == "USDT"), {})
    else:
        _fw = futures_wallet
    _fw_balance       = Decimal(str(_fw.get("balance",        0)))
    _fw_locked        = Decimal(str(_fw.get("locked_balance", 0)))
    futures_balance   = _fw_balance + _fw_locked
    futures_available = _fw_balance - _fw_locked

    db = SessionLocal()
    try:
        db.execute(
            text("""
                INSERT INTO portfolio
                    (snapshot_at, spot_usdt_balance, spot_usdt_locked,
                     total_locked_margin, total_order_margin, total_user_margin,
                     total_futures_margin, active_positions_count,
                     futures_balance, futures_available)
                VALUES
                    (:snapshot_at, :spot_usdt_balance, :spot_usdt_locked,
                     :total_locked_margin, :total_order_margin, :total_user_margin,
                     :total_futures_margin, :active_positions_count,
                     :futures_balance, :futures_available)
            """),
            {
                "snapshot_at":            datetime.now(timezone.utc),
                "spot_usdt_balance":      spot_balance + spot_locked,
                "spot_usdt_locked":       spot_locked,
                "total_locked_margin":    total_locked_margin,
                "total_order_margin":     total_order_margin,
                "total_user_margin":      total_user_margin,
                "total_futures_margin":   total_futures_margin,
                "active_positions_count": len(active_positions),
                "futures_balance":        futures_balance,
                "futures_available":      futures_available,
            },
        )
        db.commit()
        logger.debug(
            "portfolio snapshot saved: spot=%.4f futures=%.4f positions=%d",
            float(spot_balance), float(futures_balance), len(active_positions),
        )
    except Exception as exc:
        db.rollback()
        logger.error("portfolio snapshot DB error: %s", exc)
    finally:
        db.close()
