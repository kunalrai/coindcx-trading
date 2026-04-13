# EMA Pullback Long Signal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an automated hourly signal checker that detects EMA pullback long setups on BTC, ETH, SOL and fires a Telegram alert + saves to DB when conditions are met.

**Architecture:** A new `SignalChecker` service runs every hour via APScheduler. It fetches daily candles (uptrend filter) and 1h candles (entry signal + volume filter) from CoinDCX REST API for each of the 3 pairs. On a valid signal it writes a row to `strategy_alerts` and sends a Telegram message via the bot token stored in the `settings` table.

**Tech Stack:** Python/FastAPI backend (httpx for HTTP, SQLAlchemy raw SQL via `text()`, APScheduler); Vue 3 + Tailwind CSS frontend; PostgreSQL; Telegram Bot API (no new Python package — plain httpx POST).

---

## File Map

| Action | Path | Responsibility |
|--------|------|---------------|
| Create | `migrations/versions/c3d4e5f6a7b8_add_strategy_alerts_table.py` | DB migration for `strategy_alerts` table |
| Create | `services/telegram.py` | Send a message via Telegram Bot API |
| Modify | `services/coindcx.py` | Add `get_candles(pair, interval, limit)` |
| Create | `services/signal_checker.py` | EMA calculation + 3-condition signal logic |
| Modify | `scheduler.py` | Register hourly signal checker job |
| Create | `api/alerts.py` | GET /api/alerts, GET /api/alerts/unread-count, POST /api/alerts/mark-read |
| Modify | `app.py` | Include alerts router |
| Modify | `frontend/src/views/Settings.vue` | Add Telegram section (bot token + chat ID + test button) |
| Create | `frontend/src/views/Alerts.vue` | Alerts list page |
| Modify | `frontend/src/router/index.js` | Add `/alerts` route |
| Modify | `frontend/src/App.vue` | Add Alerts nav item + bell icon with unread badge |
| Create | `tests/test_signal_checker.py` | Unit tests for EMA + signal conditions |
| Modify | `pyproject.toml` | Add pytest dev dependency |

---

## Task 1: Add pytest and create test scaffolding

**Files:**
- Modify: `pyproject.toml`
- Create: `tests/__init__.py`
- Create: `tests/test_signal_checker.py`

- [ ] **Step 1: Add pytest to pyproject.toml**

In `pyproject.toml`, add after the `dependencies` block:

```toml
[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
]
```

- [ ] **Step 2: Install pytest**

```bash
uv pip install pytest
```

Expected: pytest installs successfully.

- [ ] **Step 3: Create tests directory**

```bash
mkdir tests
```

- [ ] **Step 4: Create `tests/__init__.py`**

Create empty file `tests/__init__.py`.

- [ ] **Step 5: Write failing tests for EMA calculation**

Create `tests/test_signal_checker.py`:

