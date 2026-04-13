"""
Wallet transactions service — syncs futures wallet transactions into the transactions table.
These are funding, deposits, withdrawals etc. — stored with type='FUTURES_WALLET'.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_futures_wallet_transactions

logger = logging.getLogger(__name__)


async def sync_wallet_transactions() -> None:
    logger.info("sync_wallet_transactions: starting")
    try:
        rows = await get_futures_wallet_transactions()
        if not isinstance(rows, list):
            logger.warning("sync_wallet_transactions: unexpected response shape — %s", type(rows))
            return

        saved = 0
        with engine.begin() as conn:
            for r in rows:
                # Derive executed_at from whatever timestamp field the API provides
                ts = r.get("created_at") or r.get("timestamp") or r.get("updated_at")
                if ts:
                    executed_at = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
                else:
                    executed_at = datetime.now(timezone.utc)

                result = conn.execute(
                    text("""
                        INSERT INTO transactions (
                            fill_id, order_id, pair, side,
                            price, quantity, fee_amount, is_maker,
                            settlement_price, margin_currency, executed_at, type
                        ) VALUES (
                            :fill_id, :order_id, :pair, :side,
                            :price, :quantity, :fee_amount, :is_maker,
                            :settlement_price, :margin_currency, :executed_at, :type
                        )
                        ON CONFLICT (fill_id) DO NOTHING
                    """),
                    {
                        "fill_id":          str(r.get("id", r.get("transaction_id", ""))),
                        "order_id":         str(r.get("order_id", "")),
                        "pair":             r.get("pair", r.get("symbol", "")),
                        "side":             r.get("side", r.get("transaction_type", "")),
                        "price":            Decimal(str(r.get("price", 0))),
                        "quantity":         Decimal(str(r.get("quantity", r.get("amount", 0)))),
                        "fee_amount":       Decimal(str(r.get("fee_amount", r.get("fee", 0)))),
                        "is_maker":         bool(r.get("is_maker", False)),
                        "settlement_price": Decimal(str(r.get("settlement_price", 1))),
                        "margin_currency":  r.get("margin_currency", r.get("currency", "USDT")),
                        "executed_at":      executed_at,
                        "type":             "FUTURES_WALLET",
                    },
                )
                saved += result.rowcount

        logger.info("sync_wallet_transactions: done — %d/%d new rows", saved, len(rows))
    except Exception:
        logger.exception("sync_wallet_transactions: failed")
