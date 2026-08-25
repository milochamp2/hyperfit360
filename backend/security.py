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
    # Emergent-managed Google sign-in: opaque session_token stored in user_sessions.
    sess = await db.user_sessions.find_one({"session_token": token}, NO_ID)
    if sess:
        exp = sess.get("expires_at")
        if exp is not None and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp is not None and exp < datetime.now(timezone.utc):
            raise HTTPException(status_code=401, detail="Session expired",
                                headers={"WWW-Authenticate": "Bearer"})
        u = await db.users.find_one({"id": sess["user_id"], "disabled": {"$ne": True}}, NO_ID)
        if not u:
            raise HTTPException(status_code=401, detail="User not found or disabled")
        return u
    # Otherwise: custom JWT (email/password auth).
    p = decode_token(token)
    u = await db.users.find_one({"id": p["sub"], "disabled": {"$ne": True}}, NO_ID)
    if not u:
        raise HTTPException(status_code=401, detail="User not found or disabled")
    return u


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
        "unlocked_programs": u.get("unlocked_programs", []),
        "twelve_week_enrolled": bool(u.get("twelve_week_enrolled", False)),
        "profile": u.get("profile", {}),
    }
