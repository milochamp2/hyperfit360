"""Google Sign-In: verifying the ID token the app hands us.

This replaces the Emergent OAuth proxy, so the Google Cloud project, the client
IDs and the consent screen all belong to HYPERFIT360.

Config:
  GOOGLE_CLIENT_IDS   comma-separated OAuth client IDs that may sign in here.
                      One per platform - iOS, Android and Web each get their own
                      in Google Cloud, and any of them can legitimately appear as
                      the token's audience, so all three go in this list.

Same rule as Apple: the token is a JWT signed by Google, and the only thing that
makes it trustworthy is checking that signature against Google's published keys.
Decoding it unverified and believing the claims would let anyone sign in as
anyone.
"""
import logging
import os
from pathlib import Path

import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.google")

GOOGLE_KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
# Google issues tokens under both spellings and treats them as equivalent.
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

CLIENT_IDS = [c.strip() for c in (os.environ.get("GOOGLE_CLIENT_IDS") or "").split(",") if c.strip()]

_jwk_client: PyJWKClient | None = None


def configured() -> bool:
    return bool(CLIENT_IDS)


def status() -> dict:
    return {"configured": configured(), "client_count": len(CLIENT_IDS)}


def _keys() -> PyJWKClient:
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = PyJWKClient(GOOGLE_KEYS_URL, cache_keys=True)
    return _jwk_client


def verify_id_token(id_token: str) -> dict:
    """Return the verified claims, or raise. Never trusts an unverified token."""
    if not configured():
        raise HTTPException(503, "Google sign-in is not set up on this server")
    if not id_token:
        raise HTTPException(400, "Missing Google ID token")

    try:
        signing_key = _keys().get_signing_key_from_jwt(id_token)
        # audience takes the whole list: the same account signing in from iOS,
        # Android or the web arrives with a different client id each time.
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=CLIENT_IDS,
            options={"require": ["exp", "iat", "sub", "aud"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "That Google sign-in has expired, please try again")
    except jwt.InvalidAudienceError:
        logger.warning("google token audience is not one of ours")
        raise HTTPException(401, "Google sign-in is not configured for this app")
    except PyJWKClientConnectionError as e:
        logger.error("could not reach Google's key service: %s", e)
        raise HTTPException(503, "Google sign-in is briefly unavailable, please try again")
    except PyJWKClientError as e:
        # No key matched: not signed by Google. Untrusted.
        logger.warning("google token has no matching Google key: %s", e)
        raise HTTPException(401, "Could not verify that Google sign-in")
    except jwt.InvalidTokenError as e:
        logger.warning("google token rejected: %s", e)
        raise HTTPException(401, "Could not verify that Google sign-in")

    # PyJWT does not check `iss`, so it is checked here rather than assumed.
    if claims.get("iss") not in GOOGLE_ISSUERS:
        logger.warning("google token issuer is wrong: %s", claims.get("iss"))
        raise HTTPException(401, "Could not verify that Google sign-in")

    sub = claims.get("sub")
    email = (claims.get("email") or "").strip().lower()
    if not sub:
        raise HTTPException(401, "Google sign-in returned no user id")
    # An unverified address must not be trusted to match an existing account -
    # anyone can put someone else's address on a Google profile they control.
    if email and not claims.get("email_verified"):
        logger.warning("google token carries an unverified email")
        email = ""

    return {
        "sub": sub,
        "email": email,
        "name": claims.get("name"),
        "picture": claims.get("picture"),
    }
