"""
Positions routes.
GET /api/positions — active open positions from DB
"""
from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import text

from db.session import engine

router = APIRouter(prefix="/api/positions", tags=["positions"])


@router.get("")
def get_positions():
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT pair, active_pos, inactive_pos_buy, inactive_pos_sell,
                       avg_price, mark_price, liquidation_price, leverage,
                       margin_type, locked_margin, locked_order_margin, synced_at
                FROM positions
                WHERE active_pos != 0
                   OR inactive_pos_buy != 0
                   OR inactive_pos_sell != 0
                ORDER BY pair
            """)
        ).fetchall()

    active  = []
    pending = []

    for r in rows:
        qty  = Decimal(str(r.active_pos))
        avg  = Decimal(str(r.avg_price))
        mark = Decimal(str(r.mark_price))

        # Active position
        if qty != 0:
            side      = "LONG" if qty > 0 else "SHORT"
            side_sign = Decimal("1") if qty > 0 else Decimal("-1")
            pnl       = float(side_sign * (mark - avg) * abs(qty))
            pnl_pct   = float(side_sign * (mark - avg) / avg * 100) if avg else 0
            active.append({
                "pair":              r.pair,
                "side":              side,
                "size":              float(abs(qty)),
                "avg_price":         float(avg),
                "mark_price":        float(mark),
                "liquidation_price": float(r.liquidation_price),
                "pnl":               round(pnl, 4),
                "pnl_pct":           round(pnl_pct, 2),
                "leverage":          float(r.leverage),
                "margin_type":       r.margin_type,
                "locked_margin":     float(r.locked_margin),
                "synced_at":         r.synced_at.isoformat() if r.synced_at else None,
            })

        # Pending limit orders
        buy_qty  = Decimal(str(r.inactive_pos_buy))
        sell_qty = Decimal(str(r.inactive_pos_sell))
        if buy_qty != 0 or sell_qty != 0:
            pending.append({
                "pair":               r.pair,
                "side":               "BUY"  if buy_qty != 0 else "SELL",
                "size":               float(buy_qty if buy_qty != 0 else sell_qty),
                "leverage":           float(r.leverage),
                "margin_type":        r.margin_type,
                "locked_order_margin":float(r.locked_order_margin),
                "synced_at":          r.synced_at.isoformat() if r.synced_at else None,
            })

    return {"active": active, "pending": pending}
