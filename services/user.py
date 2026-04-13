"""
User service — syncs CoinDCX user profile into user_info table.
Called once on login, not on a schedule.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_user_info

logger = logging.getLogger(__name__)


async def sync_user_info() -> dict:
    """
    Fetch user profile from CoinDCX and upsert into user_info table.
    Returns the raw API response dict.
    """
    logger.info("sync_user_info: starting")
    data = await get_user_info()

    now = datetime.now(timezone.utc)

    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO user_info
                    (coindcx_id, first_name, last_name, email, mobile_number, synced_at)
                VALUES
                    (:coindcx_id, :first_name, :last_name, :email, :mobile_number, :synced_at)
                ON CONFLICT (coindcx_id) DO UPDATE SET
                    first_name    = EXCLUDED.first_name,
                    last_name     = EXCLUDED.last_name,
                    email         = EXCLUDED.email,
                    mobile_number = EXCLUDED.mobile_number,
                    synced_at     = EXCLUDED.synced_at
            """),
            {
                "coindcx_id":    data.get("coindcx_id"),
                "first_name":    data.get("first_name"),
                "last_name":     data.get("last_name"),
                "email":         data.get("email"),
                "mobile_number": data.get("mobile_number"),
                "synced_at":     now,
            },
        )

    logger.info("sync_user_info: done — %s", data.get("coindcx_id"))
    return data
