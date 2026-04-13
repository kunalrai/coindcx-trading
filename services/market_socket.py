"""
CoinDCX market data socket — public candlestick streams.

Channel format : {pair}_{interval}  e.g.  B-ETH_USDT_1h
Event listened : candlestick

Usage:
  - Frontend WS clients register via register() / unregister()
  - subscribe_channel() / unsubscribe_channel() manage CoinDCX joins
  - run() maintains the socket.io connection with auto-reconnect
"""
import asyncio
import json
import logging
from typing import Any

import socketio

logger = logging.getLogger(__name__)

STREAM_URL = "wss://stream.coindcx.com"

# Registered frontend WebSocket connections
_ws_clients: set = set()

# Currently joined CoinDCX channels
_subscribed_channels: set[str] = set()

# Cache: channel → latest candlestick payload
_latest: dict[str, Any] = {}

# Module-level sio — replaced on each reconnect
_sio: socketio.AsyncClient | None = None
_connected = False


# ---------------------------------------------------------------------------
# Public API (called from ws_market.py)
# ---------------------------------------------------------------------------

def register(ws) -> None:
    _ws_clients.add(ws)


def unregister(ws) -> None:
    _ws_clients.discard(ws)


def get_latest(channel: str) -> dict | None:
    return _latest.get(channel)


def get_all_latest() -> dict:
    return dict(_latest)


async def subscribe_channel(channel: str) -> None:
    """Ask CoinDCX to start streaming this channel (if not already joined).
    channel is the logical name e.g. B-ETH_USDT_1h.
    CoinDCX requires the -futures suffix when joining.
    """
    _subscribed_channels.add(channel)
    if _connected and _sio:
        coindcx_channel = channel if channel.endswith("-futures") else f"{channel}-futures"
        try:
            await _sio.emit("join", {"channelName": coindcx_channel})
            logger.info("market_socket: joined channel %s", coindcx_channel)
        except Exception as exc:
            logger.warning("market_socket: join %s failed: %s", coindcx_channel, exc)


async def unsubscribe_channel(channel: str) -> None:
    _subscribed_channels.discard(channel)
    # CoinDCX has no 'leave' command — just stop forwarding


# ---------------------------------------------------------------------------
# Broadcast to all registered frontend WS clients
# ---------------------------------------------------------------------------

async def _broadcast(payload: dict) -> None:
    dead: set = set()
    for ws in list(_ws_clients):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.add(ws)
    _ws_clients.difference_update(dead)


# ---------------------------------------------------------------------------
# Socket lifecycle
# ---------------------------------------------------------------------------

async def run() -> None:
    """Connect to CoinDCX and maintain the candlestick socket indefinitely."""
    global _sio, _connected

    while True:
        try:
            _sio = socketio.AsyncClient(logger=False, engineio_logger=False, reconnection=False)
            _connected = False

            @_sio.event
            async def connect():
                global _connected
                _connected = True
                logger.info("market_socket: connected — joining %d channels", len(_subscribed_channels))
                for ch in list(_subscribed_channels):
                    coindcx_ch = ch if ch.endswith("-futures") else f"{ch}-futures"
                    await _sio.emit("join", {"channelName": coindcx_ch})

            @_sio.event
            async def disconnect():
                global _connected
                _connected = False
                logger.warning("market_socket: disconnected")

            @_sio.on("candlestick")
            async def on_candlestick(data):
                try:
                    # CoinDCX sends data["data"] as a double-encoded JSON string
                    inner_str = data.get("data", "{}")
                    inner = json.loads(inner_str) if isinstance(inner_str, str) else inner_str

                    # inner["channel"] = "B-ETH_USDT_1h-futures" → strip suffix
                    raw_channel = inner.get("channel", "")
                    channel     = raw_channel.replace("-futures", "")

                    # inner["data"] is the candle array; take the latest
                    candles = inner.get("data", [])
                    if not candles:
                        return
                    candle_data = candles[-1]

                    payload = {"type": "candlestick", "channel": channel, "data": candle_data}
                    _latest[channel] = payload
                    await _broadcast(payload)
                except Exception as exc:
                    logger.warning("market_socket: candlestick parse error: %s", exc)

            await _sio.connect(STREAM_URL, transports=["websocket"])
            await _sio.wait()

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("market_socket error: %s — reconnecting in 5s", exc)
            await asyncio.sleep(5)

    if _sio and _sio.connected:
        await _sio.disconnect()


async def stop() -> None:
    global _sio
    if _sio and _sio.connected:
        await _sio.disconnect()
