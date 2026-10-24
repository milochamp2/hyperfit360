import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext

from db import db, NO_ID

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALG = "HS256"
JWT_ISS = "hyperfit-mitcham"
JWT_AUD = "hyperfit-app"
ACCESS_DAYS = 14  # member sessions are long-lived; staff MFA adds a second factor

ROLES = {"member", "youth_athlete", "coach", "admin", "external_partner", "guardian"}
STAFF = {"coach", "admin"}

class _NoBcryptVersionNoise(logging.Filter):
    """Drop passlib's spurious "error reading bcrypt version" traceback.

    passlib 1.7.4 reads `bcrypt.__about__.__version__`, which bcrypt removed in
    4.1. passlib catches the AttributeError - its own message says "(trapped)" -
    and carries on, so hashing is unaffected: we still get $2b$12$ hashes that
    verify correctly. What it leaves behind is a full traceback at ERROR level
    on every boot, which in a production log reads like a failure and buries the
    ones that are.

    Only that one record is dropped. Anything else passlib has to say still
    comes through.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        return "error reading bcrypt version" not in record.getMessage()


logging.getLogger("passlib.handlers.bcrypt").addFilter(_NoBcryptVersionNoise())

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
DUMMY_HASH = pwd.hash("not-a-real-password-placeholder")
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def hash_password(p: str) -> str:
    return pwd.hash(p[:72])


def verify_password(p: str, hashed: str) -> bool:
    try:
        return pwd.verify(p[:72], hashed)
    except Exception:
        return False


def make_token(sub: str, token_type: str = "access", minutes: int | None = None, extra: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    exp = now + (timedelta(minutes=minutes) if minutes else timedelta(days=ACCESS_DAYS))
    claims = {
        "sub": sub, "type": token_type, "iss": JWT_ISS, "aud": JWT_AUD,
        "iat": now, "exp": exp, "jti": secrets.token_urlsafe(12),
        # `iat` is whole seconds; a token issued in the same second as a
        # password change has to be told apart from one issued just after it.
        "iat_ms": int(now.timestamp() * 1000),
    }
    claims.update(extra or {})
    return jwt.encode(claims, JWT_SECRET, algorithm=JWT_ALG)


def decode_token(token: str, expected_type: str = "access") -> dict:
    try:
        p = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG], issuer=JWT_ISS, audience=JWT_AUD)
        if p.get("type") != expected_type:
            raise ValueError("wrong token type")
        return p
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})


async def current_user(token: str | None = Depends(oauth2)) -> dict:
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    # Every sign-in - password, Google and Apple alike - issues one of our own
    # JWTs. The opaque session_token path the Emergent proxy used is gone, and
    # nothing writes user_sessions any more.
    p = decode_token(token)
    u = await db.users.find_one({"id": p["sub"], "disabled": {"$ne": True}}, NO_ID)
    if not u:
        raise HTTPException(status_code=401, detail="User not found or disabled")
    # A password change or reset ends every session that existed before it.
    # Without this a stolen 14-day token outlives the password it was got with.
    issued_ms = p.get("iat_ms", p.get("iat", 0) * 1000)
    if issued_ms < u.get("tokens_valid_after_ms", 0):
        raise HTTPException(status_code=401, detail="Session ended. Please sign in again.",
                            headers={"WWW-Authenticate": "Bearer"})
    return u


async def end_sessions(user_id: str) -> None:
    """Invalidate every token issued for this user before now."""
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    await db.users.update_one({"id": user_id}, {"$set": {"tokens_valid_after_ms": now_ms}})


def require_roles(*allowed):
    async def dep(u: dict = Depends(current_user)) -> dict:
        if u["role"] not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return u
    return dep


def public_user(u: dict) -> dict:
    return {
        "id": u["id"], "email": u["email"], "mobile": u.get("mobile"), "role": u["role"],
        "name": u.get("name"), "onboarded": bool(u.get("onboarded", False)),
        "pathway": u.get("pathway"), "mfa_enabled": bool(u.get("mfa_enabled", False)),
        "coach_id": u.get("coach_id"), "avatar": u.get("avatar"),
        "app_unlocked": bool(u.get("app_unlocked", False)),
        # Apple and Google accounts have none, so the app knows not to ask for one.
        "has_password": bool(u.get("hashed_password")),
        # What this member actually agreed to, so the app shows their record
        # rather than a hard-coded "accepted".
        "consent": {"waiver": u.get("waiver") or {}, "privacy": u.get("privacy") or {}},
        "unlocked_programs": u.get("unlocked_programs", []),
        "twelve_week_enrolled": bool(u.get("twelve_week_enrolled", False)),
        "profile": u.get("profile", {}),
    }
