"""
Limit orders service — syncs pending futures limit orders into the limit_orders table.

Logic:
  - Any position row where inactive_pos_buy or inactive_pos_sell != 0 is a pending order.
  - On each sync, OPEN orders seen in the API are upserted (last_seen_at updated).
  - OPEN orders that no longer appear in the API are marked CANCELLED.
"""
import asyncio
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_positions, get_futures_orders

logger = logging.getLogger(__name__)


async def sync_limit_orders() -> None:
    logger.info("sync_limit_orders: starting")
    try:
        rows, orders = await asyncio.gather(get_positions(), get_futures_orders("open"))

        # Build order detail map keyed by (pair, side) for price enrichment
        order_map: dict[tuple[str, str], dict] = {}
        for o in orders:
            key = (o.get("pair", ""), o.get("side", "").upper())
            order_map[key] = o
        if not isinstance(rows, list):  # type: ignore[redundant-expr]
            logger.warning("sync_limit_orders: unexpected response shape")
            return

        now = datetime.now(timezone.utc)

        # Collect position_id+side keys that are currently open
        open_keys: set[tuple[str, str]] = set()

        with engine.begin() as conn:
            for r in rows:
                buy_qty  = Decimal(str(r.get("inactive_pos_buy",  0)))
                sell_qty = Decimal(str(r.get("inactive_pos_sell", 0)))
                if buy_qty == 0 and sell_qty == 0:
                    continue

                position_id = str(r.get("id", ""))
                for side, qty in [("BUY", buy_qty), ("SELL", sell_qty)]:
                    if qty == 0:
                        continue
                    open_keys.add((position_id, side))
                    pair = r.get("pair", "")
                    odet = order_map.get((pair, side), {})
                    conn.execute(
                        text("""
                            INSERT INTO limit_orders
                                (position_id, pair, side, size, leverage, margin_type,
                                 locked_order_margin, margin_currency, status,
                                 order_id, price, take_profit_price, stop_loss_price,
                                 total_quantity, remaining_quantity,
                                 api_updated_at, first_seen_at, last_seen_at)
                            VALUES
                                (:position_id, :pair, :side, :size, :leverage, :margin_type,
                                 :locked_order_margin, :margin_currency, 'OPEN',
                                 :order_id, :price, :take_profit_price, :stop_loss_price,
                                 :total_quantity, :remaining_quantity,
                                 :api_updated_at, :now, :now)
                            ON CONFLICT (position_id, side) DO UPDATE SET
                                size                = EXCLUDED.size,
                                leverage            = EXCLUDED.leverage,
                                locked_order_margin = EXCLUDED.locked_order_margin,
                                status              = 'OPEN',
                                order_id            = EXCLUDED.order_id,
                                price               = COALESCE(EXCLUDED.price, limit_orders.price),
                                take_profit_price   = COALESCE(EXCLUDED.take_profit_price, limit_orders.take_profit_price),
                                stop_loss_price     = COALESCE(EXCLUDED.stop_loss_price, limit_orders.stop_loss_price),
                                total_quantity      = EXCLUDED.total_quantity,
                                remaining_quantity  = EXCLUDED.remaining_quantity,
                                api_updated_at      = EXCLUDED.api_updated_at,
                                last_seen_at        = EXCLUDED.last_seen_at,
                                closed_at           = NULL
                        """),
                        {
                            "position_id":         position_id,
                            "pair":                pair,
                            "side":                side,
                            "size":                qty,
                            "leverage":            Decimal(str(r.get("leverage", 1))),
                            "margin_type":         r.get("margin_type", "isolated"),
                            "locked_order_margin": Decimal(str(r.get("locked_order_margin", 0))),
                            "margin_currency":     r.get("margin_currency_short_name", "USDT"),
                            "order_id":            odet.get("id"),
                            "price":               Decimal(str(odet["price"])) if odet.get("price") else None,
                            "take_profit_price":   Decimal(str(odet["take_profit_price"])) if odet.get("take_profit_price") else None,
                            "stop_loss_price":     Decimal(str(odet["stop_loss_price"])) if odet.get("stop_loss_price") else None,
                            "total_quantity":      Decimal(str(odet["total_quantity"])) if odet.get("total_quantity") else None,
                            "remaining_quantity":  Decimal(str(odet["remaining_quantity"])) if odet.get("remaining_quantity") else None,
                            "api_updated_at":      r.get("updated_at"),
                            "now":                 now,
                        },
                    )

            # Mark any previously OPEN orders that are no longer in the API as CANCELLED
            if open_keys:
                open_ids   = [k[0] for k in open_keys]
                open_sides = [k[1] for k in open_keys]
                conn.execute(
                    text("""
                        UPDATE limit_orders
                        SET status = 'CANCELLED', closed_at = :now
                        WHERE status = 'OPEN'
                          AND NOT (position_id = ANY(:ids) AND side = ANY(:sides))
                    """),
                    {"now": now, "ids": open_ids, "sides": open_sides},
                )
            else:
                # Nothing open — cancel all
                conn.execute(
                    text("UPDATE limit_orders SET status='CANCELLED', closed_at=:now WHERE status='OPEN'"),
                    {"now": now},
                )

        logger.info("sync_limit_orders: done — %d open orders", len(open_keys))
    except Exception:
        logger.exception("sync_limit_orders: failed")
