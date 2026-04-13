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


def test_ema9_greater_than_ema15_in_uptrend():
    # In a rising market EMA9 (faster) should be above EMA15 (slower)
    closes = [float(i) for i in range(1, 31)]  # 1 to 30, steadily rising
    ema9  = calc_ema(closes, 9)
    ema15 = calc_ema(closes, 15)
    assert ema9[-1] > ema15[-1]


def test_ema9_less_than_ema15_in_downtrend():
    # In a falling market EMA9 (faster) should be below EMA15 (slower)
    closes = [float(i) for i in range(30, 0, -1)]  # 30 down to 1
    ema9  = calc_ema(closes, 9)
    ema15 = calc_ema(closes, 15)
    assert ema9[-1] < ema15[-1]


# ── Helper functions ─────────────────────────────────────────────────────────

def make_candle(open_, high, low, close, volume=1000.0):
    return {"open": open_, "high": high, "low": low, "close": close, "volume": volume}


def _rising_candles(n, start=100.0, step=1.0):
    """n candles with steadily rising close prices."""
    candles = []
    for i in range(n):
        c = start + i * step
        candles.append(make_candle(c - 0.5, c + 0.5, c - 1.0, c))
    return candles


# ── Signal condition tests ────────────────────────────────────────────────────

def check_signal(daily_candles, hourly_candles):
    from services.signal_checker import check_ema_pullback_signal
    return check_ema_pullback_signal(daily_candles, hourly_candles)


def test_signal_fires_on_valid_setup():
    # 30 daily rising candles → EMA9 > EMA15 (uptrend)
    daily = _rising_candles(30, start=80000.0, step=100.0)

    # 50 hourly candles rising, last candle dips to EMA then closes back above
    hourly = _rising_candles(49, start=83000.0, step=10.0)
    # Last candle: low touches below EMA (~83490), closes above
    last = make_candle(
        open_=83450.0,
        high=83500.0,
        low=83350.0,   # dips below EMA9 approximation
        close=83480.0,  # closes above EMA9 approximation
        volume=5000.0,  # well above avg of 1000
    )
    hourly.append(last)

    result = check_signal(daily, hourly)
    assert result is not None
    assert result["signal"] == "EMA_PULLBACK_LONG"


def test_signal_skipped_when_downtrend():
    # Daily candles falling → EMA9 < EMA15 → no signal
    daily = _rising_candles(30, start=90000.0, step=-200.0)  # falling
    hourly = _rising_candles(50, start=83000.0, step=10.0)
    result = check_signal(daily, hourly)
    assert result is None


def test_signal_skipped_when_no_bounce():
    # Uptrend daily, but last 1h candle closes below EMA (no bounce)
    daily = _rising_candles(30, start=80000.0, step=100.0)
    hourly = _rising_candles(49, start=83000.0, step=10.0)
    # Last candle closes below EMA (stays below — no bounce)
    last = make_candle(83000.0, 83050.0, 82800.0, 82900.0, volume=5000.0)
    hourly.append(last)
    result = check_signal(daily, hourly)
    assert result is None


def test_signal_skipped_when_low_volume():
    daily = _rising_candles(30, start=80000.0, step=100.0)
    hourly = _rising_candles(49, start=83000.0, step=10.0)
    # Last candle: valid bounce but very low volume (below average)
    last = make_candle(83450.0, 83500.0, 83350.0, 83480.0, volume=10.0)
    hourly.append(last)
    result = check_signal(daily, hourly)
    assert result is None
