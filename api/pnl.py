"""
PnL routes.
GET /api/pnl/daily — realised PnL per day for the last N days (from transactions table)
"""
import logging

from fastapi import APIRouter, Query
from sqlalchemy import text

from db.session import engine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/pnl", tags=["pnl"])


@router.get("/daily")
def daily_pnl(days: int = Query(default=30, ge=1, le=90)):
    """
    Returns one row per day for the last `days` days with trade count, gross PnL, fees, and net PnL.
    Gross PnL: sell * price*qty positive, buy * price*qty negative.
    Net PnL: gross - fees.
    """
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT
                    DATE(executed_at AT TIME ZONE 'UTC') AS day,
                    COUNT(*) AS trades,
                    SUM(
                        CASE side
                            WHEN 'sell' THEN  price * quantity
                            WHEN 'buy'  THEN -price * quantity
                            ELSE 0
                        END
                    ) AS gross,
                    SUM(fee_amount) AS fees
                FROM transactions
                WHERE executed_at >= NOW() - ((:days || ' days')::INTERVAL)
                GROUP BY day
                ORDER BY day DESC
            """),
            {"days": days},
        ).fetchall()

    logger.info("daily_pnl: days=%d returned %d rows", days, len(rows))
    return [
        {
            "day": str(r.day),
            "trades": int(r.trades),
            "gross": round(float(r.gross), 4),
            "fees": round(float(r.fees), 4),
            "net": round(float(r.gross) - float(r.fees), 4),
        }
        for r in rows
    ]
