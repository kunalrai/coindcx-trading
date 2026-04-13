"""
Portfolio routes.
GET /api/portfolio/summary — live balance + margin stats from CoinDCX + DB positions
GET /api/portfolio/history — recent portfolio snapshots with timestamps in user timezone
"""
import logging
import logging.handlers
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from db.session import get_db
from services.coindcx import get_balances, get_futures_wallet, get_positions

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])

# ── user_balance.log ──────────────────────────────────────────────────────────
_log_dir = Path(__file__).resolve().parent.parent / "log"
_log_dir.mkdir(exist_ok=True)

_balance_log = logging.getLogger("user_balance")
_balance_log.propagate = False
_balance_log.setLevel(logging.INFO)
_bh = logging.handlers.RotatingFileHandler(
    _log_dir / "user_balance.log", maxBytes=5 * 1024 * 1024, backupCount=2, encoding="utf-8"
)
_bh.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
_balance_log.addHandler(_bh)


def _user_timezone(db: Session) -> ZoneInfo:
    """Read timezone from settings table, default to UTC."""
    row = db.execute(
        text("SELECT value FROM settings WHERE key = 'timezone'")
    ).fetchone()
    tz_name = row.value if row else "UTC"
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError):
        return ZoneInfo("UTC")


@router.get("/history")
def portfolio_history(limit: int = 100, db: Session = Depends(get_db)):
    tz = _user_timezone(db)
    rows = db.execute(
        text("""
            SELECT snapshot_at, spot_usdt_balance, spot_usdt_locked,
                   total_locked_margin, total_order_margin, total_user_margin,
                   total_futures_margin, active_positions_count,
                   futures_balance, futures_available
            FROM portfolio
            ORDER BY snapshot_at DESC
            LIMIT :limit
        """),
        {"limit": limit},
    ).fetchall()

    return [
        {
            **dict(r._mapping),
            "snapshot_at": r.snapshot_at.astimezone(tz).isoformat(),
        }
        for r in rows
    ]


@router.get("/summary")
async def portfolio_summary(db: Session = Depends(get_db)):
    try:
        balances = await get_balances()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinDCX balances error: {exc}") from exc

    try:
        positions = await get_positions()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinDCX positions error: {exc}") from exc

    try:
        futures_wallet = await get_futures_wallet()
    except Exception as exc:
        # Non-fatal — wallet endpoint may not be available; continue with empty wallet
        import logging
        logging.getLogger(__name__).warning("futures wallet unavailable: %s", exc)
        futures_wallet = {}

    # Find USDT spot balance (API returns "currency" not "currency_short_name")
    usdt = next((b for b in balances if b.get("currency") == "USDT"), {})
    spot_balance = Decimal(str(usdt.get("balance", 0)))
    spot_locked  = Decimal(str(usdt.get("locked_balance", 0)))

    # Include all rows with any non-zero margin for aggregation (covers open orders too)
    _margin_fields = ("active_pos", "locked_margin", "locked_user_margin", "locked_order_margin")
    with_margin = [
        p for p in positions
        if any(Decimal(str(p.get(f, 0))) != 0 for f in _margin_fields)
    ]
    # Active positions = only rows where active_pos != 0 (excludes pure limit orders)
    active_positions = [p for p in with_margin if Decimal(str(p.get("active_pos", 0))) != 0]

    total_locked_margin  = sum(Decimal(str(p.get("locked_margin", 0)))       for p in with_margin)
    total_user_margin    = sum(Decimal(str(p.get("locked_user_margin", 0)))   for p in with_margin)
    total_order_margin   = sum(Decimal(str(p.get("locked_order_margin", 0)))  for p in with_margin)
    total_futures_margin = total_locked_margin + total_order_margin

    # Unrealised PnL: only from actual active positions
    unrealised_pnl = Decimal("0")
    for p in active_positions:
        qty       = Decimal(str(p.get("active_pos", 0)))
        avg       = Decimal(str(p.get("avg_price", 0)))
        mark      = Decimal(str(p.get("mark_price", 0)))
        side_sign = Decimal("1") if qty > 0 else Decimal("-1")
        unrealised_pnl += side_sign * (mark - avg) * abs(qty)

    available_margin = spot_balance - spot_locked - total_locked_margin

    # Futures wallet: API returns a list of {currency_short_name, balance, locked_balance, ...}
    # Pick the USDT entry (the margin currency for USDT-margined futures).
    if isinstance(futures_wallet, list):
        _fw_usdt = next((w for w in futures_wallet if w.get("currency_short_name") == "USDT"), {})
    else:
        _fw_usdt = futures_wallet  # fallback if shape ever changes

    _fw_balance  = Decimal(str(_fw_usdt.get("balance",        0)))
    _fw_locked   = Decimal(str(_fw_usdt.get("locked_balance", 0)))
    futures_balance   = _fw_balance + _fw_locked
    futures_available = _fw_balance - _fw_locked

    # Persist snapshot to portfolio table
    db.execute(
        text(
            """
            INSERT INTO portfolio
                (snapshot_at, spot_usdt_balance, spot_usdt_locked,
                 total_locked_margin, total_order_margin, total_user_margin,
                 total_futures_margin, active_positions_count,
                 futures_balance, futures_available)
            VALUES
                (:snapshot_at, :spot_usdt_balance, :spot_usdt_locked,
                 :total_locked_margin, :total_order_margin, :total_user_margin,
                 :total_futures_margin, :active_positions_count,
                 :futures_balance, :futures_available)
            """
        ),
        {
            "snapshot_at":            datetime.now(timezone.utc),
            "spot_usdt_balance":      spot_balance,
            "spot_usdt_locked":       spot_locked,
            "total_locked_margin":    total_locked_margin,
            "total_order_margin":     total_order_margin,
            "total_user_margin":      total_user_margin,
            "total_futures_margin":   total_futures_margin,
            "active_positions_count": len(active_positions),
            "futures_balance":        futures_balance,
            "futures_available":      futures_available,
        },
    )
    db.commit()

    _balance_log.info(
        "spot_total=%.4f spot_locked=%.4f available_margin=%.4f "
        "used_margin=%.4f user_margin=%.4f order_margin=%.4f "
        "unrealised_pnl=%.4f futures_balance=%.4f futures_available=%.4f "
        "active_positions=%d",
        float(spot_balance), float(spot_locked), float(available_margin),
        float(total_locked_margin), float(total_user_margin), float(total_order_margin),
        float(unrealised_pnl), float(futures_balance), float(futures_available),
        len(active_positions),
    )

    return {
        "spot_balance":         float(spot_balance + spot_locked),
        "available_margin":     float(available_margin),
        "used_margin":          float(total_locked_margin),
        "user_margin":          float(total_user_margin),
        "order_margin":         float(total_order_margin),
        "unrealised_pnl":       float(unrealised_pnl),
        "active_positions":     len(active_positions),
        "futures_balance":      float(futures_balance),
        "futures_available":    float(futures_available),
        "futures_wallet_raw":   _fw_usdt,
    }
