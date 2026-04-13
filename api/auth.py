"""
Auth routes.
POST /auth/login  — validate API credentials and sync user profile.
GET  /auth/status — check if credentials are already loaded (e.g. from .env).
"""
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.user import sync_user_info

router = APIRouter(prefix="/auth", tags=["auth"])

# Cached user info after a successful login/auto-login
_authenticated_user: dict | None = None


def is_authenticated() -> bool:
    return _authenticated_user is not None


async def try_auto_login() -> bool:
    """
    Called at startup. If COINDCX_API_KEY/SECRET are set (from .env),
    attempt to authenticate and cache the user. Returns True on success.
    """
    global _authenticated_user
    api_key = os.environ.get("COINDCX_API_KEY") or os.environ.get("COINDCX_APIKEY")
    api_secret = os.environ.get("COINDCX_API_SECRET") or os.environ.get("COINDCX_SECRET_KEY")
    if not api_key or not api_secret:
        return False

    # Ensure the canonical env var names are set for the rest of the app
    os.environ["COINDCX_API_KEY"] = api_key
    os.environ["COINDCX_API_SECRET"] = api_secret

    try:
        _authenticated_user = await sync_user_info()
        return True
    except Exception:
        os.environ.pop("COINDCX_API_KEY", None)
        os.environ.pop("COINDCX_API_SECRET", None)
        return False


class LoginRequest(BaseModel):
    api_key: str
    api_secret: str


@router.post("/login")
async def login(body: LoginRequest):
    """
    Store API credentials in environment and sync user info from CoinDCX.
    For a single-user app the credentials are held in process memory for the session.
    """
    global _authenticated_user
    os.environ["COINDCX_API_KEY"] = body.api_key
    os.environ["COINDCX_API_SECRET"] = body.api_secret

    try:
        _authenticated_user = await sync_user_info()
    except Exception as exc:
        _authenticated_user = None
        os.environ.pop("COINDCX_API_KEY", None)
        os.environ.pop("COINDCX_API_SECRET", None)
        raise HTTPException(status_code=401, detail="Invalid API credentials") from exc

    return {"status": "ok", "user": _authenticated_user}


@router.get("/status")
async def status():
    """Return authentication state. Frontend polls this on load."""
    if _authenticated_user:
        return {"authenticated": True, "user": _authenticated_user}
    return {"authenticated": False, "user": None}
