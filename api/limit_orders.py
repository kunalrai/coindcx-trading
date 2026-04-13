"""
Limit orders routes.
GET /api/limit-orders         — current open limit orders
GET /api/limit-orders/history — all orders including filled/cancelled
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from db.session import get_db

router = APIRouter(prefix="/api/limit-orders", tags=["limit_orders"])


@router.get("")
def get_open_limit_orders(db: Session = Depends(get_db)):
    rows = db.execute(
        text("""
            SELECT position_id, pair, side, size, leverage, margin_type,
                   locked_order_margin, margin_currency, status,
                   order_id, price, take_profit_price, stop_loss_price,
                   total_quantity, remaining_quantity,
                   first_seen_at, last_seen_at
            FROM limit_orders
            WHERE status = 'OPEN'
            ORDER BY last_seen_at DESC
        """)
    ).fetchall()
    return [dict(r._mapping) for r in rows]


@router.get("/history")
def get_limit_order_history(
    status: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    where = "WHERE status = :status" if status else ""
    rows = db.execute(
        text(f"""
            SELECT position_id, pair, side, size, leverage, margin_type,
                   locked_order_margin, margin_currency, status,
                   first_seen_at, last_seen_at, closed_at
            FROM limit_orders
            {where}
            ORDER BY last_seen_at DESC
            LIMIT :limit
        """),
        {"status": status, "limit": limit},
    ).fetchall()
    return [dict(r._mapping) for r in rows]
