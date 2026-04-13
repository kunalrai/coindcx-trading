"""
Alerts API routes.
GET  /api/alerts              — paginated list of strategy alerts, newest first
GET  /api/alerts/unread-count — count of alerts since last mark-read timestamp
POST /api/alerts/mark-read    — update last-read timestamp to now
POST /api/alerts/test-telegram — send a test Telegram message
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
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


@router.post("/test-telegram")
async def test_telegram():
    from services.telegram import send_test_telegram_message
    sent = await send_test_telegram_message()
    if not sent:
        raise HTTPException(status_code=400, detail="Telegram not configured or send failed")
    return {"ok": True}