```python
"""Unit tests for signal_checker — EMA calculation and signal conditions."""
import pytest


# ── EMA tests ─────────────────────────────────────────────────────────────────

def calc_ema(closes: list[float], period: int) -> list[float]:
    """Import target — pulled from services.signal_checker after it exists."""
    from services.signal_checker import calc_ema as _calc_ema
    return _calc_ema(closes, period)


def test_ema_single_value():
    result = calc_ema([100.0], 9)
    assert result == [100.0]


def test_ema_length_matches_input():
    closes = [float(i) for i in range(1, 31)]
    result = calc_ema(closes, 9)
    assert len(result) == 30


def test_ema_first_value_equals_first_close():
    closes = [50.0, 60.0, 70.0]
    result = calc_ema(closes, 9)
    assert result[0] == 50.0


def test_ema_rises_with_increasing_prices():
    closes = [float(i) for i in range(1, 21)]
    result = calc_ema(closes, 9)
    assert result[-1] > result[0]


def test_ema_period_9_last_value():
    # Manually verify: with k=2/10=0.2 over 3 values starting at 100
    closes = [100.0, 110.0, 120.0]
    result = calc_ema(closes, 9)
    # ema[0] = 100, ema[1] = 110*0.2 + 100*0.8 = 102, ema[2] = 120*0.2 + 102*0.8 = 105.6
    assert abs(result[2] - 105.6) < 0.0001


# ── Signal condition tests ────────────────────────────────────────────────────

def make_candle(open_, high, low, close, volume=1000.0):
    return {"open": open_, "high": high, "low": low, "close": close, "volume": volume}


def check_signal(daily_candles, hourly_candles):
    from services.signal_checker import check_ema_pullback_signal
    return check_ema_pullback_signal(daily_candles, hourly_candles)


def _rising_candles(n, start=100.0, step=1.0):
    """n candles with steadily rising close prices."""
    candles = []
    for i in range(n):
        c = start + i * step
        candles.append(make_candle(c - 0.5, c + 0.5, c - 1.0, c))
    return candles


def test_signal_fires_on_valid_setup():
    # 30 daily rising candles → EMA9 > EMA15 (uptrend)
    daily = _rising_candles(30, start=80000.0, step=100.0)

    # 50 hourly candles rising, last candle dips to EMA then closes back above
    hourly = _rising_candles(49, start=83000.0, step=10.0)
    # Last candle: low touches below EMA (~83490), closes above
    ema9_approx = 83400.0  # approximate — actual value computed inside
    last = make_candle(
        open_=83450.0,
        high=83500.0,
        low=83350.0,   # dips below EMA9 approximation
        close=83480.0,  # closes above EMA9 approximation
        volume=5000.0,  # well above avg of 1000
    )
    hourly.append(last)

    result = check_ema_pullback_signal(daily, hourly)
    assert result is not None
    assert result["signal"] == "EMA_PULLBACK_LONG"


def test_signal_skipped_when_downtrend():
    # Daily candles falling → EMA9 < EMA15 → no signal
    daily = _rising_candles(30, start=90000.0, step=-200.0)  # falling
    hourly = _rising_candles(50, start=83000.0, step=10.0)
    result = check_ema_pullback_signal(daily, hourly)
    assert result is None


def test_signal_skipped_when_no_bounce():
    # Uptrend daily, but last 1h candle closes below EMA (no bounce)
    daily = _rising_candles(30, start=80000.0, step=100.0)
    hourly = _rising_candles(49, start=83000.0, step=10.0)
    # Last candle closes below EMA (stays below — no bounce)
    last = make_candle(83000.0, 83050.0, 82800.0, 82900.0, volume=5000.0)
    hourly.append(last)
    result = check_ema_pullback_signal(daily, hourly)
    assert result is None


def test_signal_skipped_when_low_volume():
    daily = _rising_candles(30, start=80000.0, step=100.0)
    hourly = _rising_candles(49, start=83000.0, step=10.0, )
    # Last candle: valid bounce but very low volume (below average)
    last = make_candle(83450.0, 83500.0, 83350.0, 83480.0, volume=10.0)
    hourly.append(last)
    result = check_ema_pullback_signal(daily, hourly)
    assert result is None


def _rising_candles(n, start=100.0, step=1.0):
    candles = []
    for i in range(n):
        c = start + i * step
        candles.append(make_candle(c - 0.5, c + 0.5, c - 1.0, c))
    return candles
```

- [ ] **Step 6: Run tests to confirm they fail**

```bash
python -m pytest tests/test_signal_checker.py -v
```

