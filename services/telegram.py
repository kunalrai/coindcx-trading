"""
Telegram notification helper.
Reads bot_token and chat_id from the settings table at call time
so changes in the UI take effect immediately without a restart.
"""
import logging

import httpx
from sqlalchemy import text

from db.session import engine

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"


def _load_telegram_config() -> tuple[str | None, str | None]:
    """Return (bot_token, chat_id) from settings table, or (None, None) if not set."""
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT key, value FROM settings WHERE key IN ('telegram_bot_token', 'telegram_chat_id')")
        ).fetchall()
    config = {r.key: r.value for r in rows}
    return config.get("telegram_bot_token"), config.get("telegram_chat_id")


async def send_telegram_message(text_body: str) -> bool:
    """Send a message to the configured Telegram chat.

    Returns True if sent successfully, False otherwise.
    Does NOT raise — caller should handle gracefully.
    """
    bot_token, chat_id = _load_telegram_config()
    if not bot_token or not chat_id:
        logger.warning("Telegram not configured — skipping notification")
        return False

    url = f"{TELEGRAM_API}/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text_body, "parse_mode": "HTML"}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            logger.info("Telegram message sent to chat_id=%s", chat_id)
            return True
    except Exception as exc:
        logger.error("Telegram send failed: %s", exc)
        return False


async def send_test_telegram_message() -> bool:
    """Send a test message to verify Telegram config."""
    return await send_telegram_message("✅ CoinDCX Signal Bot connected successfully!")
