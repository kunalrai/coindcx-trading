"""
Instruments routes.
GET /api/instruments — list active USDT futures pairs from DB.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from db.session import get_db

router = APIRouter(prefix="/api", tags=["instruments"])


@router.get("/instruments")
def list_instruments(db: Session = Depends(get_db)):
    rows = db.execute(
        text("SELECT pair, synced_at FROM active_instruments ORDER BY pair")
    ).fetchall()
    return [{"pair": r.pair, "synced_at": r.synced_at} for r in rows]
