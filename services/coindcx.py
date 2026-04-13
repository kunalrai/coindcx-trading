"""
CoinDCX HTTP client.
All API calls go through this module — public and authenticated.
Authenticated calls use HMAC-SHA256 (API key + secret from env).
"""
import hashlib
import hmac
import json
import logging
import os
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

# File logger for raw API responses
_log_dir = Path(__file__).resolve().parent.parent / "log"
_log_dir.mkdir(exist_ok=True)


def _route_logger(route: str) -> logging.Logger:
    """Return a logger that writes to log/<last_segment>.log."""
    filename = route.rstrip("/").rsplit("/", 1)[-1] + ".log"
    name = f"coindcx.api.{filename}"
    logger = logging.getLogger(name)
    if not logger.handlers:
        fh = RotatingFileHandler(
            _log_dir / filename, maxBytes=5 * 1024 * 1024, backupCount=1
        )
        fh.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(fh)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False
    return logger

import httpx
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://api.coindcx.com"

# Shared route logger — same logger as app.py's "routes" logger
_routes_log = logging.getLogger("routes")


def _log_exchange(method: str, path: str, status: int, ms: float) -> None:
    """Log an outbound CoinDCX API call to routes.log."""
    _routes_log.info("  ↳ EXCHANGE %s %s %d %.1fms", method.upper(), path, status, ms)


def _auth_headers(payload: dict) -> dict:
    """Return headers required for authenticated CoinDCX endpoints."""
    api_key = os.environ["COINDCX_API_KEY"]
    api_secret = os.environ["COINDCX_API_SECRET"]
    body = json.dumps(payload, separators=(",", ":"))
    signature = hmac.new(
        api_secret.encode(), body.encode(), hashlib.sha256
    ).hexdigest()
    return {
        "Content-Type": "application/json",
        "X-AUTH-APIKEY": api_key,
        "X-AUTH-SIGNATURE": signature,
    }


# ---------------------------------------------------------------------------
# Public endpoints
# ---------------------------------------------------------------------------

