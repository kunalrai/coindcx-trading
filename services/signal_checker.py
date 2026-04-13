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
