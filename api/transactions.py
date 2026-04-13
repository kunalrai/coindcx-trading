"""
Transactions routes.
GET /api/transactions — trade history from DB with optional filters
"""
from fastapi import APIRouter, Query
from sqlalchemy import text

from db.session import engine

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("")
def get_transactions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    pair: str | None = Query(default=None),
    side: str | None = Query(default=None),
):
    filters = ["1=1"]
    params: dict = {"limit": limit, "offset": offset}

    if pair:
        filters.append("pair = :pair")
        params["pair"] = pair
    if side:
        filters.append("LOWER(side) = LOWER(:side)")
        params["side"] = side

    where = " AND ".join(filters)

    with engine.connect() as conn:
        rows = conn.execute(
            text(f"""
                SELECT fill_id, order_id, pair, side,
                       price, quantity, fee_amount, is_maker,
                       settlement_price, margin_currency, executed_at
                FROM transactions
                WHERE {where}
                ORDER BY executed_at DESC
                LIMIT :limit OFFSET :offset
            """),
            params,
        ).fetchall()

        total = conn.execute(
            text(f"SELECT COUNT(*) FROM transactions WHERE {where}"),
            {k: v for k, v in params.items() if k not in ("limit", "offset")},
        ).scalar()

    return {
        "total": total,
        "items": [
            {
                "fill_id":          r.fill_id,
                "order_id":         r.order_id,
                "pair":             r.pair,
                "side":             r.side.upper(),
                "price":            float(r.price),
                "quantity":         float(r.quantity),
                "fee_amount":       float(r.fee_amount),
                "is_maker":         r.is_maker,
                "settlement_price": float(r.settlement_price),
                "margin_currency":  r.margin_currency,
                "executed_at":      r.executed_at.isoformat() if r.executed_at else None,
            }
            for r in rows
        ],
    }
