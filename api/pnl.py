"""
PnL routes.
GET /api/pnl/daily — realised PnL per day for the last N days (from transactions table)
"""
import logging

from fastapi import APIRouter, Query
from sqlalchemy import text

from db.session import engine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/pnl", tags=["pnl"])


@router.get("/daily")
def daily_pnl(days: int = Query(default=30, ge=1, le=90)):
    """
    Returns one row per day for closed positions (matched buy+sell pairs) using FIFO.
    Gross PnL: proceeds - cost
    Net PnL: gross - fees
    Open positions are NOT included (only realized P&L).
    """
    with engine.connect() as conn:
        # Get all transactions for the period, ordered by pair and time
        rows = conn.execute(
            text("""
                SELECT id, pair, side, quantity, price, fee_amount, executed_at
                FROM transactions
                WHERE executed_at >= NOW() - ((:days || ' days')::INTERVAL)
                ORDER BY pair, executed_at ASC
            """),
            {"days": days},
        ).fetchall()

    # FIFO matching: track open positions and calculate P&L when closed
    open_positions = {}  # pair -> [(qty, price, fee_per_unit, ids), ...]
    daily_pnl_data = {}  # date_str -> {"trades": count, "gross": float, "fees": float}

    for row in rows:
        pair = row.pair
        side = row.side.lower()
        qty = float(row.quantity)
        price = float(row.price)
        fee = float(row.fee_amount)
        exec_date = row.executed_at.date().isoformat()

        if pair not in open_positions:
            open_positions[pair] = []

        if side == "buy":
            # Add to open positions
            open_positions[pair].append({
                "qty": qty,
                "price": price,
                "fee": fee,
                "id": row.id,
            })

        elif side == "sell":
            # Match with oldest BUY (FIFO)
            sell_qty = qty
            sell_fee = fee
            total_gross = 0.0
            total_fees = 0.0
            num_trades = 0

            while sell_qty > 0 and open_positions[pair]:
                buy = open_positions[pair].pop(0)
                match_qty = min(sell_qty, buy["qty"])

                # Calculate P&L for this match
                cost = buy["price"] * match_qty
                proceeds = price * match_qty
                gross = proceeds - cost
                # Allocate fees proportionally to matched quantity
                buy_fee_allocated = buy["fee"] * (match_qty / buy["qty"])
                sell_fee_allocated = sell_fee * (match_qty / qty)

                total_gross += gross
                total_fees += buy_fee_allocated + sell_fee_allocated
                num_trades += 1

                # If BUY wasn't fully sold, put remainder back
                if buy["qty"] > match_qty:
                    open_positions[pair].insert(0, {
                        "qty": buy["qty"] - match_qty,
                        "price": buy["price"],
                        "fee": buy["fee"],
                        "id": buy["id"],
                    })

                sell_qty -= match_qty

            # Record P&L for the day this SELL occurred (only if matched)
            if num_trades > 0:
                if exec_date not in daily_pnl_data:
                    daily_pnl_data[exec_date] = {"trades": 0, "gross": 0.0, "fees": 0.0}

                daily_pnl_data[exec_date]["trades"] += num_trades
                daily_pnl_data[exec_date]["gross"] += total_gross
                daily_pnl_data[exec_date]["fees"] += total_fees

    logger.info("daily_pnl: days=%d returned %d closed positions", days, len(daily_pnl_data))

    # Convert to response format, sorted by date descending
    result = []
    for date_str in sorted(daily_pnl_data.keys(), reverse=True):
        data = daily_pnl_data[date_str]
        gross = data["gross"]
        fees = data["fees"]
        result.append({
            "day": date_str,
            "trades": data["trades"],
            "gross": round(gross, 4),
            "fees": round(fees, 4),
            "net": round(gross - fees, 4),
        })

    return result
