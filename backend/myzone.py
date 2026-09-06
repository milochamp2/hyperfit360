"""MyZone: OAuth connect and belt-data sync.

Members connect their own MyZone account; their sessions then appear in
HYPERFIT360 instead of being typed in by hand.

Config comes from env (all optional at import time - a missing key must never stop
the module importing, or a handler that imports it turns into an unhandled 500):

  MYZONE_CLIENT_ID
  MYZONE_CLIENT_SECRET
  MYZONE_REDIRECT_URI    defaults to <PUBLIC_BASE_URL>/api/member/myzone/callback

  MYZONE_AUTH_URL        \\
  MYZONE_TOKEN_URL        > override these from MyZone's own API documentation
  MYZONE_API_BASE        /
  MYZONE_SCOPE

  ------------------------------------------------------------------
  IMPORTANT: the four URL/scope defaults below are PLACEHOLDERS. MyZone does not
  publish its API openly, so they have not been verified against the real
  service. Take the exact values from your MyZone developer account and set them
  in .env - the OAuth2 authorization-code flow itself is standard, so only these
  constants and `public_session` (the field mapping) should need changing.
  ------------------------------------------------------------------
"""
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.myzone")

# --- placeholders: replace from MyZone's documentation -----------------------
AUTH_URL = os.environ.get("MYZONE_AUTH_URL") or "https://openapi.myzone.org/oauth/authorize"
TOKEN_URL = os.environ.get("MYZONE_TOKEN_URL") or "https://openapi.myzone.org/oauth/token"
API_BASE = (os.environ.get("MYZONE_API_BASE") or "https://openapi.myzone.org/v1").rstrip("/")
SCOPE = os.environ.get("MYZONE_SCOPE") or "read"
# ----------------------------------------------------------------------------

CLIENT_ID = os.environ.get("MYZONE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("MYZONE_CLIENT_SECRET")
PUBLIC_BASE_URL = (os.environ.get("PUBLIC_BASE_URL") or "http://127.0.0.1:8001").rstrip("/")
REDIRECT_URI = os.environ.get("MYZONE_REDIRECT_URI") or f"{PUBLIC_BASE_URL}/api/member/myzone/callback"
APP_WEB_URL = (os.environ.get("APP_WEB_URL") or "http://localhost:8081").rstrip("/")


def configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _require_config():
    if not configured():
        raise HTTPException(503, "MyZone is not configured on this server")


def status() -> dict:
    return {"configured": configured(), "api_base": API_BASE}


def authorize_url(state: str) -> str:
    """Where the member is sent to approve the connection."""
    _require_config()
    return AUTH_URL + "?" + urlencode({
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE,
        "state": state,
    })


async def _token_request(payload: dict) -> dict:
    _require_config()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(TOKEN_URL, data={
                "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, **payload})
    except Exception as e:
        logger.error("could not reach MyZone: %s", e)
        raise HTTPException(503, "Could not reach MyZone, please try again")
    if r.status_code >= 400:
        logger.warning("myzone token request failed %s: %s", r.status_code, r.text[:200])
        raise HTTPException(502, "MyZone refused the connection")
    return r.json()


async def exchange_code(code: str) -> dict:
    return await _token_request({"grant_type": "authorization_code", "code": code,
                                 "redirect_uri": REDIRECT_URI})


async def refresh_token(refresh: str) -> dict:
    return await _token_request({"grant_type": "refresh_token", "refresh_token": refresh})


def is_expired(expires_at: int | None) -> bool:
    """Refresh a minute early, so a token cannot lapse mid-request."""
    if not expires_at:
        return False
    return datetime.now(timezone.utc).timestamp() > (expires_at - 60)


async def list_sessions(access_token: str, limit: int = 30) -> list[dict]:
    """Recent belt sessions. Endpoint name comes from MyZone's docs."""
    _require_config()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{API_BASE}/sessions",
                                 headers={"Authorization": f"Bearer {access_token}"},
                                 params={"limit": limit})
    except Exception as e:
        logger.error("could not reach MyZone: %s", e)
        raise HTTPException(503, "Could not reach MyZone, please try again")
    if r.status_code == 401:
        raise HTTPException(401, "MyZone access expired, please reconnect")
    if r.status_code >= 400:
        logger.warning("myzone sessions failed %s: %s", r.status_code, r.text[:200])
        raise HTTPException(502, "MyZone could not return your sessions")
    body = r.json()
    # Providers differ on whether a list is bare or wrapped; accept both.
    return body if isinstance(body, list) else (body.get("sessions") or body.get("data") or [])


def public_session(s: dict) -> dict:
    """Map one MyZone session onto the four numbers the app already shows.

    Field names are the part most likely to differ from the real API - they are
    all read here so adapting is a single-function change. Several spellings are
    accepted because providers are inconsistent about casing.
    """
    def pick(*names, default=None):
        for n in names:
            if s.get(n) not in (None, ""):
                return s[n]
        return default

    return {
        "id": str(pick("id", "sessionId", "session_id", default="")),
        "date": pick("date", "startDate", "start_time", "startTime"),
        "meps": pick("meps", "MEPs", "effortPoints", "effort_points", default=0),
        "effort": pick("effort", "averageEffort", "avg_effort", "intensity", default=0),
        "duration_min": pick("duration", "durationMinutes", "duration_min", default=0),
        "calories": pick("calories", "kcal", "caloriesBurned", default=0),
    }
