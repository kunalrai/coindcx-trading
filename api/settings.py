"""
Settings routes.
GET  /settings      — load all settings as a key/value dict
POST /settings      — upsert one or more settings
"""
from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from db.session import engine

router = APIRouter(prefix="/settings", tags=["settings"])


def _load_all(conn) -> dict:
    rows = conn.execute(text("SELECT key, value FROM settings")).fetchall()
    return {row.key: row.value for row in rows}


@router.get("")
def get_settings():
    with engine.connect() as conn:
        return _load_all(conn)


class SettingsPayload(BaseModel):
    model_config = {"extra": "allow"}


@router.post("")
def save_settings(payload: SettingsPayload):
    now = datetime.now(timezone.utc)
    items = payload.model_extra or {}

    with engine.begin() as conn:
        for key, value in items.items():
            conn.execute(
                text("""
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (:key, :value, :updated_at)
                    ON CONFLICT (key) DO UPDATE SET
                        value      = EXCLUDED.value,
                        updated_at = EXCLUDED.updated_at
                """),
                {"key": key, "value": str(value), "updated_at": now},
            )
        return _load_all(conn)