Expected: ImportError on `services.signal_checker` — all tests fail. This confirms the tests are wired correctly.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml tests/
git commit -m "test: scaffold signal checker unit tests (all failing)"
```

---

## Task 2: DB migration — strategy_alerts table

**Files:**
- Create: `migrations/versions/c3d4e5f6a7b8_add_strategy_alerts_table.py`

- [ ] **Step 1: Find the current head revision**

```bash
grep "revision:" migrations/versions/b2c3d4e5f6a7_add_order_prices_to_limit_orders.py
```

Expected output contains: `revision: str = 'b2c3d4e5f6a7'`

- [ ] **Step 2: Create migration file**

Create `migrations/versions/c3d4e5f6a7b8_add_strategy_alerts_table.py`:

```python
"""add_strategy_alerts_table

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-04-13

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'strategy_alerts',
        sa.Column('id',           sa.Integer,                 primary_key=True),
        sa.Column('pair',         sa.String(32),              nullable=False),
        sa.Column('signal',       sa.String(32),              nullable=False),  # EMA_PULLBACK_LONG
        sa.Column('timeframe',    sa.String(8),               nullable=False),  # 1h
        sa.Column('price',        sa.Numeric(20, 8),          nullable=False),
        sa.Column('ema9_1h',      sa.Numeric(20, 8),          nullable=False),
        sa.Column('ema15_1h',     sa.Numeric(20, 8),          nullable=False),
        sa.Column('volume_ratio', sa.Numeric(10, 4),          nullable=False),
        sa.Column('fired_at',     sa.DateTime(timezone=True), nullable=False),
        sa.Column('notified',     sa.Boolean,                 nullable=False, server_default='false'),
    )
    op.create_index('ix_strategy_alerts_fired_at', 'strategy_alerts', ['fired_at'])
    op.create_index('ix_strategy_alerts_pair',     'strategy_alerts', ['pair'])


def downgrade() -> None:
    op.drop_table('strategy_alerts')
```

- [ ] **Step 3: Run migration**

```bash
alembic upgrade head
```

Expected output ends with: `Running upgrade b2c3d4e5f6a7 -> c3d4e5f6a7b8, add_strategy_alerts_table`

- [ ] **Step 4: Verify table exists**

```bash
python -c "from db.session import engine; from sqlalchemy import text; print(engine.connect().execute(text(\"SELECT column_name FROM information_schema.columns WHERE table_name='strategy_alerts'\")).fetchall())"
```

Expected: list containing id, pair, signal, timeframe, price, ema9_1h, ema15_1h, volume_ratio, fired_at, notified.

- [ ] **Step 5: Commit**

```bash
git add migrations/versions/c3d4e5f6a7b8_add_strategy_alerts_table.py
git commit -m "feat: add strategy_alerts table migration"
```

---

## Task 3: Add get_candles() to CoinDCX service

**Files:**
- Modify: `services/coindcx.py`

- [ ] **Step 1: Add get_candles function**

Append to the bottom of `services/coindcx.py`:

```python
async def get_candles(pair: str, interval: str, limit: int = 50) -> list[dict]:
    """GET /exchange/v1/derivatives/futures/data/candles — OHLCV history.

    pair     — CoinDCX pair, e.g. B-BTC_USDT
    interval — e.g. '1h', '1d'
    limit    — number of candles to return (max 500)

    Returns list of dicts: {open_time (seconds), open, high, low, close, volume}
    sorted oldest-first.
    """
    path = "/exchange/v1/derivatives/futures/data/candles"
    params = {"pair": pair, "interval": interval, "limit": limit}
    async with httpx.AsyncClient(timeout=15) as client:
        t0 = time.perf_counter()
        resp = await client.get(f"{BASE_URL}{path}", params=params)
        ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        _log_exchange("GET", path, resp.status_code, ms)
        data = resp.json()
        _route_logger(path).debug(json.dumps(data, indent=2))

    # Normalise: CoinDCX may return open_time in milliseconds or seconds.
    candles = []
    for k in data:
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
```

- [ ] **Step 2: Smoke-test the endpoint manually**

```bash
python -c "
import asyncio
from services.coindcx import get_candles
candles = asyncio.run(get_candles('B-BTC_USDT', '1h', 5))
print(f'Got {len(candles)} candles')
print(candles[-1])
"
```

Expected: prints 5 candles, last one has keys open_time, open, high, low, close, volume with plausible BTC price values (~70000–90000).

- [ ] **Step 3: Commit**

```bash
git add services/coindcx.py
git commit -m "feat: add get_candles() to CoinDCX service"
```

---

## Task 4: Telegram service

**Files:**
- Create: `services/telegram.py`

- [ ] **Step 1: Create `services/telegram.py`**

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add services/telegram.py
git commit -m "feat: add Telegram notification service"
```

---

## Task 5: Signal checker service

**Files:**
- Create: `services/signal_checker.py`

- [ ] **Step 1: Create `services/signal_checker.py`**

```python
"""
EMA Pullback Long signal checker.

Checks BTC, ETH, SOL on every run (called hourly by APScheduler).

Signal conditions (all three must be true):
  1. Daily uptrend:  EMA9_daily > EMA15_daily on last closed daily candle
  2. 1h EMA touch:   last 1h candle low <= min(EMA9_1h, EMA15_1h)
                     AND last 1h candle close > min(EMA9_1h, EMA15_1h)
  3. Volume confirm: last 1h candle volume > avg(volume, last 20 x 1h candles)

