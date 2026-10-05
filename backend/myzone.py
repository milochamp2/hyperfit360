"""MyZone: OAuth connect and belt-data sync.

Members connect their own MyZone account; their moves then appear in
HYPERFIT360 instead of being typed in by hand.

The values below are MyZone's real published endpoints (docs.myzone.org), not
guesses. Each is still env-overridable so a change on their side does not need
a redeploy.

  MYZONE_CLIENT_ID
  MYZONE_CLIENT_SECRET
  MYZONE_REDIRECT_URI    defaults to <PUBLIC_BASE_URL>/api/member/myzone/callback

Two things about their API shape drive the code here:

* PKCE is required, so `authorize_url` returns a verifier the caller must keep
  until the callback and hand back to `exchange_code`.
* Moves are addressed by account, not by "me" - `GET /v1/moves/{accountId}` -
  so connecting has to resolve an accountId first and store it.

MyZone has no sandbox, and the starter tier allows 100 requests a minute and
50,000 a month across the whole gym. Both are the reason `list_moves` is
called behind a cache rather than on every screen focus.
"""
import base64
import hashlib
import logging
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

import config

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.myzone")

AUTH_URL = os.environ.get("MYZONE_AUTH_URL") or "https://auth.myzone.org/authorize"
TOKEN_URL = os.environ.get("MYZONE_TOKEN_URL") or "https://auth.myzone.org/access_token"
REVOKE_URL = os.environ.get("MYZONE_REVOKE_URL") or "https://auth.myzone.org/revoke"
API_BASE = (os.environ.get("MYZONE_API_BASE") or "https://ext-api.myzone.org/v1").rstrip("/")

# read-only throughout: openid/profile identify the person, read:accounts resolves
# their accountId, and the two moves scopes cover sessions and heart rate.
SCOPE = os.environ.get("MYZONE_SCOPE") or "openid profile read:accounts read:moves read:moves:hr"

# Resolved once in config.py so a hosted deploy never falls back to localhost.
PUBLIC_BASE_URL = config.PUBLIC_BASE_URL
APP_WEB_URL = config.APP_WEB_URL

