"""
Trading routes.
GET /api/orders          — live open futures orders (with limit price, TP, SL)
GET /api/candles/{pair}  — OHLCV candles from CoinDCX public futures API
"""
import logging
import time

import httpx
from fastapi import APIRouter, HTTPException, Query

from services.coindcx import get_futures_orders

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["trading"])

CANDLES_URL = "https://public.coindcx.com/market_data/candlesticks"

# UI interval label → (resolution in minutes, seconds per bar)
_INTERVAL_MAP = {
    "1m":  (1,     60),
    "5m":  (5,     300),
    "15m": (15,    900),
    "30m": (30,    1_800),
    "1h":  (60,    3_600),
    "4h":  (240,   14_400),
    "8h":  (480,   28_800),
    "1d":  (1440,  86_400),
    "1w":  (10080, 604_800),
    "1M":  (43200, 2_592_000),
}


@router.get("/orders")
async def list_orders(status: str = "open"):
    try:
        orders = await get_futures_orders(status)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return orders


@router.get("/candles/{pair}")
async def candles(
    pair: str,
    interval: str = Query(default="1h"),
    limit: int    = Query(default=500, ge=1, le=1000),
):
    """
    Proxy OHLCV from CoinDCX public futures candlestick API.
    pair format: B-ETH_USDT  (passed as-is to CoinDCX)
    """
    resolution, bar_seconds = _INTERVAL_MAP.get(interval, (60, 3_600))

    now = int(time.time())
    frm = now - bar_seconds * limit

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                CANDLES_URL,
                params={
                    "pair":       pair,
                    "from":       frm,
                    "to":         now,
                    "resolution": resolution,
                    "pcode":      "f",
                },
            )
            resp.raise_for_status()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinDCX candles error: {exc}") from exc

    body = resp.json()
    if body.get("s") != "ok":
        raise HTTPException(status_code=502, detail=f"CoinDCX candles error: {body}")

    candles_out = [
        {
            "time":   int(k["time"]) // 1000,   # ms → seconds for lightweight-charts
            "open":   float(k["open"]),
            "high":   float(k["high"]),
            "low":    float(k["low"]),
            "close":  float(k["close"]),
            "volume": float(k["volume"]),
        }
        for k in body.get("data", [])
    ]
    return candles_out
