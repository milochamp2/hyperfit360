"""Strava OAuth + activity fetch.

Config comes from env (all optional at import time — a missing key must never stop
the module importing, or a handler that imports it turns into an unhandled 500):

  STRAVA_CLIENT_ID       from https://www.strava.com/settings/api
  STRAVA_CLIENT_SECRET
  STRAVA_REDIRECT_URI    defaults to <PUBLIC_BASE_URL>/api/member/strava/callback
  APP_WEB_URL            where to bounce the member back to after authorising
"""
import os
import logging
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.strava")

AUTH_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
DEAUTH_URL = "https://www.strava.com/oauth/deauthorize"
API_BASE = "https://www.strava.com/api/v3"

CLIENT_ID = os.environ.get("STRAVA_CLIENT_ID")
CLIENT_SECRET = os.environ.get("STRAVA_CLIENT_SECRET")
PUBLIC_BASE_URL = (os.environ.get("PUBLIC_BASE_URL") or "http://127.0.0.1:8001").rstrip("/")
REDIRECT_URI = os.environ.get("STRAVA_REDIRECT_URI") or f"{PUBLIC_BASE_URL}/api/member/strava/callback"
APP_WEB_URL = (os.environ.get("APP_WEB_URL") or "http://localhost:8081").rstrip("/")

# Read-only: profile + activity list. We never write to a member's Strava.
SCOPE = "read,activity:read"


def configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _require_config():
    if not configured():
        raise HTTPException(503, "Strava is not configured on this server")


def authorize_url(state: str) -> str:
    _require_config()
    return AUTH_URL + "?" + urlencode({
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "approval_prompt": "auto",
        "scope": SCOPE,
        "state": state,
    })


async def _token_request(payload: dict) -> dict:
    _require_config()
    payload = {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, **payload}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(TOKEN_URL, data=payload)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"Strava token exchange failed: {e.response.status_code} {e.response.text}")
        raise HTTPException(502, "Strava rejected the authorisation. Please try connecting again.")
    except Exception as e:
        logger.error(f"Strava token error: {e}")
        raise HTTPException(502, "Couldn't reach Strava. Please try again.")


async def exchange_code(code: str) -> dict:
    return await _token_request({"code": code, "grant_type": "authorization_code"})


async def refresh_token(refresh: str) -> dict:
    return await _token_request({"refresh_token": refresh, "grant_type": "refresh_token"})


def is_expired(expires_at: int | None) -> bool:
    if not expires_at:
        return True
    # 60s of slack so we don't hand out a token that dies mid-request.
    return datetime.now(timezone.utc).timestamp() >= (expires_at - 60)


async def list_activities(access_token: str, per_page: int = 20) -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{API_BASE}/athlete/activities",
                                 headers={"Authorization": f"Bearer {access_token}"},
                                 params={"per_page": min(per_page, 50), "page": 1})
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"Strava activities failed: {e.response.status_code}")
        raise HTTPException(502, "Couldn't load your Strava activities.")
    except Exception as e:
        logger.error(f"Strava activities error: {e}")
        raise HTTPException(502, "Couldn't reach Strava. Please try again.")


def public_activity(a: dict) -> dict:
    """Trim Strava's very large activity object to what the app shows."""
    return {
        "id": a.get("id"),
        "name": a.get("name"),
        "type": a.get("sport_type") or a.get("type"),
        "distance_m": a.get("distance"),
        "moving_time_sec": a.get("moving_time"),
        "elapsed_time_sec": a.get("elapsed_time"),
        "elevation_m": a.get("total_elevation_gain"),
        "avg_hr": a.get("average_heartrate"),
        "max_hr": a.get("max_heartrate"),
        "calories": a.get("calories"),
        "start_date": a.get("start_date_local"),
    }


async def deauthorize(access_token: str) -> None:
    """Revoke our access at Strava's end. Best-effort: the member has already asked to
    disconnect, so a Strava outage must not block us from dropping the local tokens."""
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            await client.post(DEAUTH_URL, params={"access_token": access_token})
    except Exception as e:
        logger.warning(f"Strava deauthorize failed (tokens dropped locally anyway): {e}")
