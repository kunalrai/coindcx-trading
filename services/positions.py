"""
Positions service — syncs open futures positions into the positions table.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_positions

logger = logging.getLogger(__name__)


async def sync_positions() -> None:
    logger.info("sync_positions: starting")
    try:
        rows = await get_positions()
        if not isinstance(rows, list):
            logger.warning("sync_positions: unexpected response shape")
            return

        now = datetime.now(timezone.utc)

        _margin_fields = (
            "active_pos", "inactive_pos_buy", "inactive_pos_sell",
            "locked_margin", "locked_user_margin", "locked_order_margin",
        )

        with engine.begin() as conn:
            for r in rows:
                if not any(Decimal(str(r.get(f, 0))) != 0 for f in _margin_fields):
                    continue  # skip fully-zero / inactive positions
                conn.execute(
                    text("""
                        INSERT INTO positions (
                            position_id, pair, active_pos,
                            inactive_pos_buy, inactive_pos_sell,
                            avg_price, liquidation_price,
                            locked_margin, locked_user_margin, locked_order_margin,
                            maintenance_margin, mark_price, leverage, margin_type,
                            take_profit_trigger, stop_loss_trigger,
                            margin_currency, api_updated_at, synced_at
                        ) VALUES (
                            :position_id, :pair, :active_pos,
                            :inactive_pos_buy, :inactive_pos_sell,
                            :avg_price, :liquidation_price,
                            :locked_margin, :locked_user_margin, :locked_order_margin,
                            :maintenance_margin, :mark_price, :leverage, :margin_type,
                            :take_profit_trigger, :stop_loss_trigger,
                            :margin_currency, :api_updated_at, :synced_at
                        )
                        ON CONFLICT (position_id) DO UPDATE SET
                            active_pos          = EXCLUDED.active_pos,
                            inactive_pos_buy    = EXCLUDED.inactive_pos_buy,
                            inactive_pos_sell   = EXCLUDED.inactive_pos_sell,
                            avg_price           = EXCLUDED.avg_price,
                            liquidation_price   = EXCLUDED.liquidation_price,
                            locked_margin       = EXCLUDED.locked_margin,
                            locked_user_margin  = EXCLUDED.locked_user_margin,
                            locked_order_margin = EXCLUDED.locked_order_margin,
                            maintenance_margin  = EXCLUDED.maintenance_margin,
                            mark_price          = EXCLUDED.mark_price,
                            leverage            = EXCLUDED.leverage,
                            margin_type         = EXCLUDED.margin_type,
                            take_profit_trigger = EXCLUDED.take_profit_trigger,
                            stop_loss_trigger   = EXCLUDED.stop_loss_trigger,
                            api_updated_at      = EXCLUDED.api_updated_at,
                            synced_at           = EXCLUDED.synced_at
                    """),
                    {
                        "position_id":        str(r.get("id", "")),
                        "pair":               r.get("pair", ""),
                        "active_pos":         Decimal(str(r.get("active_pos", 0))),
                        "inactive_pos_buy":   Decimal(str(r.get("inactive_pos_buy", 0))),
                        "inactive_pos_sell":  Decimal(str(r.get("inactive_pos_sell", 0))),
                        "avg_price":          Decimal(str(r.get("avg_price", 0))),
                        "liquidation_price":  Decimal(str(r.get("liquidation_price", 0))),
                        "locked_margin":      Decimal(str(r.get("locked_margin", 0))),
                        "locked_user_margin": Decimal(str(r.get("locked_user_margin", 0))),
                        "locked_order_margin":Decimal(str(r.get("locked_order_margin", 0))),
                        "maintenance_margin": Decimal(str(r.get("maintenance_margin", 0))),
                        "mark_price":         Decimal(str(r.get("mark_price", 0))),
                        "leverage":           Decimal(str(r.get("leverage", 1))),
                        "margin_type":        r.get("margin_type", "isolated"),
                        "take_profit_trigger":Decimal(str(r.get("take_profit_trigger", 0))),
                        "stop_loss_trigger":  Decimal(str(r.get("stop_loss_trigger", 0))),
                        "margin_currency":    r.get("margin_currency", "USDT"),
                        "api_updated_at":     r.get("updated_at"),
                        "synced_at":          now,
                    },
                )

        active_count = sum(
            1 for r in rows
            if any(Decimal(str(r.get(f, 0))) != 0 for f in _margin_fields)
        )
        logger.info("sync_positions: done — %d/%d rows saved (skipped %d zero rows)",
                    active_count, len(rows), len(rows) - active_count)
    except Exception:
        logger.exception("sync_positions: failed")