async def get_active_instruments(margin_currency: str = "USDT") -> list[str]:
    """Returns list of active futures pair names for the given margin currency."""
    path = "/exchange/v1/derivatives/futures/data/active_instruments"
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.get(
            f"{BASE_URL}{path}",
            params={"margin_currency_short_name[]": margin_currency},
        )
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("GET", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data


# ---------------------------------------------------------------------------
# Authenticated endpoints
# ---------------------------------------------------------------------------

async def get_user_info() -> dict:
    """POST /exchange/v1/users/info — returns user profile."""
    path = "/exchange/v1/users/info"
    payload = {"timestamp": int(time.time() * 1000)}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.post(f"{BASE_URL}{path}", headers=_auth_headers(payload), json=payload)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("POST", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data


async def get_balances() -> list[dict]:
    """POST /exchange/v1/users/balances — returns all asset balances."""
    path = "/exchange/v1/users/balances"
    payload = {"timestamp": int(time.time() * 1000)}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.post(f"{BASE_URL}{path}", headers=_auth_headers(payload), json=payload)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("POST", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data


async def get_futures_wallet() -> dict:
    """GET /exchange/v1/derivatives/futures/wallets — returns futures wallet balance.

    CoinDCX quirk: this is a GET endpoint that requires the HMAC-signed JSON
    body to be sent as request *content* (not as query params).  Sending it as
    params produces a 401.
    """
    path = "/exchange/v1/derivatives/futures/wallets"
    payload = {"timestamp": int(time.time() * 1000)}
    body = json.dumps(payload, separators=(",", ":"))
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.request(
            "GET", f"{BASE_URL}{path}",
            headers=_auth_headers(payload),
            content=body,
        )
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("GET", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data


async def get_futures_wallet_transactions(page: int = 1, size: int = 1000) -> list[dict]:
    """GET /exchange/v1/derivatives/futures/wallets/transactions — returns futures wallet transaction history."""
    path = "/exchange/v1/derivatives/futures/wallets/transactions"
    payload = {"page": page, "size": size}
    body = json.dumps(payload, separators=(",", ":"))
    async with httpx.AsyncClient(timeout=30) as client:
        t0 = time.perf_counter()
        resp = await client.request(
            "GET", f"{BASE_URL}{path}",
            headers=_auth_headers(payload),
            content=body,
        )
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("GET", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data if isinstance(data, list) else data.get("data", data)


async def get_positions() -> list[dict]:
    """POST /exchange/v1/derivatives/futures/positions — returns open futures positions."""
    path = "/exchange/v1/derivatives/futures/positions"
    payload = {"timestamp": int(time.time() * 1000)}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.post(f"{BASE_URL}{path}", headers=_auth_headers(payload), json=payload)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("POST", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data


async def get_trades(from_id: str | None = None) -> list[dict]:
    """POST /exchange/v1/derivatives/futures/trades — returns trade history."""
    path = "/exchange/v1/derivatives/futures/trades"
    payload: dict = {"timestamp": int(time.time() * 1000), "limit": 500}
    if from_id:
        payload["from_id"] = from_id
    async with httpx.AsyncClient(timeout=30) as client:
        t0 = time.perf_counter()
        resp = await client.post(f"{BASE_URL}{path}", headers=_auth_headers(payload), json=payload)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("POST", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data


async def get_futures_orders(status: str = "open") -> list[dict]:
    """POST /exchange/v1/derivatives/futures/orders — returns futures orders filtered by status."""
    path = "/exchange/v1/derivatives/futures/orders"
    payload = {"timestamp": int(time.time() * 1000)}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.post(
            f"{BASE_URL}{path}",
            headers=_auth_headers(payload),
            json=payload,
        )
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("POST", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        if status:
            data = [o for o in data if o.get("status") == status]
        return data


async def get_conversions() -> list[dict]:
    """POST /api/v1/derivatives/futures/data/conversions — returns currency conversion rates."""
    path = "/api/v1/derivatives/futures/data/conversions"
    payload = {"timestamp": int(time.time() * 1000)}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.post(f"{BASE_URL}{path}", headers=_auth_headers(payload), json=payload)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("POST", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))
        return data if isinstance(data, list) else [data]


async def get_candles(pair: str, interval: str, limit: int = 50) -> list[dict]:
    """GET https://public.coindcx.com/market_data/candlesticks — OHLCV history.

    pair     — CoinDCX pair, e.g. B-BTC_USDT
    interval — e.g. '1h', '1d'
    limit    — number of candles to return (max 500)

    Returns list of dicts: {open_time (seconds), open, high, low, close, volume}
    sorted oldest-first.
    """
    # Map interval label to resolution in minutes and bar duration in seconds
    _interval_map = {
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
    resolution, bar_seconds = _interval_map.get(interval, (60, 3_600))
    now = int(time.time())
    frm = now - bar_seconds * limit

    url = "https://public.coindcx.com/market_data/candlesticks"
    path = "/market_data/candlesticks"  # for logging
    params = {"pair": pair, "from": frm, "to": now, "resolution": resolution, "pcode": "f"}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.get(url, params=params)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("GET", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))

    # Response shape: {"s": "ok", "data": [{time (ms), open, high, low, close, volume}]}
    raw = data.get("data", data) if isinstance(data, dict) else data
    candles = []
    for k in raw:
        open_time = int(k.get("open_time", k.get("time", 0)))
        if open_time > 1_700_000_000_000:   # milliseconds → seconds
            open_time = open_time // 1000
        candles.append({
            "open_time": open_time,
            "open":      float(k["open"]),
            "high":      float(k["high"]),
            "low":       float(k["low"]),
            "close":     float(k["close"]),
            "volume":    float(k.get("volume", k.get("base_currency_volume", 0))),
        })
    # Ensure oldest-first order
    candles.sort(key=lambda c: c["open_time"])
    return candles