Deduplication: skip if same pair fired an alert within the last 4 hours.
"""
import logging
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from sqlalchemy import text

from db.session import engine
from services.coindcx import get_candles
from services.telegram import send_telegram_message

logger = logging.getLogger(__name__)

SIGNAL_PAIRS = ["B-BTC_USDT", "B-ETH_USDT", "B-SOL_USDT"]
PAIR_LABELS  = {
    "B-BTC_USDT": "BTC/USDT",
    "B-ETH_USDT": "ETH/USDT",
    "B-SOL_USDT": "SOL/USDT",
}
DEDUP_HOURS = 4


# ── Pure signal logic (unit-testable, no I/O) ─────────────────────────────────

def calc_ema(closes: list[float], period: int) -> list[float]:
    """Compute EMA for a list of close prices. Returns list of same length."""
    if not closes:
        return []
    k = 2.0 / (period + 1)
    result = [closes[0]]
    for c in closes[1:]:
        result.append(c * k + result[-1] * (1 - k))
    return result


def check_ema_pullback_signal(
    daily_candles: list[dict],
    hourly_candles: list[dict],
) -> dict | None:
    """
    Run all three signal conditions on the provided candle lists.

    daily_candles  — list of dicts with 'close' key, oldest-first, >= 15 items
    hourly_candles — list of dicts with 'open','high','low','close','volume',
                     oldest-first, >= 21 items

    Returns a result dict on signal, or None if no signal.
    Result dict keys: signal, price, ema9_1h, ema15_1h, volume_ratio
    """
    if len(daily_candles) < 15 or len(hourly_candles) < 21:
        return None

    # ── Condition 1: Daily uptrend ────────────────────────────────────────────
    daily_closes = [float(c["close"]) for c in daily_candles]
    ema9_daily  = calc_ema(daily_closes, 9)
    ema15_daily = calc_ema(daily_closes, 15)
    if ema9_daily[-1] <= ema15_daily[-1]:
        return None   # downtrend — skip

    # ── Condition 2: 1h EMA pullback + bounce ────────────────────────────────
    hourly_closes = [float(c["close"]) for c in hourly_candles]
    ema9_1h  = calc_ema(hourly_closes, 9)
    ema15_1h = calc_ema(hourly_closes, 15)

    last      = hourly_candles[-1]
    last_low  = float(last["low"])
    last_close = float(last["close"])
    support_ema = min(ema9_1h[-1], ema15_1h[-1])

    touched = last_low <= support_ema
    bounced = last_close > support_ema
    if not (touched and bounced):
        return None   # no pullback/bounce

    # ── Condition 3: Volume above 20-candle average ───────────────────────────
    recent_volumes = [float(c["volume"]) for c in hourly_candles[-21:-1]]  # last 20 (excl. last)
    avg_volume = sum(recent_volumes) / len(recent_volumes)
    last_volume = float(last["volume"])
    if last_volume <= avg_volume:
        return None   # low volume — skip

    return {
        "signal":       "EMA_PULLBACK_LONG",
        "price":        last_close,
        "ema9_1h":      ema9_1h[-1],
        "ema15_1h":     ema15_1h[-1],
        "volume_ratio": round(last_volume / avg_volume, 4) if avg_volume > 0 else 0,
    }


# ── Orchestration (I/O, DB, Telegram) ────────────────────────────────────────

def _already_alerted_recently(pair: str) -> bool:
    """Return True if this pair fired an alert within DEDUP_HOURS."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=DEDUP_HOURS)
    with engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT id FROM strategy_alerts
                WHERE pair = :pair AND fired_at >= :cutoff
                ORDER BY fired_at DESC LIMIT 1
            """),
            {"pair": pair, "cutoff": cutoff},
        ).fetchone()
    return row is not None


def _save_alert(pair: str, result: dict, notified: bool) -> None:
    now = datetime.now(timezone.utc)
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO strategy_alerts
                    (pair, signal, timeframe, price, ema9_1h, ema15_1h, volume_ratio, fired_at, notified)
                VALUES
                    (:pair, :signal, '1h', :price, :ema9_1h, :ema15_1h, :volume_ratio, :fired_at, :notified)
            """),
            {
                "pair":         pair,
                "signal":       result["signal"],
                "price":        Decimal(str(result["price"])),
                "ema9_1h":      Decimal(str(result["ema9_1h"])),
                "ema15_1h":     Decimal(str(result["ema15_1h"])),
                "volume_ratio": Decimal(str(result["volume_ratio"])),
                "fired_at":     now,
                "notified":     notified,
            },
        )


def _format_telegram_message(pair: str, result: dict) -> str:
    label = PAIR_LABELS.get(pair, pair)
    price = result["price"]
    fmt_price = f"{price:,.2f}" if price >= 1000 else f"{price:.4f}"

    return (
        f"🟢 <b>LONG SIGNAL — {label}</b>\n"
        f"\n"
        f"Timeframe : 1h\n"
        f"Price     : ${fmt_price}\n"
        f"EMA9      : ${result['ema9_1h']:,.2f}\n"
        f"EMA15     : ${result['ema15_1h']:,.2f}\n"
        f"Volume    : {result['volume_ratio']}x average\n"
        f"Daily trend: ✅ Uptrend (EMA9 &gt; EMA15)\n"
        f"\n"
        f"⚡ Entry at market, SL -2%, 5x leverage"
    )


