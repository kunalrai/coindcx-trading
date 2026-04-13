"""
CoinDCX real-time socket client — futures balance / order / position updates.

Flow:
  1. Fetch coindcx_id from /exchange/v1/users/info
  2. Connect to wss://stream.coindcx.com (Socket.IO)
  3. Join:  coindcxfutures@<coindcx_id>  (futures events)
           coindcx@<coindcx_id>          (spot balance events)
  4. Listen on those exact event names and broadcast to registered
     FastAPI WebSocket clients.
"""
import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Any

import socketio

from services.coindcx import get_user_info

logger = logging.getLogger(__name__)

STREAM_URL = "wss://stream.coindcx.com"

# Registered frontend WebSocket connections
_ws_clients: set = set()

# Most-recent payload per type (delivered immediately to new subscribers)
_latest: dict[str, Any] = {}

# Module-level sio instance — re-created on each run() call so reconnects are clean
_sio: socketio.AsyncClient | None = None


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def get_latest() -> dict:
    return _latest.copy()


def register(ws) -> None:
    _ws_clients.add(ws)


def unregister(ws) -> None:
    _ws_clients.discard(ws)


# ---------------------------------------------------------------------------
# Broadcast helper
# ---------------------------------------------------------------------------

async def _broadcast(payload: dict) -> None:
    dead: set = set()
    for ws in list(_ws_clients):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.add(ws)
    _ws_clients -= dead


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

async def run() -> None:
    """Connect and maintain the socket; auto-reconnects on failure."""
    global _sio

    while True:
        try:
            # Resolve user's coindcx_id so we can subscribe to the right channels
            user_info  = await get_user_info()
            coindcx_id = user_info.get("coindcx_id", "")
            if not coindcx_id:
                logger.error("Could not resolve coindcx_id — balance socket not started")
                return

            futures_channel = f"coindcxfutures@{coindcx_id}"
            spot_channel    = f"coindcx@{coindcx_id}"

            logger.info("Starting balance socket (futures channel: %s)", futures_channel)

            _sio = socketio.AsyncClient(logger=False, engineio_logger=False, reconnection=False)

            @_sio.event
            async def connect():
                logger.info("Balance socket connected — joining private channels")
                api_key    = os.environ["COINDCX_API_KEY"]
                api_secret = os.environ["COINDCX_API_SECRET"]
                timestamp  = int(time.time() * 1000)
                body       = json.dumps({"timestamp": timestamp}, separators=(",", ":"))
                signature  = hmac.new(api_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
                auth = {
                    "authToken": api_key,
                    "signature": signature,
                    "timestamp": timestamp,
                }
                await _sio.emit("join", {"channelName": futures_channel, **auth})
                await _sio.emit("join", {"channelName": spot_channel,    **auth})
                logger.info("Joined: %s  |  %s", futures_channel, spot_channel)

            @_sio.event
            async def disconnect():
                logger.warning("Balance socket disconnected")

            # Futures private channel — carries position updates, order fills, margin changes
            @_sio.on(futures_channel)
            async def on_futures(data):
                logger.debug("Futures event: %s", data)
                payload = {"type": "futures", "data": data}
                _latest["futures"] = payload
                await _broadcast(payload)

            # Spot private channel — carries wallet / balance updates
            @_sio.on(spot_channel)
            async def on_spot(data):
                logger.debug("Spot event: %s", data)
                payload = {"type": "balance", "data": data}
                _latest["balance"] = payload
                await _broadcast(payload)

            await _sio.connect(STREAM_URL, transports=["websocket"])
            await _sio.wait()

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Balance socket error: %s — reconnecting in 5 s", exc)
            await asyncio.sleep(5)

    if _sio and _sio.connected:
        await _sio.disconnect()


async def stop() -> None:
    global _sio
    if _sio and _sio.connected:
        await _sio.disconnect()
