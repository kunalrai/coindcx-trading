"""Unit tests for PnL calculation — realized P&L with FIFO matching."""
import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import text
from db.session import engine


def clear_transactions():
    """Clear all transactions before test."""
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM transactions"))
        conn.commit()


def insert_transaction(pair: str, side: str, quantity: float, price: float, fee: float, days_ago: int = 0, tx_id: int = None):
    """Helper to insert a transaction for testing."""
    import uuid
    exec_time = datetime.now() - timedelta(days=days_ago)
    fill_id = str(uuid.uuid4())
    order_id = str(uuid.uuid4())

    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT INTO transactions (fill_id, order_id, pair, side, quantity, price, fee_amount, executed_at, is_maker, settlement_price, margin_currency, type)
                VALUES (:fill_id, :order_id, :pair, :side, :quantity, :price, :fee, :exec_time, :is_maker, :settlement_price, :margin_currency, :type)
            """),
            {
                "fill_id": fill_id,
                "order_id": order_id,
                "pair": pair,
                "side": side,
                "quantity": Decimal(str(quantity)),
                "price": Decimal(str(price)),
                "fee": Decimal(str(fee)),
                "exec_time": exec_time,
                "is_maker": True,
                "settlement_price": Decimal(str(price)),
                "margin_currency": "USDT",
                "type": "TRADE",
            }
        )
        conn.commit()


def get_daily_pnl(days: int = 30):
    """Call the PnL API endpoint."""
    from api.pnl import daily_pnl
    return daily_pnl(days=days)


# ── RED: Write failing test ────────────────────────────────────────────────────

def test_pnl_only_buy_no_sell_returns_zero():
    """
    When a position is only bought (not sold), there is NO realized P&L.
    Realized P&L only counts completed trades (matched buy+sell pairs).
    """
    clear_transactions()

    # Insert one BUY transaction
    insert_transaction(pair="B-ETH_USDT", side="buy", quantity=0.117, price=2179.96, fee=0.15048264, days_ago=0)

    # Get daily P&L for last 30 days
    result = get_daily_pnl(days=30)

    # With only a BUY and no SELL, realized P&L should be 0
    # (The position is open/unrealized, not realized)
    assert len(result) == 0 or all(row["net"] == 0 for row in result), \
        f"Expected 0 P&L for unclosed position, got: {result}"


def test_pnl_buy_then_sell_calculates_profit():
    """
    When a position is fully bought then sold at higher price,
    realized P&L should be positive.
    """
    clear_transactions()

    # BUY 0.1 ETH @ $2000
    insert_transaction(pair="B-ETH_USDT", side="buy", quantity=0.1, price=2000.0, fee=1.0, days_ago=1)

    # SELL 0.1 ETH @ $2100 (profit of $10 - fees)
    insert_transaction(pair="B-ETH_USDT", side="sell", quantity=0.1, price=2100.0, fee=1.0, days_ago=0)

    result = get_daily_pnl(days=30)

    # P&L = (2100 * 0.1) - (2000 * 0.1) - (1.0 + 1.0) = 210 - 200 - 2 = 8
    # The SELL day should show positive P&L
    sell_day_pnl = [row for row in result if row["day"] == datetime.now().date().isoformat()]
    assert len(sell_day_pnl) > 0, "Expected P&L entry for sell day"
    assert sell_day_pnl[0]["net"] > 0, f"Expected positive P&L, got {sell_day_pnl[0]}"


def test_pnl_buy_then_sell_calculates_loss():
    """
    When a position is fully bought then sold at lower price,
    realized P&L should be negative.
    """
    clear_transactions()

    # BUY 0.1 ETH @ $2100
    insert_transaction(pair="B-ETH_USDT", side="buy", quantity=0.1, price=2100.0, fee=1.0, days_ago=1)

    # SELL 0.1 ETH @ $2000 (loss of $10 + fees)
    insert_transaction(pair="B-ETH_USDT", side="sell", quantity=0.1, price=2000.0, fee=1.0, days_ago=0)

    result = get_daily_pnl(days=30)

    # P&L = (2000 * 0.1) - (2100 * 0.1) - (1.0 + 1.0) = 200 - 210 - 2 = -12
    sell_day_pnl = [row for row in result if row["day"] == datetime.now().date().isoformat()]
    assert len(sell_day_pnl) > 0, "Expected P&L entry for sell day"
    assert sell_day_pnl[0]["net"] < 0, f"Expected negative P&L, got {sell_day_pnl[0]}"