async def run_signal_check() -> None:
    """Main entry point — called by APScheduler every hour."""
    logger.info("signal_checker: starting run for %d pairs", len(SIGNAL_PAIRS))
    for pair in SIGNAL_PAIRS:
        try:
            if _already_alerted_recently(pair):
                logger.info("signal_checker: %s — skipped (dedup)", pair)
                continue

            daily_candles  = await get_candles(pair, "1d", 30)
            hourly_candles = await get_candles(pair, "1h", 50)

            result = check_ema_pullback_signal(daily_candles, hourly_candles)
            if result is None:
                logger.info("signal_checker: %s — no signal", pair)
                continue

            logger.info("signal_checker: %s — SIGNAL fired! price=%.2f", pair, result["price"])

            msg = _format_telegram_message(pair, result)
            notified = await send_telegram_message(msg)
            _save_alert(pair, result, notified)

        except Exception:
            logger.exception("signal_checker: error processing %s", pair)

    logger.info("signal_checker: run complete")
```

- [ ] **Step 2: Run the unit tests — they should now pass**

```bash
python -m pytest tests/test_signal_checker.py -v
```

Expected: all tests PASS.

- [ ] **Step 3: Commit**

```bash
git add services/signal_checker.py tests/test_signal_checker.py
git commit -m "feat: add EMA pullback signal checker service (tests passing)"
```

---

## Task 6: Register signal checker in APScheduler

**Files:**
- Modify: `scheduler.py`

- [ ] **Step 1: Add import and schedule**

In `scheduler.py`, add the import after the existing imports:

```python
from services.signal_checker import run_signal_check
```

Inside the `if logged_in:` block in `scheduler.py`, after `sync_conversions` schedule, add:

```python
        await scheduler.add_schedule(
            run_signal_check,
            IntervalTrigger(hours=1),
            id="run_signal_check",
        )
        await run_signal_check()   # run once immediately on startup
