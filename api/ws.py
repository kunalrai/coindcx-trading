"""
WebSocket routes.
  /ws/balance  — real-time balance updates from CoinDCX futures socket
"""
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from services import balance_socket

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/balance")
async def balance_ws(websocket: WebSocket):
    await websocket.accept()
    balance_socket.register(websocket)
    try:
        # Send the last-known balance immediately so the UI isn't blank on load
        latest = balance_socket.get_latest()
        if latest:
            await websocket.send_json(latest)
        # Hold the connection open; the socket client pushes to us
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        balance_socket.unregister(websocket)
