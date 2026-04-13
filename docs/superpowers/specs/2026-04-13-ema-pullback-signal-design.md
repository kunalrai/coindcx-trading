# EMA Pullback Long Signal — Design Spec
**Date:** 2026-04-13  
**Status:** Approved

---

## Overview

A signal-based alert system that detects high-quality long entry opportunities on BTC, ETH, and SOL futures (CoinDCX) using a two-timeframe EMA pullback strategy. When a signal fires, the user receives a Telegram message and an in-app notification. No orders are placed automatically — the user decides whether to act.

---

## Trading Logic

**Universe:** BTC/USDT, ETH/USDT, SOL/USDT futures on CoinDCX (pairs: `B-BTC_USDT`, `B-ETH_USDT`, `B-SOL_USDT`)

**Intended trade setup:** Long, 5x leverage, full available capital, 2% stop loss.

### Signal Conditions (all three must be true)

1. **Daily uptrend filter**
   - Fetch last 30 daily candles from CoinDCX for the pair
   - Compute EMA9 and EMA15 on daily close prices
   - Condition: `EMA9_daily > EMA15_daily`
   - If false: skip pair entirely

2. **1h EMA pullback + bounce**
   - Fetch last 50 x 1h candles from CoinDCX for the pair
   - Compute EMA9 and EMA15 on 1h close prices
   - On the last closed 1h candle:
     - `candle.low <= min(EMA9_1h, EMA15_1h)` (price touched or pierced the EMA)
     - `candle.close > min(EMA9_1h, EMA15_1h)` (price bounced back above EMA on close)

3. **Volume confirmation**
   - Compute 20-candle average volume on the 1h timeframe
   - Condition: `last_candle.volume > avg_volume_20`

### Deduplication

Skip firing an alert if the same pair already fired an alert within the last **4 hours**. This prevents repeated signals during a slow drift along the EMA.

---

## Architecture

```
APScheduler (existing, runs in FastAPI lifespan)
  └── SignalChecker job — runs every 1 hour
        ├── For each pair: B-BTC_USDT, B-ETH_USDT, B-SOL_USDT
        │     ├── Fetch 30 daily candles  → CoinDCX candle API
        │     ├── Check EMA9 > EMA15 daily (uptrend filter)
        │     ├── Fetch 50 x 1h candles   → CoinDCX candle API
        │     ├── Check EMA pullback + bounce on last 1h candle
        │     ├── Check volume > 20-candle average
        │     └── If all conditions met AND no alert in last 4h:
        │           ├── Save alert to strategy_alerts table
        │           └── Send Telegram message
        │
        └── Data source: CoinDCX candle REST API
              (same exchange as all other data in this app)
```

### New Components

| Component | Location | Purpose |
|---|---|---|
| `services/signal_checker.py` | new | EMA/volume signal logic |
| `services/telegram.py` | new | Telegram bot send helper |
| `api/alerts.py` | new | REST endpoints for UI alert list |
| Alembic migration | new | `strategy_alerts` table |
| Scheduler entry | `scheduler.py` | Register hourly job |
| Settings UI | existing Settings page | Telegram token + chat ID inputs |
| Alerts UI | new Alerts view | Bell icon + alert history list |

---

## Database

### New table: `strategy_alerts`

| Column | Type | Description |
|---|---|---|
| `id` | serial PK | |
| `pair` | text | e.g. `B-BTC_USDT` |
| `signal` | text | `EMA_PULLBACK_LONG` |
| `timeframe` | text | `1h` |
| `price` | numeric | Close price at signal time |
| `ema9_1h` | numeric | EMA9 value on 1h at signal time |
| `ema15_1h` | numeric | EMA15 value on 1h at signal time |
| `volume_ratio` | numeric | candle volume / 20-avg volume |
| `fired_at` | timestamptz | When the alert fired |
| `notified` | boolean | Whether Telegram message was sent |

### Existing table: `settings`

Two new keys added (no schema change needed):
- `telegram_bot_token` — bot token from @BotFather
- `telegram_chat_id` — your personal chat ID

---

## Telegram Alert Format

```
🟢 LONG SIGNAL — BTC/USDT

Timeframe : 1h
Price     : $83,420.00
EMA9      : $83,105.00
EMA15     : $82,890.00
Volume    : 1.8x average
Daily trend: ✅ Uptrend (EMA9 > EMA15)

⚡ Entry at market, SL -2%, 5x leverage
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/alerts` | List alerts (paginated, newest first) |
| `GET` | `/api/alerts/unread-count` | Count of alerts since last seen |
| `POST` | `/api/alerts/mark-read` | Mark all alerts as read |

---

## UI Changes

### Settings page
- Add "Telegram" section with two inputs: Bot Token and Chat ID
- Save/test button that sends a test message to verify config

### Alerts view (new)
- Bell icon in the nav with unread count badge
- Full page list of past alerts: pair, price, EMA values, volume ratio, time
- Each alert shows whether Telegram notification was sent

---

## EMA Calculation

Standard exponential moving average:
```
k = 2 / (period + 1)
EMA[0] = close[0]
EMA[i] = close[i] * k + EMA[i-1] * (1 - k)
```

Same formula already used in `Trading.vue` — backend will implement identically.

---

## Out of Scope

- Automatic order placement
- Short signals
- Other pairs beyond BTC, ETH, SOL
- Push notifications (browser/mobile) — Telegram covers this
- Backtesting