```

- [ ] **Step 2: Restart the server and verify the job fires**

```bash
python -m uvicorn app:app --reload --port 1174
```

Expected in logs: `signal_checker: starting run for 3 pairs` then `signal_checker: run complete` within a few seconds of startup.

- [ ] **Step 3: Commit**

```bash
git add scheduler.py
git commit -m "feat: register hourly signal checker in APScheduler"
```

---

## Task 7: Alerts API

**Files:**
- Create: `api/alerts.py`

- [ ] **Step 1: Create `api/alerts.py`**

```python
"""
Alerts API routes.
GET  /api/alerts              — paginated list of strategy alerts, newest first
GET  /api/alerts/unread-count — count of alerts since last mark-read timestamp
POST /api/alerts/mark-read    — update last-read timestamp to now
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from db.session import get_db

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


def _get_last_read_at(db: Session) -> datetime | None:
    row = db.execute(
        text("SELECT value FROM settings WHERE key = 'alerts_last_read_at'")
    ).fetchone()
    if not row:
        return None
    try:
        return datetime.fromisoformat(row.value)
    except (ValueError, TypeError):
        return None


@router.get("")
def list_alerts(
    limit:  int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text("""
            SELECT id, pair, signal, timeframe, price, ema9_1h, ema15_1h,
                   volume_ratio, fired_at, notified
            FROM strategy_alerts
            ORDER BY fired_at DESC
            LIMIT :limit OFFSET :offset
        """),
        {"limit": limit, "offset": offset},
    ).fetchall()

    total = db.execute(text("SELECT COUNT(*) FROM strategy_alerts")).scalar()

    return {
        "total": total,
        "items": [dict(r._mapping) for r in rows],
    }


@router.get("/unread-count")
def unread_count(db: Session = Depends(get_db)):
    last_read = _get_last_read_at(db)
    if last_read is None:
        count = db.execute(text("SELECT COUNT(*) FROM strategy_alerts")).scalar()
    else:
        count = db.execute(
            text("SELECT COUNT(*) FROM strategy_alerts WHERE fired_at > :ts"),
            {"ts": last_read},
        ).scalar()
    return {"count": count}


@router.post("/mark-read")
def mark_read(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    db.execute(
        text("""
            INSERT INTO settings (key, value, updated_at)
            VALUES ('alerts_last_read_at', :value, :now)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at
        """),
        {"value": now.isoformat(), "now": now},
    )
    db.commit()
    return {"ok": True}
```

- [ ] **Step 2: Register router in `app.py`**

In `app.py`, add after the existing imports:

```python
from api.alerts import router as alerts_router
```

And after `app.include_router(ws_market_router)`:

```python
app.include_router(alerts_router)
```

- [ ] **Step 3: Test the endpoints**

```bash
curl -s http://localhost:1174/api/alerts | python -m json.tool
curl -s http://localhost:1174/api/alerts/unread-count | python -m json.tool
curl -s -X POST http://localhost:1174/api/alerts/mark-read | python -m json.tool
```

Expected:
- First: `{"total": 0, "items": []}` (or items if signals fired)
- Second: `{"count": 0}`
- Third: `{"ok": true}`

- [ ] **Step 4: Commit**

```bash
git add api/alerts.py app.py
git commit -m "feat: add alerts API endpoints"
```

---

## Task 8: Settings page — Telegram section

**Files:**
- Modify: `frontend/src/views/Settings.vue`

- [ ] **Step 1: Add telegram fields to the form ref**

In `Settings.vue`, update the `form` ref to include telegram fields:

```javascript
const form = ref({
  api_key:              '',
  secret_key:           '',
  refresh_interval:     '30',
  currency:             'USDT',
  timezone:             'UTC',
  telegram_bot_token:   '',
  telegram_chat_id:     '',
})
```

- [ ] **Step 2: Add Telegram section to the template**

In `Settings.vue`, add this block after the closing `</div>` of the Preferences section (before the feedback div):

```html
    <!-- Telegram -->
    <div class="glass-bright p-6 space-y-4">
      <h2 class="text-xs font-semibold uppercase tracking-widest" style="color: var(--text-muted)">Telegram Alerts</h2>
      <p class="text-xs" style="color: var(--text-muted)">
        Create a bot via @BotFather, then message your bot to get your chat ID via @userinfobot.
      </p>
      <div>
        <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">Bot Token</label>
        <input v-model="form.telegram_bot_token" type="password" placeholder="123456:ABC-DEF..."
          class="w-full px-3 py-2.5 rounded-lg text-sm outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
      </div>
      <div>
        <label class="block text-xs font-medium mb-1.5 uppercase tracking-wider" style="color: var(--text-label)">Chat ID</label>
        <input v-model="form.telegram_chat_id" type="text" placeholder="e.g. 123456789"
          class="w-full px-3 py-2.5 rounded-lg text-sm outline-none"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-primary)`" />
      </div>
      <button @click="testTelegram" :disabled="testingTelegram"
        class="px-4 py-2 rounded-lg text-xs font-semibold transition-all"
        style="background: rgba(52,211,153,0.1); border: 1px solid rgba(52,211,153,0.3); color: #34d399">
        {{ testingTelegram ? 'Sending…' : 'Send Test Message' }}
      </button>
      <div v-if="telegramMessage" class="text-xs px-3 py-2 rounded-lg"
        :style="telegramMessage.ok
          ? 'background: rgba(52,211,153,0.1); border: 1px solid rgba(52,211,153,0.2); color: #34d399'
          : 'background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444'">
        {{ telegramMessage.text }}
      </div>
    </div>
```

- [ ] **Step 3: Add testTelegram logic to script**

In `Settings.vue` `<script setup>`, add after the `message` ref:

```javascript
const testingTelegram = ref(false)
const telegramMessage = ref(null)

async function testTelegram() {
  testingTelegram.value = true
  telegramMessage.value = null
  try {
    // Save current token+chat_id first so the backend can use them
    await axios.post('/settings', {
      telegram_bot_token: form.value.telegram_bot_token,
      telegram_chat_id:   form.value.telegram_chat_id,
    })
    await axios.post('/api/alerts/test-telegram')
    telegramMessage.value = { ok: true, text: 'Test message sent! Check your Telegram.' }
  } catch {
    telegramMessage.value = { ok: false, text: 'Failed — check your bot token and chat ID.' }
  } finally {
    testingTelegram.value = false
  }
}
```

- [ ] **Step 4: Add the test-telegram backend endpoint**

In `api/alerts.py`, add after the `mark_read` endpoint:

```python
@router.post("/test-telegram")
async def test_telegram():
    from services.telegram import send_test_telegram_message
    sent = await send_test_telegram_message()
    if not sent:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Telegram not configured or send failed")
    return {"ok": True}
```

- [ ] **Step 5: Verify in browser**

Open `http://localhost:1174/settings`. Confirm the Telegram section appears with Bot Token, Chat ID inputs and Send Test Message button.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/views/Settings.vue api/alerts.py
git commit -m "feat: add Telegram config section to Settings page"
```

---

## Task 9: Alerts view

**Files:**
- Create: `frontend/src/views/Alerts.vue`

- [ ] **Step 1: Create `frontend/src/views/Alerts.vue`**

```vue
<template>
  <div class="space-y-4">

    <!-- Summary bar -->
    <div class="glass-bright rounded-xl overflow-hidden">
      <div class="px-5 py-3 border-b flex items-center gap-3" style="border-color: var(--divider)">
        <h2 class="text-xs font-semibold uppercase tracking-widest mr-auto" style="color: var(--text-muted)">
          Signal Alerts
        </h2>
        <span v-if="loading" class="text-xs" style="color: var(--text-muted)">Loading…</span>
        <span class="text-xs" style="color: var(--text-muted)">{{ total }} total</span>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="text-xs uppercase tracking-wider border-b"
              style="color: var(--text-muted); border-color: var(--divider)">
              <th class="px-5 py-2.5 text-left">Time</th>
              <th class="px-5 py-2.5 text-left">Pair</th>
              <th class="px-5 py-2.5 text-left">Signal</th>
              <th class="px-5 py-2.5 text-right">Price</th>
              <th class="px-5 py-2.5 text-right">EMA9</th>
              <th class="px-5 py-2.5 text-right">EMA15</th>
              <th class="px-5 py-2.5 text-right">Vol Ratio</th>
              <th class="px-5 py-2.5 text-center">Notified</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="alerts.length === 0 && !loading">
              <td colspan="8" class="text-center px-5 py-10 text-xs" style="color: var(--text-muted)">
                No signals fired yet. The checker runs every hour.
              </td>
            </tr>
            <tr v-for="row in alerts" :key="row.id"
              class="border-b transition-colors"
              style="border-color: var(--divider)"
              @mouseenter="e => e.currentTarget.style.background='var(--glass-bg)'"
              @mouseleave="e => e.currentTarget.style.background='transparent'">
              <td class="px-5 py-3 text-xs" style="color: var(--text-muted)">{{ fmtTime(row.fired_at) }}</td>
              <td class="px-5 py-3 text-xs font-medium" style="color: var(--text-primary)">{{ formatPair(row.pair) }}</td>
              <td class="px-5 py-3">
                <span class="text-xs px-2 py-0.5 rounded font-semibold"
                  style="background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3)">
                  {{ row.signal }}
                </span>
              </td>
              <td class="px-5 py-3 text-right font-mono text-xs" style="color: var(--text-primary)">${{ fmt(row.price) }}</td>
              <td class="px-5 py-3 text-right font-mono text-xs" style="color: #f59e0b">${{ fmt(row.ema9_1h) }}</td>
              <td class="px-5 py-3 text-right font-mono text-xs" style="color: #a78bfa">${{ fmt(row.ema15_1h) }}</td>
              <td class="px-5 py-3 text-right text-xs" style="color: var(--text-secondary)">{{ row.volume_ratio }}x</td>
              <td class="px-5 py-3 text-center text-xs">
                <span v-if="row.notified" style="color: #34d399">✓</span>
                <span v-else style="color: var(--text-muted)">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination -->
      <div class="px-5 py-2.5 border-t flex items-center gap-3 text-xs"
        style="border-color: var(--divider); color: var(--text-muted)">
        <span class="mr-auto">{{ alerts.length }} of {{ total }}</span>
        <button @click="prevPage" :disabled="offset === 0"
          class="px-2 py-1 rounded-lg disabled:opacity-30"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">‹</button>
        <span>Page {{ page }}</span>
        <button @click="nextPage" :disabled="offset + pageSize >= total"
          class="px-2 py-1 rounded-lg disabled:opacity-30"
          :style="`background: var(--input-bg); border: 1px solid var(--glass-border); color: var(--text-secondary)`">›</button>
      </div>
    </div>

    <p v-if="error" class="text-xs px-3 py-2 rounded-lg"
      style="background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); color: #ef4444">
      {{ error }}
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const alerts  = ref([])
const total   = ref(0)
const loading = ref(false)
const error   = ref(null)
const offset  = ref(0)
const pageSize = 50

const page = computed(() => Math.floor(offset.value / pageSize) + 1)

const fmt = v => v == null ? '—' : Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })

const fmtTime = iso => {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(undefined, {
    year: 'numeric', month: 'short', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hour12: false,
  })
}

function formatPair(pair) {
  return pair.replace('B-', '').replace('_', '/')
}

async function load() {
  loading.value = true
  error.value   = null
  try {
    const res = await axios.get('/api/alerts', { params: { limit: pageSize, offset: offset.value } })
    alerts.value = res.data.items
    total.value  = res.data.total
    // Mark as read when user opens the page
    await axios.post('/api/alerts/mark-read')
  } catch (e) {
    error.value = e?.response?.data?.detail ?? 'Failed to load alerts'
  } finally {
    loading.value = false
  }
}

function prevPage() { offset.value = Math.max(0, offset.value - pageSize); load() }
function nextPage() { offset.value += pageSize; load() }

onMounted(load)
</script>
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/views/Alerts.vue
git commit -m "feat: add Alerts view"
```

---

## Task 10: Wire Alerts into router and nav

**Files:**
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/App.vue`

- [ ] **Step 1: Add route to router**

In `frontend/src/router/index.js`, add import:

```javascript
import Alerts from '@/views/Alerts.vue'
```

Add route inside the `routes` array:

```javascript
    { path: '/alerts', component: Alerts, name: 'alerts' },
```

Add to `titles` object in `App.vue`:

```javascript
  '/alerts': 'Signal Alerts',
```

- [ ] **Step 2: Add unread count state to App.vue**

In `App.vue` `<script setup>`, add after the existing refs:

```javascript
const unreadAlerts = ref(0)

async function fetchUnreadCount() {
  try {
    const res = await axios.get('/api/alerts/unread-count')
    unreadAlerts.value = res.data.count
  } catch { /* ignore */ }
}
```

In `onMounted`, add inside the existing `setInterval` block or alongside it:

```javascript
  fetchUnreadCount()
  setInterval(fetchUnreadCount, 60_000)   // refresh unread count every minute
```

- [ ] **Step 3: Add Alerts nav item with badge**

In `App.vue`, add to the `menu` array in the `Core` group items (after Portfolio):

```javascript
      { to: '/alerts', label: 'Alerts', icon: '🔔' },
```

- [ ] **Step 4: Add unread badge to nav link**

In `App.vue` template, replace the nav `<router-link>` block with one that supports a badge. Find:

```html
          <router-link
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-3 px-2 py-2 rounded-lg text-sm transition-all duration-200 relative"
            :class="$route.path === item.to ? 'active-nav' : 'inactive-nav'"
            :title="collapsed ? item.label : ''"
          >
            <span class="text-base flex-shrink-0 w-5 text-center">{{ item.icon }}</span>
            <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
            <span v-if="$route.path === item.to && !collapsed"
              class="absolute right-2 w-1.5 h-1.5 rounded-full"
              style="background: #3b82f6; box-shadow: 0 0 6px #3b82f6">
            </span>
          </router-link>
```

Replace with:

```html
          <router-link
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-3 px-2 py-2 rounded-lg text-sm transition-all duration-200 relative"
            :class="$route.path === item.to ? 'active-nav' : 'inactive-nav'"
            :title="collapsed ? item.label : ''"
          >
            <span class="text-base flex-shrink-0 w-5 text-center relative">
              {{ item.icon }}
              <span v-if="item.to === '/alerts' && unreadAlerts > 0"
                class="absolute -top-1 -right-1 w-3.5 h-3.5 rounded-full text-white flex items-center justify-center"
                style="background: #ef4444; font-size: 8px; font-weight: 700; line-height: 1">
                {{ unreadAlerts > 9 ? '9+' : unreadAlerts }}
              </span>
            </span>
            <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
            <span v-if="$route.path === item.to && !collapsed"
              class="absolute right-2 w-1.5 h-1.5 rounded-full"
              style="background: #3b82f6; box-shadow: 0 0 6px #3b82f6">
            </span>
          </router-link>
```

- [ ] **Step 5: Verify in browser**

Open `http://localhost:1174`. Confirm:
- "Alerts" appears in the sidebar nav under Core
- Clicking it loads the Alerts page with the table
- If any signals have fired, they appear as rows
- The unread badge appears if there are unread alerts

- [ ] **Step 6: Commit**

```bash
git add frontend/src/router/index.js frontend/src/App.vue
git commit -m "feat: add Alerts nav item with unread badge and route"
```

---

## Self-Review Checklist

### Spec coverage
- [x] Daily EMA uptrend filter → `check_ema_pullback_signal()` condition 1
- [x] 1h EMA pullback + bounce → `check_ema_pullback_signal()` condition 2
- [x] Volume > 20-candle average → `check_ema_pullback_signal()` condition 3
- [x] Dedup: skip if alerted within 4h → `_already_alerted_recently()`
- [x] Pairs: BTC, ETH, SOL → `SIGNAL_PAIRS` constant
- [x] Telegram message format matches spec → `_format_telegram_message()`
- [x] `strategy_alerts` table → Task 2 migration
- [x] Telegram config in settings table → Task 4 + Task 8
- [x] GET /api/alerts → Task 7
- [x] GET /api/alerts/unread-count → Task 7
- [x] POST /api/alerts/mark-read → Task 7
- [x] Settings page Telegram section → Task 8
- [x] Test Telegram button → Task 8
- [x] Alerts view → Task 9
- [x] Bell icon with unread badge → Task 10

### No placeholders: confirmed — all steps contain actual code.

### Type consistency: `check_ema_pullback_signal` returns dict with keys `signal`, `price`, `ema9_1h`, `ema15_1h`, `volume_ratio` — used consistently in `_save_alert()` and `_format_telegram_message()`.
