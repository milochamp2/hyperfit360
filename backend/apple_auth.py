"""Sign in with Apple: verifying the identity token the app hands us.

App Store guideline 4.8 requires a privacy-preserving login option wherever a
third-party one is offered. We offer Google, so Apple is mandatory on iOS.

The client signs in on-device and sends us Apple's identity token. That token is
a JWT signed by Apple with RS256, so the only thing that makes it trustworthy is
verifying the signature against Apple's published keys - never decoding it
unverified and believing the claims.

Config:
  APPLE_CLIENT_ID   the app's bundle identifier, which is the token's audience.
                    Defaults to the shipping bundle id.

Token revocation (Apple requires it when an account is deleted):
  APPLE_TEAM_ID       10-character Team ID from developer.apple.com > Membership
  APPLE_KEY_ID        Key ID of a "Sign in with Apple" key (Keys page)
  APPLE_PRIVATE_KEY   contents of that key's .p8 file. Newlines may be written
                      as \\n so it fits in one environment variable.

Without those three, sign-in still works; the refresh token that revocation
needs simply is not collected, and deletion skips the revoke call.
"""
import os
import logging
import time
from pathlib import Path

import httpx
import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.apple")

APPLE_KEYS_URL = "https://appleid.apple.com/auth/keys"
APPLE_ISSUER = "https://appleid.apple.com"

# The audience Apple puts in the token is the app's bundle id.
CLIENT_ID = os.environ.get("APPLE_CLIENT_ID") or "au.com.hyperfit.app"

# Cached across requests: Apple's keys rotate rarely, and refetching JWKS on
# every sign-in would add a round trip to Apple to each login.
_jwk_client: PyJWKClient | None = None


def _keys() -> PyJWKClient:
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = PyJWKClient(APPLE_KEYS_URL, cache_keys=True)
    return _jwk_client


def verify_identity_token(identity_token: str) -> dict:
    """Return the verified claims, or raise. Never trusts an unverified token.

    Apple only includes the email on the very first authorisation, so callers
    must fall back to the address stored against the Apple subject id after that.
    """
    if not identity_token:
        raise HTTPException(400, "Missing Apple identity token")
    try:
        # NOTE: PyJWKClientError is not an InvalidTokenError, so it has to be
        # caught separately or a forged token escapes as an unhandled 500.
        signing_key = _keys().get_signing_key_from_jwt(identity_token)
        claims = jwt.decode(
            identity_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=CLIENT_ID,
            issuer=APPLE_ISSUER,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "That Apple sign-in has expired, please try again")
    except jwt.InvalidAudienceError:
        # Almost always a bundle id mismatch between the build and APPLE_CLIENT_ID.
        logger.warning("apple token audience mismatch (expected %s)", CLIENT_ID)
        raise HTTPException(401, "Apple sign-in is not configured for this app")
    except PyJWKClientConnectionError as e:
        # Apple's key service is unreachable. That is our problem, not the
        # member's, and it is temporary - do not tell them their sign-in is bad.
        logger.error("could not reach Apple's key service: %s", e)
        raise HTTPException(503, "Apple sign-in is briefly unavailable, please try again")
    except PyJWKClientError as e:
        # No key matched the token's kid: it was not signed by Apple, or carries
        # no kid at all. Either way it is untrusted.
        logger.warning("apple token has no matching Apple key: %s", e)
        raise HTTPException(401, "Could not verify that Apple sign-in")
    except jwt.InvalidTokenError as e:
        logger.warning("apple token rejected: %s", e)
        raise HTTPException(401, "Could not verify that Apple sign-in")

    sub = claims.get("sub")
    if not sub:
        raise HTTPException(401, "Apple sign-in returned no user id")
    return {
        "sub": sub,
        "email": claims.get("email"),
        # Apple's own flag for a relay address (privaterelay.appleid.com). Worth
        # keeping: those addresses stop working if the user turns forwarding off.
        "is_private_email": bool(claims.get("is_private_email")),
        "email_verified": str(claims.get("email_verified", "")).lower() == "true",
    }


def display_name(full_name: dict | None) -> str | None:
    """Apple sends the name only on first sign-in, and only if the user shares it."""
    if not full_name:
        return None
    parts = [(full_name.get("givenName") or "").strip(),
             (full_name.get("familyName") or "").strip()]
    name = " ".join(p for p in parts if p).strip()
    return name or None


# ---------------------------------------------------------------- revocation --
APPLE_TOKEN_URL = "https://appleid.apple.com/auth/token"
APPLE_REVOKE_URL = "https://appleid.apple.com/auth/revoke"


def _revocation_keys() -> tuple[str, str, str] | None:
    team = os.environ.get("APPLE_TEAM_ID")
    key_id = os.environ.get("APPLE_KEY_ID")
    private = (os.environ.get("APPLE_PRIVATE_KEY") or "").replace("\\n", "\n").strip()
    return (team, key_id, private) if team and key_id and private else None


def revocation_configured() -> bool:
    return _revocation_keys() is not None


def _client_secret() -> str:
    """Apple's client secret is a short-lived JWT we sign with the .p8 key."""
    team, key_id, private = _revocation_keys()
    now = int(time.time())
    return jwt.encode(
        {"iss": team, "iat": now, "exp": now + 300, "aud": APPLE_ISSUER, "sub": CLIENT_ID},
        private, algorithm="ES256", headers={"kid": key_id})


async def refresh_token_for(authorization_code: str | None) -> str | None:
    """Swap the one-time code from sign-in for a refresh token we can revoke later.

    Best effort: a failure here must never block someone from signing in.
    """
    if not authorization_code or not revocation_configured():
        return None
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(APPLE_TOKEN_URL, data={
                "client_id": CLIENT_ID, "client_secret": _client_secret(),
                "code": authorization_code, "grant_type": "authorization_code"})
        if r.status_code != 200:
            logger.warning("apple code exchange failed: %s", r.status_code)
            return None
        return r.json().get("refresh_token")
    except Exception as e:                      # network, bad key, bad JSON
        logger.warning("apple code exchange error: %s", type(e).__name__)
        return None


async def revoke(refresh_token: str | None) -> bool:
    """Tell Apple the account is gone, which removes the app from the person's Apple ID."""
    if not refresh_token or not revocation_configured():
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(APPLE_REVOKE_URL, data={
                "client_id": CLIENT_ID, "client_secret": _client_secret(),
                "token": refresh_token, "token_type_hint": "refresh_token"})
        if r.status_code != 200:
            logger.warning("apple revoke failed: %s", r.status_code)
        return r.status_code == 200
    except Exception as e:
        logger.warning("apple revoke error: %s", type(e).__name__)
        return False
