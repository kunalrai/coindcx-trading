"""
Conversions service — syncs currency conversion rates into the currency_conversions table.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_conversions

logger = logging.getLogger(__name__)


async def sync_conversions() -> None:
    logger.info("sync_conversions: starting")
    try:
        rows = await get_conversions()
        if not isinstance(rows, list):
            logger.warning("sync_conversions: unexpected response shape — %s", type(rows))
            return

        now = datetime.now(timezone.utc)
        saved = 0

        with engine.begin() as conn:
            for r in rows:
                # API field names logged to log file — map common variants
                from_cur = r.get("from_currency") or r.get("base_currency") or r.get("from") or ""
                to_cur   = r.get("to_currency")   or r.get("quote_currency") or r.get("to")   or ""
                rate     = Decimal(str(r.get("conversion_rate") or r.get("rate") or r.get("value") or 0))

                if not from_cur or not to_cur or rate == 0:
                    continue

                result = conn.execute(
                    text("""
                        INSERT INTO currency_conversions (from_currency, to_currency, rate, captured_at)
                        VALUES (:from_currency, :to_currency, :rate, :captured_at)
                        ON CONFLICT (from_currency, to_currency, captured_at) DO NOTHING
                    """),
                    {
                        "from_currency": from_cur,
                        "to_currency":   to_cur,
                        "rate":          rate,
                        "captured_at":   now,
                    },
                )
                saved += result.rowcount

        logger.info("sync_conversions: done — %d/%d rows saved", saved, len(rows))
    except Exception:
        logger.exception("sync_conversions: failed")
