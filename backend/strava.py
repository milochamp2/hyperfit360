"""Strava: OAuth connect and reading a member's runs.

A member connects their own Strava account; the runs they already record there
then fill in the timed pods in HYPERFIT360 - the Youth Program's runs and the
race simulation - instead of being typed in twice.

Read-only throughout. We never write to Strava, and we never read anybody's
activities but the member's own.

  STRAVA_CLIENT_ID
  STRAVA_CLIENT_SECRET
  STRAVA_REDIRECT_URI    defaults to <PUBLIC_BASE_URL>/api/member/strava/callback

Two things about Strava's API shape drive the code here:

* Access tokens are short-lived - six hours - and come with a refresh token.
  Every call has to be prepared to refresh first, so `_bearer` does that rather
  than each caller remembering.
* Their rate limits are per application, not per user: 200 requests every 15
  minutes and 2,000 a day across the whole gym. Activities are therefore read
  behind a short cache, the same way MyZone moves are.

Strava's API agreement also requires their branding be used where their data
appears, which is why BRAND below is served to the app rather than the app
inventing its own wording.
"""
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

import config

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.strava")

AUTH_URL = os.environ.get("STRAVA_AUTH_URL") or "https://www.strava.com/oauth/authorize"
TOKEN_URL = os.environ.get("STRAVA_TOKEN_URL") or "https://www.strava.com/oauth/token"
DEAUTH_URL = os.environ.get("STRAVA_DEAUTH_URL") or "https://www.strava.com/oauth/deauthorize"
API_BASE = (os.environ.get("STRAVA_API_BASE") or "https://www.strava.com/api/v3").rstrip("/")

# read alone is not enough to list activities: Strava gates those behind
# activity:read, and anything not marked Everyone behind activity:read_all.
# We ask for activity:read only - a member's private runs stay private.
SCOPE = os.environ.get("STRAVA_SCOPE") or "read,activity:read"

PUBLIC_BASE_URL = config.PUBLIC_BASE_URL
APP_WEB_URL = config.APP_WEB_URL

CLIENT_ID = os.environ.get("STRAVA_CLIENT_ID")
CLIENT_SECRET = os.environ.get("STRAVA_CLIENT_SECRET")
REDIRECT_URI = os.environ.get("STRAVA_REDIRECT_URI") or f"{PUBLIC_BASE_URL}/api/member/strava/callback"

# How long a fetched list of activities is reused before going back to Strava.
# A run appears on Strava within a minute or two of finishing; a few minutes
# stale costs the member nothing and keeps the gym inside the daily budget.
CACHE_MINUTES = int(os.environ.get("STRAVA_CACHE_MINUTES") or 5)

# Required by Strava's API agreement wherever their data is shown. Served to
# the app so the wording and the mark cannot drift apart from their rules.
BRAND = {
    "connect_label": "Connect with Strava",
    "powered_by": "Powered by Strava",
    "colour": "#FC4C02",
}


def configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _require_config():
    if not configured():
        raise HTTPException(503, "Strava is not configured on this server")


def status() -> dict:
    return {"configured": configured(), "brand": BRAND}


def authorize_url(state: str) -> str:
    """Where the member approves the connection.

    approval_prompt=auto so somebody reconnecting is not asked again, and
    Strava's own scope screen does the explaining.
    """
    _require_config()
    return AUTH_URL + "?" + urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": SCOPE,
        "state": state,
    })


async def _token_request(payload: dict) -> dict:
    _require_config()
    body = {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, **payload}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(TOKEN_URL, data=body)
    except httpx.HTTPError as e:
        logger.error("Strava token request failed: %s", e)
        raise HTTPException(502, "Could not reach Strava")
    if r.status_code >= 400:
        logger.error("Strava token request rejected: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "Strava refused the connection")
    return r.json()


async def exchange_code(code: str) -> dict:
    """Turn the callback's code into tokens, plus who the athlete is."""
    data = await _token_request({"code": code, "grant_type": "authorization_code"})
    athlete = data.get("athlete") or {}
    return {
        "access_token": data.get("access_token"),
        "refresh_token": data.get("refresh_token"),
        # Strava gives an absolute expiry in epoch seconds, not a duration.
        "expires_at": int(data.get("expires_at") or 0),
        "athlete_id": athlete.get("id"),
        "athlete_name": " ".join(x for x in (athlete.get("firstname"), athlete.get("lastname")) if x) or None,
    }


async def refresh(refresh_token: str) -> dict:
    data = await _token_request({"refresh_token": refresh_token, "grant_type": "refresh_token"})
    return {"access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token") or refresh_token,
            "expires_at": int(data.get("expires_at") or 0)}


def expired(conn: dict, skew_seconds: int = 120) -> bool:
    """True when the token is gone, or close enough that a call would race it."""
    return int(conn.get("expires_at") or 0) - skew_seconds <= int(datetime.now(timezone.utc).timestamp())


async def deauthorize(access_token: str) -> bool:
    """Tell Strava the connection is over.

    Disconnecting without this leaves the app listed in the member's Strava
    settings forever, which is theirs to be rid of, not ours to keep.
    """
    if not access_token:
        return False
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(DEAUTH_URL, data={"access_token": access_token})
        return r.status_code < 400
    except httpx.HTTPError as e:
        logger.error("Strava deauthorize failed: %s", e)
        return False


async def list_activities(access_token: str, after: datetime | None = None, per_page: int = 30) -> list[dict]:
    """The member's recent activities, newest first.

    Only what a timed pod needs: when it was, how long it took and how far.
    """
    _require_config()
    params = {"per_page": max(1, min(100, per_page))}
    if after:
        params["after"] = int(after.timestamp())
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{API_BASE}/athlete/activities",
                                 params=params,
                                 headers={"Authorization": f"Bearer {access_token}"})
    except httpx.HTTPError as e:
        logger.error("Strava activities request failed: %s", e)
        raise HTTPException(502, "Could not reach Strava")
    if r.status_code == 401:
        raise HTTPException(401, "Strava connection expired")
    if r.status_code == 429:
        # Their limit is per application, so one member can lock out the gym.
        raise HTTPException(429, "Strava is rate limiting us. Try again shortly.")
    if r.status_code >= 400:
        logger.error("Strava activities rejected: %s %s", r.status_code, r.text[:300])
        err = HTTPException(502, "Strava refused the request")
        err.upstream = f"GET /athlete/activities HTTP {r.status_code}: {r.text[:300]}"
        raise err

    out = []
    for a in r.json() or []:
        moving = a.get("moving_time") or 0
        out.append({
            "id": a.get("id"),
            "name": a.get("name"),
            "type": a.get("sport_type") or a.get("type"),
            "start": a.get("start_date_local") or a.get("start_date"),
            "minutes": round(moving / 60, 1) if moving else None,
            "distance_km": round((a.get("distance") or 0) / 1000, 2) or None,
            "elapsed_minutes": round((a.get("elapsed_time") or 0) / 60, 1) or None,
        })
    return out


def is_run(activity: dict) -> bool:
    """What counts as a run for filling in a timed pod.

    Treadmill sessions come back as VirtualRun, and those are exactly what a
    member does for the runs in these programs.
    """
    return (activity.get("type") or "") in ("Run", "TrailRun", "VirtualRun")