CLIENT_ID = os.environ.get("MYZONE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("MYZONE_CLIENT_SECRET")
REDIRECT_URI = os.environ.get("MYZONE_REDIRECT_URI") or f"{PUBLIC_BASE_URL}/api/member/myzone/callback"

# How long a fetched list of moves is reused before going back to MyZone.
# Belt data lands minutes after a session, so a few minutes stale costs the
# member nothing and keeps the whole gym inside the monthly request budget.
CACHE_MINUTES = int(os.environ.get("MYZONE_CACHE_MINUTES") or 5)


class ProviderError(HTTPException):
    """A failure that carries what the provider said, not only what we show.

    `detail` is for the member, who is standing in a gym and wants a sentence.
    `upstream` is for the connection trail, where the provider's own error code
    is the entire diagnosis.
    """

    def __init__(self, status_code: int, detail: str, upstream: str = ""):
        super().__init__(status_code=status_code, detail=detail)
        self.upstream = upstream


def configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _require_config():
    if not configured():
        raise HTTPException(503, "MyZone is not configured on this server")


def status() -> dict:
    return {"configured": configured(), "api_base": API_BASE}


# --- PKCE --------------------------------------------------------------------

def _b64url(raw: bytes) -> str:
    """base64url with no padding, which is what RFC 7636 asks for."""
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def new_verifier() -> str:
    return _b64url(secrets.token_bytes(32))


def challenge_for(verifier: str) -> str:
    return _b64url(hashlib.sha256(verifier.encode()).digest())


def authorize_url(state: str) -> tuple[str, str]:
    """Where the member approves the connection.

    Returns (url, code_verifier). The verifier never leaves our server - it has
    to be stored against the state and replayed at the callback, which is the
    whole point of PKCE.
    """
    _require_config()
    verifier = new_verifier()
    url = AUTH_URL + "?" + urlencode({
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE,
        "state": state,
        "code_challenge": challenge_for(verifier),
        "code_challenge_method": "S256",
    })
    return url, verifier


# --- tokens ------------------------------------------------------------------

async def _token_request(payload: dict) -> dict:
    _require_config()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            # client_secret_post: MyZone supports it alongside basic, and it keeps
            # the credentials in one place rather than split across a header.
            r = await client.post(TOKEN_URL, data={
                "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, **payload})
    except Exception as e:
        logger.error("could not reach MyZone: %s", e)
        raise HTTPException(503, "Could not reach MyZone, please try again")
    if r.status_code >= 400:
        logger.warning("myzone token request failed %s: %s", r.status_code, r.text[:200])
        raise ProviderError(502, "MyZone refused the connection",
                            f"token endpoint HTTP {r.status_code}: {r.text[:300]}")
    return with_expiry(r.json())


def with_expiry(tok: dict) -> dict:
    """Turn the relative `expires_in` into an absolute timestamp.

    OAuth returns a lifetime in seconds; storing that verbatim makes it look
    permanently valid on the next read, so the token would never be refreshed.
    """
    tok = dict(tok)
    secs = tok.get("expires_in")
    if secs:
        try:
            tok["expires_at"] = int(datetime.now(timezone.utc).timestamp()) + int(secs)
        except (TypeError, ValueError):
            pass
    return tok


async def exchange_code(code: str, verifier: str) -> dict:
    return await _token_request({"grant_type": "authorization_code", "code": code,
                                 "redirect_uri": REDIRECT_URI, "code_verifier": verifier})


async def refresh_token(refresh: str) -> dict:
    return await _token_request({"grant_type": "refresh_token", "refresh_token": refresh})


async def revoke(token: str) -> bool:
    """Best effort: a member disconnecting must succeed locally regardless."""
    if not configured() or not token:
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(REVOKE_URL, data={
                "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, "token": token})
        return r.status_code < 400
    except Exception as e:
        logger.warning("myzone revoke failed (ignored): %s", e)
        return False


def is_expired(expires_at: int | None) -> bool:
    """Refresh a minute early, so a token cannot lapse mid-request."""
    if not expires_at:
        return False
    return datetime.now(timezone.utc).timestamp() > (expires_at - 60)


# --- API ---------------------------------------------------------------------

async def _get(access_token: str, path: str, params: dict | None = None) -> dict:
    _require_config()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{API_BASE}{path}",
                                 headers={"Authorization": f"Bearer {access_token}"},
                                 params=params or {})
    except Exception as e:
        logger.error("could not reach MyZone: %s", e)
        raise HTTPException(503, "Could not reach MyZone, please try again")
    if r.status_code == 401:
        raise HTTPException(401, "MyZone access expired, please reconnect")
    if r.status_code == 429:
        # Their limit, not the member's fault - say so plainly.
        raise HTTPException(429, "MyZone is rate limiting us, please try again shortly")
    if r.status_code >= 400:
        logger.warning("myzone GET %s failed %s: %s", path, r.status_code, r.text[:200])
        raise ProviderError(502, "MyZone could not return your data",
                            f"GET {path} HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


async def get_account_id(access_token: str) -> str | None:
    """Resolve the connected member's own accountId.

    Moves are addressed per account, so this has to happen once at connect time
    and be stored. A user token scopes the list to that user, so the first item
    is theirs.
    """
    body = await _get(access_token, "/accounts", {"limit": 1})
    items = body.get("items") or []
    if not items:
        return None
    return items[0].get("accountId")


def account_name(acct: dict) -> str:
    parts = [acct.get("firstname"), acct.get("surname")]
    name = " ".join(p for p in parts if p).strip()
    return name or acct.get("nickname") or "MyZone account"


async def get_account(access_token: str) -> dict:
    body = await _get(access_token, "/accounts", {"limit": 1})
    items = body.get("items") or []
    return items[0] if items else {}


async def list_moves(access_token: str, account_id: str, limit: int = 30) -> list[dict]:
    """Recent belt sessions, newest first."""
    body = await _get(access_token, f"/moves/{account_id}",
                      {"limit": max(1, min(limit, 100)), "offset": 0})
    return body.get("items") or []


def public_session(s: dict) -> dict:
    """Map one MyZone move onto the numbers the app shows.

    The primary names are MyZone's own; the alternatives are kept because the
    same mapper is used on cached documents written before this shape was known.
    """
    def pick(*names, default=None):
        for n in names:
            if s.get(n) not in (None, ""):
                return s[n]
        return default

    return {
        "id": str(pick("moveId", "id", "sessionId", "session_id", default="")),
        "date": pick("start", "date", "startDate", "start_time", "startTime"),
        "meps": pick("meps", "MEPs", "effortPoints", "effort_points", default=0),
        "effort": pick("avgEffort", "effort", "averageEffort", "avg_effort", default=0),
        "duration_min": pick("duration", "durationMinutes", "duration_min", default=0),
        "calories": pick("calories", "kcal", "caloriesBurned", default=0),
        "avg_hr": pick("avgHr", "avg_hr", default=None),
        "peak_hr": pick("peakHr", "peak_hr", default=None),
        "title": pick("title", default=None),
    }
