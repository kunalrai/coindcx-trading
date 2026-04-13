"""
Instruments service — syncs active USDT futures pairs into active_instruments table.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_active_instruments

logger = logging.getLogger(__name__)


async def sync_active_instruments() -> None:
    """
    Full reconcile of active_instruments table:
    - Upserts all pairs returned by the API
    - Deletes pairs no longer active
    """
    logger.info("sync_active_instruments: starting")
    try:
        pairs = await get_active_instruments(margin_currency="USDT")

        if not pairs:
            logger.warning("sync_active_instruments: API returned empty list, skipping")
            return

        now = datetime.now(timezone.utc)

        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO active_instruments (pair, margin_currency, synced_at)
                    VALUES (:pair, 'USDT', :synced_at)
                    ON CONFLICT (pair) DO UPDATE
                        SET synced_at = EXCLUDED.synced_at
                """),
                [{"pair": p, "synced_at": now} for p in pairs],
            )
            conn.execute(
                text("""
                    DELETE FROM active_instruments
                    WHERE margin_currency = 'USDT'
                      AND pair != ALL(:pairs)
                """),
                {"pairs": pairs},
            )

        logger.info("sync_active_instruments: done — %d pairs synced", len(pairs))

    except Exception:
        logger.exception("sync_active_instruments: failed")
