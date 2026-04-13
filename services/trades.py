"""
Trades service — syncs futures trade history into the transactions table.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_trades

logger = logging.getLogger(__name__)


async def sync_trades() -> None:
    logger.info("sync_trades: starting")
    try:
        rows = await get_trades()
        if not isinstance(rows, list):
            logger.warning("sync_trades: unexpected response shape")
            return

        with engine.begin() as conn:
            for r in rows:
                executed_at = datetime.fromtimestamp(
                    r["created_at"] / 1000, tz=timezone.utc
                ) if r.get("created_at") else datetime.now(timezone.utc)

                conn.execute(
                    text("""
                        INSERT INTO transactions (
                            fill_id, order_id, pair, side,
                            price, quantity, fee_amount, is_maker,
                            settlement_price, margin_currency, executed_at
                        ) VALUES (
                            :fill_id, :order_id, :pair, :side,
                            :price, :quantity, :fee_amount, :is_maker,
                            :settlement_price, :margin_currency, :executed_at
                        )
                        ON CONFLICT (fill_id) DO NOTHING
                    """),
                    {
                        "fill_id":          str(r.get("id", "")),
                        "order_id":         str(r.get("order_id", "")),
                        "pair":             r.get("pair", ""),
                        "side":             r.get("side", ""),
                        "price":            Decimal(str(r.get("price", 0))),
                        "quantity":         Decimal(str(r.get("quantity", 0))),
                        "fee_amount":       Decimal(str(r.get("fee_amount", 0))),
                        "is_maker":         bool(r.get("is_maker", False)),
                        "settlement_price": Decimal(str(r.get("settlement_price", 1))),
                        "margin_currency":  r.get("margin_currency", "USDT"),
                        "executed_at":      executed_at,
                    },
                )

        logger.info("sync_trades: done — %d rows", len(rows))
    except Exception:
        logger.exception("sync_trades: failed")
