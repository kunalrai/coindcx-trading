"""
WebSocket endpoint for CoinDCX candlestick market data.

GET /ws/candles

Protocol (JSON messages):
  Client → Server:
    { "action": "subscribe",   "channel": "B-ETH_USDT_1h" }
    { "action": "unsubscribe", "channel": "B-ETH_USDT_1h" }

  Server → Client:
    { "type": "candlestick", "channel": "B-ETH_USDT_1h", "data": { ...CoinDCX fields... } }
    { "type": "snapshot",    "channel": "B-ETH_USDT_1h", "data": { ...latest cached... } }
"""
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from services import market_socket

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ws_market"])


@router.websocket("/ws/candles")
async def ws_candles(ws: WebSocket):
    await ws.accept()
    market_socket.register(ws)
    client_channels: set[str] = set()

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except Exception:
                continue

            action  = msg.get("action")
            channel = msg.get("channel", "").strip()
            if not channel:
                continue

            if action == "subscribe":
                client_channels.add(channel)
                await market_socket.subscribe_channel(channel)
                # Send cached snapshot immediately if available
                latest = market_socket.get_latest(channel)
                if latest:
                    await ws.send_json({**latest, "type": "snapshot"})

            elif action == "unsubscribe":
                client_channels.discard(channel)
                await market_socket.unsubscribe_channel(channel)

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("ws_candles client error: %s", exc)
    finally:
        market_socket.unregister(ws)
