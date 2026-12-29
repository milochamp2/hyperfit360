import json
import logging
import re
from collections import defaultdict
from datetime import datetime, timezone

import os

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from starlette.middleware.cors import CORSMiddleware
from pymongo import ReturnDocument

from db import db, NO_ID, now_iso, audit, compute_checkin_flags
from security import (
    STAFF, hash_password, verify_password, make_token, decode_token, current_user,
    require_roles, public_user, end_sessions,
)
import clock
import config
import legal
from seed import seed, ensure_classes
import apple_auth
import google_auth
import media
import myzone
import strava
import whatsapp
import ai
import assistant
from content import (
    HYROX_STATIONS, hyrox_target_seconds, fmt_mmss,
    NUTRITION_SECTIONS, DAILY_HABITS, NUTRITION_DISCLAIMER,
    RECOVERY_MODALITIES, PARTNERS, PARTNER_FILTERS,
    RECOVERY_ACTIVITIES, READINESS_KEYS, compute_readiness, readiness_band, MEAL_SLOTS,
    CALORIE_LEVELS, CALORIE_MIN, CALORIE_MAX, CALORIE_STEP, normalise_calories, calories_in_range,
    NUTRITION_GOALS, macro_targets, find_nutrition_plan, NUTRITION_PLAN_DISCLAIMER,
    class_types, CLASS_SESSION_DEFS, GYM_INFO, HOME_WELCOME, welcome_copy,
    STRENGTH_BLOCKS, active_strength_week, active_strength_weeks, club_week_sessions,
    strength_schedule, strength_program_name,
    FEEL_OPTIONS, FEEL_PROMPT, EFFORT_PROMPT,
    youth_week as youth_week_plan, YOUTH_PROGRAM_ID,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("hyperfit")

# The interactive docs list every endpoint, admin ones included - a map for
# anyone probing the API. Off unless a developer asks for them.
_DOCS = os.environ.get("ENABLE_API_DOCS") == "1"
app = FastAPI(title="HyperFit Mitcham API", docs_url="/docs" if _DOCS else None,
              redoc_url="/redoc" if _DOCS else None, openapi_url="/openapi.json" if _DOCS else None)
api = APIRouter(prefix="/api")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Headers every response carries.

    API responses hold members' health and contact details, so nothing is
    cached. The few HTML pages (share links, legal, OAuth landings) use inline
    styles only, never scripts, and must not be framed or indexed.
    """
    response = await call_next(request)
    h = response.headers
    h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "no-referrer")
    h.setdefault("Content-Security-Policy",
                 "default-src 'none'; img-src 'self' https: data:; "
                 "style-src 'unsafe-inline' https://fonts.googleapis.com; "
                 "font-src https: data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
    if request.url.path.startswith("/api/"):
        h.setdefault("Cache-Control", "no-store")
    if request.url.path.startswith("/api/share/"):
        h.setdefault("X-Robots-Tag", "noindex, nofollow")
    return response


def client_ip(request: Request) -> str:
    """The caller's address. Render sits behind Cloudflare, which sets the
    first header; the second is Render's own proxy."""
    return (request.headers.get("CF-Connecting-IP")
            or (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            or (request.client.host if request.client else "unknown"))


async def attempts_in_window(key: str, window_minutes: int) -> int:
    from datetime import timedelta
    since = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    return await db.rate_limits.count_documents({"key": key, "at": {"$gte": since}})


async def record_attempt(key: str) -> None:
    await db.rate_limits.insert_one({"key": key, "at": datetime.now(timezone.utc)})


async def rate_limited(key: str, limit: int, window_minutes: int) -> bool:
    """Record one attempt under `key`; True once more than `limit` fall inside the window.

    Keyed on an address, loopback is exempt: on Render the caller is never
    127.0.0.1 (Cloudflare names them), and a local test run registers dozens.
    """
    if key.endswith(":127.0.0.1") or key.endswith(":::1"):
        return False
    await record_attempt(key)
    return await attempts_in_window(key, window_minutes) > limit

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


# ============================ Models ============================
class RegisterIn(BaseModel):
    email: EmailStr
    # Optional: Apple asks apps not to require details the service can run
    # without, and Apple/Google sign-ups never supply one either.
    mobile: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    name: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class OnboardingIn(BaseModel):
    dob: str
    emergency_contact: dict
    pathway: str | None = None
    goals: list[str] = []
    training_history: str | None = None
    injuries: str | None = None
    restrictions: str | None = None
    preferred_days: list[str] = []
    equipment: list[str] = []
    sport: str | None = None
    dietary: dict | None = None
    par_q: dict = {}
    waiver_accepted: bool = False
    privacy_accepted: bool = False
    sharing: dict = {}
    guardian: dict | None = None
    guardian_consent: bool | None = None


class SetEntry(BaseModel):
    load: float = 0
    reps: int = 0
    rpe: float | None = None
    machine: str | None = None


class LogEntry(BaseModel):
    exercise_id: str
    exercise_name: str
    sets: list[SetEntry] = []
    rounds: int | None = Field(default=None, ge=0, le=999)   # AMRAP pods count rounds, not sets
    # A run or a conditioning block: how long it took, and how far if they know.
    minutes: int | None = Field(default=None, ge=0, le=600)
    distance_km: float | None = Field(default=None, ge=0, le=200)
    rpe: float | None = Field(default=None, ge=0, le=10)
    completed: bool = True
    substitution: str | None = None
    pain_flag: bool = False
    notes: str | None = None


class WorkoutLogIn(BaseModel):
    session_id: str
    session_title: str
    week: int
    day: str
    entries: list[LogEntry]
    session_rpe: float | None = None
    avg_bpm: int | None = None
    max_bpm: int | None = None
    meps: int | None = None
    # A class logged as a check-in: how it felt, and how hard it was out of ten.
    feel: str | None = Field(default=None, max_length=40)
    effort: float | None = Field(default=None, ge=0, le=10)
    duration_min: int | None = None
    kcal: int | None = None
    session_notes: str | None = None


class CheckinIn(BaseModel):
    week: int
    training_pct: int
    energy: int
    sleep: int
    stress: int
    nutrition: int
    soreness: dict = {"area": None, "severity": 0}
    weekly_win: str = ""
    main_barrier: str = ""
    help_requested: bool = False
    help_message: str | None = None


class ReplyIn(BaseModel):
    message: str
    action_item: str | None = None
    program_adjustment: str | None = None


class TestResult(BaseModel):
    key: str
    name: str
    unit: str
    value: float


class AssessmentIn(BaseModel):
    member_id: str
    battery_id: str
    week: int  # 1 or 12
    results: list[TestResult]
    notes: str | None = None
    complete: bool = True


class PlanIn(BaseModel):
    id: str | None = None
    name: str
    price: float | None = None
    cycle: str = "week"
    currency: str = "AUD"
    locked_for_life: bool = False
    trial: bool = False
    coached: bool = False
    inclusions: list[str] = []
    entitlements: list[str] = []
    note: str | None = None
    active: bool = True


class ExerciseIn(BaseModel):
    id: str | None = None
    name: str
    category: str = "other"
    cues: str | None = None
    video: str | None = None
    alternatives: list[str] = []


def _working_pods(session: dict | None) -> int:
    """Pods a member logs against. The core finisher is guidance, not a pod."""
    if not session:
        return 0
    return sum(1 for p in session.get("pods", []) if not p.get("finisher"))


# ============================ Auth ============================
@api.get("/")
async def root():
    return {"app": "HyperFit Mitcham", "status": "ok"}


@api.post("/auth/register")
async def register(body: RegisterIn, request: Request):
    email = body.email.lower()
    # A gym's sign-ups come a few at a time; a burst from one address is a script.
    if await rate_limited(f"register-ip:{client_ip(request)}", 20, 60):
        raise HTTPException(429, "Too many sign-ups from this connection. Try again later.")
    if await db.users.find_one({"email": email}):
        raise HTTPException(409, "Email already registered")
    import uuid
    # Fresh-start bootstrap: the FIRST account created on an empty database becomes
    # the admin. Uses an atomic single-document claim (no count-then-insert race).
    #
    # The claim alone is not enough. seed.py creates the club's admin directly,
    # never through this route, so on a seeded database the claim was still
    # unclaimed and the next person to sign up was handed admin rights - which
    # is exactly what happened to the App Store review account on production.
    # An existing admin means this database is not fresh, whatever the claim says.
    has_admin = await db.users.find_one({"role": "admin"}, {"_id": 1}) is not None
    await db.meta.update_one({"_id": "auth_control"}, {"$setOnInsert": {"admin_claimed": False}}, upsert=True)
    claimed = await db.meta.find_one_and_update(
        {"_id": "auth_control", "admin_claimed": False},
        {"$set": {"admin_claimed": True, "claimed_at": now_iso()}},
        return_document=ReturnDocument.BEFORE)
    is_first = claimed is not None and not has_admin
    role = "admin" if is_first else "member"
    uid = "u_" + uuid.uuid4().hex[:12]
    doc = {
        "id": uid, "email": email, "mobile": (body.mobile or "").strip() or None, "name": body.name,
        "hashed_password": hash_password(body.password), "role": role, "disabled": False,
        "mfa_enabled": False, "onboarded": is_first, "created_at": now_iso(), "coach_id": "u_coach",
        "program_id": "prog_8wk", "profile": {}, "app_unlocked": is_first, "unlocked_programs": [],
        "twelve_week_enrolled": False,
    }
    try:
        await db.users.insert_one(doc)
    except Exception:
        if is_first:  # roll back the admin claim so a later registration can become admin
            await db.meta.update_one({"_id": "auth_control"}, {"$set": {"admin_claimed": False}})
        raise HTTPException(409, "Email already registered")
    await audit(uid, role, "register", uid)
    return {"access_token": make_token(uid), "token_type": "bearer", "user": public_user(doc)}


# Failed sign-ins are counted per email address and the account is locked for a
# short window after too many. Without this a password is only as strong as the
# attacker's patience: the API will answer as fast as they can ask.
LOGIN_MAX_ATTEMPTS = 8
LOGIN_LOCKOUT_MINUTES = 15


async def _login_locked(email: str) -> int:
    """Minutes remaining on a lockout, or 0."""
    rec = await db.login_attempts.find_one({"email": email})
    if not rec or rec.get("count", 0) < LOGIN_MAX_ATTEMPTS:
        return 0
    last = rec.get("last")
    if not last:
        return 0
    from datetime import datetime as _dt
    try:
        seen = _dt.fromisoformat(last)
    except ValueError:
        return 0
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    mins = LOGIN_LOCKOUT_MINUTES - int((datetime.now(timezone.utc) - seen).total_seconds() // 60)
    if mins <= 0:
        await db.login_attempts.delete_one({"email": email})
        return 0
    return mins


# Passwords that appear in this repository (seed.py, test fixtures, scripts).
PUBLISHED_PASSWORDS = frozenset({
    "Hyperfit9#", "Hyperfit#1", "Hyperfit#Admin1", "Hyperfit#Coach1", "Hyperfit#Member1",
})


@api.post("/auth/login")
async def login(body: LoginIn):
    email = body.email.lower()

    locked = await _login_locked(email)
    if locked:
        raise HTTPException(429, f"Too many failed attempts. Try again in {locked} minute"
                                 f"{'s' if locked > 1 else ''}.")

    u = await db.users.find_one({"email": email})
    ok = verify_password(body.password, u["hashed_password"] if u else "$2b$12$placeholderplaceholderplaceholderplaceholderplaceholde")
    if not u or not ok or u.get("disabled"):
        # Counted per address whether or not the account exists, so the response
        # does not reveal which emails are registered.
        await db.login_attempts.update_one(
            {"email": email},
            {"$inc": {"count": 1}, "$set": {"last": now_iso()}},
            upsert=True)
        raise HTTPException(401, "Incorrect email or password")

    await db.login_attempts.delete_one({"email": email})   # clean slate on success
    # Staff accounts can read every member's health record, and these
    # passwords are written in the repository's seed and test files. On the
    # live server they are refused outright; the owner resets by email.
    if config.IS_HOSTED and u["role"] in STAFF and body.password in PUBLISHED_PASSWORDS:
        await audit(u["id"], u["role"], "login_refused_published_password", u["id"])
        raise HTTPException(403, "This account still uses a setup password that isn't safe. "
                                 "Tap \"Forgot password\" to set a new one by email.")
    if u.get("mfa_enabled") and u["role"] in STAFF:
        return {"mfa_required": True, "mfa_token": make_token(u["id"], "mfa_pending", minutes=5)}
    await audit(u["id"], u["role"], "login", u["id"])
    return {"access_token": make_token(u["id"]), "token_type": "bearer", "user": public_user(u)}


@api.get("/auth/me")
async def me(u: dict = Depends(current_user)):
    return public_user(u)


# ---- Google sign-in --------------------------------------------------------
class GoogleSessionIn(BaseModel):
    id_token: str


@api.post("/auth/google")
async def google_session(body: GoogleSessionIn):
    """Google Sign-In, verified against Google's own keys.

    Replaces the Emergent OAuth proxy: the Google Cloud project and the client
    IDs are ours, so nothing about a member's sign-in passes through a third
    party any more.
    """
    import uuid
    claims = google_auth.verify_id_token(body.id_token)
    sub, email = claims["sub"], claims["email"]

    # Match on Google's subject id first - it is stable, where an email can be
    # changed or arrive unverified.
    u = await db.users.find_one({"google_sub": sub}, NO_ID)

    if not u and email:
        # Same person arriving via Google after registering by email.
        u = await db.users.find_one({"email": email}, NO_ID)
        if u:
            await db.users.update_one({"id": u["id"]}, {"$set": {"google_sub": sub}})
            u["google_sub"] = sub

    if not u:
        if not email:
            raise HTTPException(401, "Google did not share a verified email address")
        uid = "u_" + uuid.uuid4().hex[:12]
        u = {"id": uid, "email": email, "name": claims.get("name") or email.split("@")[0],
             "role": "member", "auth_provider": "google", "google_sub": sub,
             "avatar": claims.get("picture"), "onboarded": False, "mfa_enabled": False,
             "app_unlocked": False, "unlocked_programs": [], "program_id": "prog_8wk",
             "twelve_week_enrolled": False, "coach_id": "u_coach", "disabled": False,
             "created_at": now_iso()}
        await db.users.insert_one(dict(u))
        await audit(uid, "member", "google_signup", uid)

    if u.get("disabled"):
        raise HTTPException(403, "This account has been disabled")

    await audit(u["id"], u["role"], "google_login", u["id"])
    return {"access_token": make_token(u["id"]), "token_type": "bearer", "user": public_user(u)}


# ---- Sign in with Apple ----------------------------------------------------
class AppleSessionIn(BaseModel):
    identity_token: str
    full_name: dict | None = None     # Apple sends this on first sign-in only
    # One-time code, exchanged for the refresh token account deletion revokes.
    authorization_code: str | None = None


@api.post("/auth/apple")
async def apple_session(body: AppleSessionIn):
    """Sign in with Apple. Required by App Store guideline 4.8 alongside Google.

    The identity token is verified against Apple's published keys before any of
    its claims are believed - an unverified JWT is just a string the caller chose.
    """
    import uuid
    claims = apple_auth.verify_identity_token(body.identity_token)
    sub = claims["sub"]

    # Match on the Apple subject id first: it is stable, whereas the email can be
    # a relay address the user may later disable, or absent after first sign-in.
    u = await db.users.find_one({"apple_sub": sub}, NO_ID)

    email = (claims.get("email") or "").strip().lower()
    if not u and email:
        # Same person arriving via Apple after having registered by email.
        u = await db.users.find_one({"email": email}, NO_ID)
        if u:
            await db.users.update_one({"id": u["id"]}, {"$set": {"apple_sub": sub}})
            u["apple_sub"] = sub

    if not u:
        if not email:
            # No stored account and Apple withheld the email: nothing to key on.
            raise HTTPException(401, "Apple did not share an email address for this account")
        uid = "u_" + uuid.uuid4().hex[:12]
        u = {"id": uid, "email": email,
             "name": apple_auth.display_name(body.full_name) or email.split("@")[0],
             "role": "member", "auth_provider": "apple", "apple_sub": sub,
             "apple_private_email": claims["is_private_email"],
             "avatar": None, "onboarded": False, "mfa_enabled": False,
             "app_unlocked": False, "unlocked_programs": [], "program_id": "prog_8wk",
             "twelve_week_enrolled": False, "coach_id": "u_coach", "disabled": False,
             "created_at": now_iso()}
        await db.users.insert_one(dict(u))
        await audit(uid, "member", "apple_signup", uid)

    if u.get("disabled"):
        raise HTTPException(403, "This account has been disabled")

    refresh = await apple_auth.refresh_token_for(body.authorization_code)
    if refresh:
        await db.users.update_one({"id": u["id"]}, {"$set": {"apple_refresh_token": refresh}})

    await audit(u["id"], u["role"], "apple_login", u["id"])
    return {"access_token": make_token(u["id"], "access"), "user": public_user(u)}


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    email: EmailStr
    code: str
    new_password: str = Field(min_length=8, max_length=128)


@api.post("/auth/forgot-password")
async def forgot_password(body: ForgotPasswordIn, request: Request):
    import secrets
    from datetime import timedelta
    from email_service import send_email, reset_code_email
    email = body.email.lower()
    generic = {"ok": True, "message": "If that email is registered, a reset code has been sent."}
    # Each new code also resets the five guesses a code allows, so unlimited
    # requests would make the 6-digit code guessable - and flood the inbox.
    if await rate_limited(f"reset-email:{email}", 3, 60) or \
            await rate_limited(f"reset-ip:{client_ip(request)}", 20, 60):
        return generic
    u = await db.users.find_one({"email": email})
    # Always return generic success — never leak whether an email is registered.
    if u and not u.get("disabled"):
        code = f"{secrets.randbelow(1_000_000):06d}"
        expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        await db.password_resets.replace_one({"email": email}, {
            "email": email, "code_hash": hash_password(code), "expires_at": expires,
            "attempts": 0, "created_at": now_iso(),
        }, upsert=True)
        first = (u.get("name") or "there").split(" ")[0]
        try:
            await send_email(to=email, subject="Reset your HYPERFIT360 password",
                             html=reset_code_email(first, code))
        except HTTPException:
            logger.error("Password reset email failed to send")
        await audit(u["id"], u["role"], "password_reset_requested", u["id"])
    return generic


@api.post("/auth/reset-password")
async def reset_password(body: ResetPasswordIn):
    email = body.email.lower()
    rec = await db.password_resets.find_one({"email": email})
    if not rec:
        raise HTTPException(400, "No reset request found. Request a new code.")
    try:
        expired = datetime.fromisoformat(rec["expires_at"]) < datetime.now(timezone.utc)
    except Exception:
        expired = True
    if expired:
        await db.password_resets.delete_one({"email": email})
        raise HTTPException(400, "This code has expired. Request a new one.")
    if rec.get("attempts", 0) >= 5:
        await db.password_resets.delete_one({"email": email})
        raise HTTPException(429, "Too many attempts. Request a new code.")
    if not verify_password(body.code.strip(), rec["code_hash"]):
        await db.password_resets.update_one({"email": email}, {"$inc": {"attempts": 1}})
        raise HTTPException(400, "Incorrect code. Please check and try again.")
    u = await db.users.find_one({"email": email})
    if not u:
        raise HTTPException(400, "Account not found.")
    await db.users.update_one({"id": u["id"]}, {"$set": {"hashed_password": hash_password(body.new_password)}})
    await db.password_resets.delete_one({"email": email})
    # Whoever had the account before the reset - the point of a reset - is out.
    await end_sessions(u["id"])
    await db.login_attempts.delete_one({"email": email})
    await audit(u["id"], u["role"], "password_reset_complete", u["id"])
    return {"ok": True, "message": "Password updated. You can now log in."}


class ChangePasswordIn(BaseModel):
    # Absent on an account that signed up with Apple or Google and has none.
    current_password: str | None = None
    new_password: str = Field(min_length=8, max_length=128)


@api.post("/auth/change-password")
async def change_password(body: ChangePasswordIn, u: dict = Depends(current_user)):
    """Change your own password while signed in.

    Deliberately not restricted by role: the owner has the same problem as
    everyone else, and the seeded default is in the repository.
    """
    me = await db.users.find_one({"id": u["id"]})
    if not me:
        raise HTTPException(404, "Account not found.")

    existing = me.get("hashed_password")
    if existing:
        if not body.current_password:
            raise HTTPException(400, "Enter your current password.")
        if not verify_password(body.current_password, existing):
            raise HTTPException(400, "That is not your current password.")
        if verify_password(body.new_password, existing):
            raise HTTPException(400, "Choose a password you have not used here before.")

    await db.users.update_one({"id": u["id"]},
                              {"$set": {"hashed_password": hash_password(body.new_password)}})
    # A password nobody asked to change is worth noticing in the audit log.
    await audit(u["id"], u["role"], "password_changed", u["id"])
    # Any reset code outstanding for this account is now someone else's problem.
    await db.password_resets.delete_one({"email": me["email"]})
    # Every other session ends; this one carries on with the fresh token.
    await end_sessions(u["id"])
    return {"ok": True, "message": "Password changed.", "access_token": make_token(u["id"])}


class ProfileUpdateIn(BaseModel):
    height_cm: float | None = None
    weight_kg: float | None = None


@api.post("/member/profile")
async def update_profile(body: ProfileUpdateIn, u: dict = Depends(current_user)):
    # A field that was sent as null is a member clearing the box; a field that
    # was not sent at all is one this request has nothing to say about.
    sent = body.model_fields_set
    updates = {}
    if "height_cm" in sent:
        updates["profile.height_cm"] = (None if body.height_cm is None
                                        else round(max(0, min(300, body.height_cm)), 1))
    if "weight_kg" in sent:
        updates["profile.weight_kg"] = (None if body.weight_kg is None
                                        else round(max(0, min(500, body.weight_kg)), 1))
    if updates:
        await db.users.update_one({"id": u["id"]}, {"$set": updates})
        await audit(u["id"], u["role"], "profile_updated", u["id"])
    fresh = await db.users.find_one({"id": u["id"]}, NO_ID)
    return public_user(fresh)


@api.post("/onboarding")
async def onboarding(body: OnboardingIn, u: dict = Depends(current_user)):
    profile = {
        "dob": body.dob, "emergency_contact": body.emergency_contact, "goals": body.goals,
        "training_history": body.training_history, "injuries": body.injuries,
        "restrictions": body.restrictions, "preferred_days": body.preferred_days,
        "equipment": body.equipment, "sport": body.sport, "dietary": body.dietary,
        "par_q": body.par_q,
    }
    # under-18 check
    is_minor = False
    try:
        dob = datetime.fromisoformat(body.dob)
        age = (datetime.now() - dob).days / 365.25
        is_minor = age < 18
    except Exception:
        pass
    update = {
        "onboarded": True, "profile": profile,
        "waiver": {"accepted": body.waiver_accepted, "at": now_iso()},
        "privacy": {"accepted": body.privacy_accepted, "at": now_iso()},
        "sharing": body.sharing,
    }
    if is_minor:
        if not (body.guardian and body.guardian_consent):
            raise HTTPException(400, "Guardian details and recorded consent required for under-18s")
        update["role"] = "youth_athlete"
        update["program_id"] = YOUTH_PROGRAM_ID
        update["guardian_info"] = body.guardian
        update["guardian_consent"] = {"granted": True, "at": now_iso()}
    await db.users.update_one({"id": u["id"]}, {"$set": update})
    await audit(u["id"], update.get("role", u["role"]), "onboarding_complete", u["id"],
                {"minor": is_minor, "consent": update.get("guardian_consent") is not None})
    fresh = await db.users.find_one({"id": u["id"]}, NO_ID)
    return public_user(fresh)


# ============================ Member helpers ============================
async def _program_state(u: dict):
    program = await db.programs.find_one({"id": u.get("program_id", "prog_8wk")}, NO_ID)
    if not program:
        program = await db.programs.find_one({"id": "prog_8wk"}, NO_ID)
    if program and program.get("id") == "prog_8wk":
        # The club's strength program is whatever block is on the wall today,
        # not the sheets the database document was first written with.
        program = {**program, "schedule": strength_schedule(), "weeks": active_strength_weeks(),
                   "name": strength_program_name()}
    all_logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(1000)
    # Only the program's own sessions move it forward. Classes like Hybrid log into
    # the same collection, and counting them would advance a member's Strength
    # week, streak and weekly adherence every time they took a class.
    ids = {s["session_id"] for s in (program.get("schedule") or [])}
    logs = [l for l in all_logs if l["session_id"] in ids] if ids else all_logs
    weeks_logged = sorted({l["week"] for l in logs})
    current_week = min(program["weeks"], (max(weeks_logged) + 1) if weeks_logged else 1)
    return program, logs, current_week


def _today_session(program):
    today = DAYS[clock.weekday()]
    sched = program["schedule"]
    for s in sched:
        if s["day"] == today:
            return s, today
    # next upcoming in week
    idx = clock.weekday()
    order = {d["day"]: DAYS.index(d["day"]) for d in sched}
    upcoming = sorted(sched, key=lambda s: (order[s["day"]] - idx) % 7)
    return upcoming[0], upcoming[0]["day"]


@api.get("/member/home")
async def member_home(u: dict = Depends(current_user)):
    state = await _program_state(u)
    program, logs, current_week = state
    sched_entry, day = _today_session(program)
    session = await db.sessions.find_one({"id": sched_entry["session_id"]}, NO_ID)
    logged_today = any(l["week"] == current_week and l["day"] == day for l in logs)

    # Adherence, streak, readiness and nutrition all come from the same helper
    # the coach's view uses, so the two screens cannot drift apart.
    v = await _member_vitals(u, state)

    # check-in due
    ci = await db.checkins.find_one({"member_id": u["id"], "week": current_week}, NO_ID)
    last_ci = await db.checkins.find({"member_id": u["id"]}, NO_ID).sort("week", -1).to_list(1)
    last_ci = last_ci[0] if last_ci else None

    # progress snapshot
    squat_best = 0
    for l in logs:
        for e in l["entries"]:
            if e["exercise_id"] == "ex_backsquat":
                squat_best = max(squat_best, max((s["load"] for s in e["sets"]), default=0))

    # ---- Latest progress (best recent HYROX station improvement or lift PB) ----
    latest_progress = None
    hlogs = await db.hyrox_logs.find({"member_id": u["id"]}, NO_ID).sort("week", 1).to_list(100)
    if len(hlogs) >= 2:
        for s in HYROX_STATIONS:
            pts = [next((x["value"] for x in l["entries"] if x["n"] == s["n"] and x.get("value") is not None), None) for l in hlogs]
            pts = [p for p in pts if p is not None]
            if len(pts) >= 2 and pts[0]:
                change = round((pts[-1] - pts[0]) / pts[0] * 100, 1)
                if latest_progress is None or abs(change) > abs(latest_progress["change_pct"]):
                    latest_progress = {"name": s["name"], "value": f'{pts[-1]} {s["unit"]}', "change_pct": change}

    interval = fmt_mmss(hyrox_target_seconds(min(12, current_week)))

    return {
        "current_week": v["current_week"], "total_weeks": v["total_weeks"],
        "program_name": v["program_name"],
        "today": {"day": day, "session_id": sched_entry["session_id"], "title": session["title"] if session else "",
                  "focus": session["focus"] if session else "", "logged": logged_today,
                  # Working pods only, as the Programs tab counts them: the
                  # core finisher is not a pod members log sets against.
                  "pods": _working_pods(session)},
        "weekly_target": v["weekly_target"], "completed_this_week": v["completed_this_week"],
        "streak": v["streak"],
        "checkin": {"due": ci is None, "week": current_week,
                    "last_status": (last_ci.get("coach_reply") and "answered") if last_ci else None,
                    "last_reply": last_ci.get("coach_reply") if last_ci else None,
                    "action_item": last_ci.get("action_item") if last_ci else None},
        "snapshot": {"squat_best": squat_best, "total_volume": v["total_volume"],
                     "sessions_logged": v["sessions_logged"]},
        "glance": {"readiness": v["readiness"], "readiness_band": v["readiness_band"],
                   "nutrition_pct": v["nutrition_pct"], "nutrition_has_plan": v["nutrition_has_plan"],
                   "recovery_this_week": v["recovery_this_week"]},
        "interval": interval,
        "latest_progress": latest_progress,
        "announcements": await db.announcements.find({}, NO_ID).sort("date", -1).to_list(5),
    }


@api.get("/member/week")
async def member_week(week: int = 0, u: dict = Depends(current_user)):
    program, logs, current_week = await _program_state(u)
    if week == 0:
        week = current_week
    out = []
    for entry in program["schedule"]:
        s = await db.sessions.find_one({"id": entry["session_id"]}, NO_ID)
        if not s:
            continue
        logged = any(l["session_id"] == s["id"] and l["week"] == week for l in logs)
        out.append({"session_id": s["id"], "title": s["title"], "focus": s["focus"],
                    "day": entry["day"], "pods": _working_pods(s), "logged": logged})
    return {"current_week": current_week, "week": week, "total_weeks": program["weeks"],
            "program_name": program["name"], "program_type": program["type"], "sessions": out}


@api.get("/member/session/{session_id}")
async def get_session(session_id: str, week: int = 0, u: dict = Depends(current_user)):
    session = await db.sessions.find_one({"id": session_id}, NO_ID)
    if not session:
        raise HTTPException(404, "Session not found")
    # A member's own program is theirs alone. 404 rather than 403: whether
    # somebody else's program exists is not this member's business.
    if session.get("owner_id") and session["owner_id"] != u["id"]:
        raise HTTPException(404, "Session not found")
    _program, _logs, current_week = await _program_state(u)
    if week == 0:
        week = current_week
    # This session's own logs, fetched directly: the program-scoped logs above
    # exclude class sessions, which still need their history and saved week.
    logs = await db.workout_logs.find({"member_id": u["id"], "session_id": session_id}, NO_ID).to_list(200)
    # previous performance = latest prior log for this session/exercise
    prior_logs = [l for l in logs if l["week"] < week]
    prior_logs.sort(key=lambda l: l["week"], reverse=True)
    prev_by_ex = {}
    for l in prior_logs:
        for e in l["entries"]:
            if e["exercise_id"] not in prev_by_ex:
                prev_by_ex[e["exercise_id"]] = {"week": l["week"], **previous_from_sets(e["sets"]),
                                                "rounds": e.get("rounds"), "minutes": e.get("minutes"),
                                                "distance_km": e.get("distance_km")}
    existing = next((l for l in logs if l["week"] == week), None)
    pods = []
    for p in session["pods"]:
        prev = prev_by_ex.get(p["exercise_id"])
        if prev and len(p.get("machines") or []) > 1:
            # A superset is two exercises in one pod. One "top set" across both
            # is the heavier exercise's weight, and the app pre-filled it into
            # both - so it is not sent for them; by_machine carries each one.
            prev = {**prev, "top_set": None}
        pods.append({**p, "previous": prev})
    return {"session": {**session, "pods": pods}, "week": week, "existing_log": existing,
            "feel_options": FEEL_OPTIONS, "feel_prompt": FEEL_PROMPT, "effort_prompt": EFFORT_PROMPT}


def previous_from_sets(sets: list[dict]) -> dict:
    """Last time's numbers for a pod: the heaviest set, and the same per machine.

    A superset logs each exercise's sets under its own machine name. Keeping
    them apart is what lets each exercise pre-fill with its own weight.
    """
    def top(group):
        return max(group, key=lambda s: s.get("load") or 0, default=None)
    by_machine: dict[str, dict] = {}
    for s in sets:
        if s.get("machine"):
            by_machine.setdefault(s["machine"], {"sets": []})["sets"].append(s)
    for m in by_machine.values():
        m["top_set"] = top(m["sets"])
    return {"top_set": top(sets), "sets": sets, "by_machine": by_machine}


@api.post("/member/workout-log")
async def log_workout(body: WorkoutLogIn, u: dict = Depends(current_user)):
    entries = [e.model_dump() for e in body.entries]
    volume = sum(s["load"] * s["reps"] for e in entries for s in e["sets"])
    doc = {"id": f"log_{u['id']}_{body.session_id}_{body.week}", "member_id": u["id"], "session_id": body.session_id,
           "session_title": body.session_title, "week": body.week, "day": body.day, "date": now_iso(),
           "entries": entries, "volume": round(volume), "session_rpe": body.session_rpe,
           "avg_bpm": body.avg_bpm, "max_bpm": body.max_bpm,
           "meps": body.meps, "feel": body.feel, "effort": body.effort,
           "duration_min": body.duration_min,
           "kcal": body.kcal, "session_notes": (body.session_notes or "").strip() or None,
           "created_at": now_iso()}
    await db.workout_logs.replace_one({"id": doc["id"]}, doc, upsert=True)
    pain = any(e.get("pain_flag") for e in entries)
    if pain:
        await audit(u["id"], u["role"], "pain_flag_logged", doc["id"])
    return {"ok": True, "volume": doc["volume"], "pain_flag": pain}


@api.get("/member/progress")
async def member_progress(u: dict = Depends(current_user)):
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).sort("week", 1).to_list(1000)
    program, _, current_week = await _program_state(u)
    vol_by_week = defaultdict(float)
    for l in logs:
        vol_by_week[l["week"]] += l.get("volume", 0)
    volume_series = [{"week": w, "value": round(v)} for w, v in sorted(vol_by_week.items())]

    # Personal bests come from what this member actually lifted. They used to be
    # read from four fixed exercise ids, none of which survived the club
    # changing its strength block, so the list was always empty.
    best: dict[str, dict] = {}
    for l in sorted(logs, key=lambda x: x["week"]):
        for e in l.get("entries") or []:
            top = max((s.get("load") or 0 for s in (e.get("sets") or [])), default=0)
            if top <= 0:
                continue
            rec = best.setdefault(e["exercise_id"], {
                "exercise": e.get("exercise_name") or e["exercise_id"],
                "series": [], "pb": 0})
            rec["series"].append({"week": l["week"], "value": top})
            rec["pb"] = max(rec["pb"], top)
    # Heaviest first, and only the lifts worth charting: a one-off entry is not
    # a progression.
    pbs = sorted(best.values(), key=lambda r: r["pb"], reverse=True)[:8]

    weeks_logged = {l["week"] for l in logs}
    consistency = [{"week": w, "done": len({l["day"] for l in logs if l["week"] == w}),
                    "target": len(program["schedule"])} for w in range(1, current_week + 1)]
    return {"volume_series": volume_series, "pbs": pbs, "consistency": consistency,
            "total_volume": round(sum(vol_by_week.values())), "sessions": len(logs),
            # The headline numbers, so a screen that only wants those does not
            # have to add up the series itself.
            "summary": {"sessions": len(logs), "weeks_logged": len(weeks_logged),
                        "current_week": current_week,
                        "total_volume": round(sum(vol_by_week.values())),
                        "lifts_tracked": len(best),
                        "top_lifts": [{"exercise": r["exercise"], "pb": r["pb"]} for r in pbs[:3]]}}


@api.get("/member/history")
async def training_history(limit: int = 50, u: dict = Depends(current_user)):
    """What a member actually did, most recent first.

    Every session, whoever wrote the program: the club's sheets, the classes
    and a member's own. Enough per row to recognise the session without
    opening it, and the id so they can.
    """
    limit = max(1, min(200, limit))
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(1000)
    logs.sort(key=lambda l: (l.get("date") or l.get("created_at") or ""), reverse=True)

    out = []
    for l in logs[:limit]:
        entries = l.get("entries") or []
        sets = [s for e in entries for s in (e.get("sets") or [])]
        top = max((s.get("load") or 0 for s in sets), default=0)
        out.append({
            "session_id": l.get("session_id"),
            "title": l.get("session_title") or "Session",
            "week": l.get("week"),
            "date": l.get("date") or l.get("created_at"),
            "volume": round(l.get("volume") or 0),
            "exercises": len(entries),
            "sets": len(sets),
            "top_load": top or None,
            # A class logged as a check-in has neither, and says so differently.
            "feel": l.get("feel"),
            "effort": l.get("effort"),
            "pain_flag": any(e.get("pain_flag") for e in entries),
            "notes": l.get("session_notes"),
        })
    return {"history": out, "total": len(logs)}


@api.get("/member/history/exercise/{exercise_id}")
async def exercise_history(exercise_id: str, u: dict = Depends(current_user)):
    """One lift, every time a member has done it.

    Across every program it appears in - which is the point of the exercise
    library being shared: the same Back Squat on the club's sheet and in a
    member's own program is one line on one chart.
    """
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(1000)
    logs.sort(key=lambda l: (l.get("date") or l.get("created_at") or ""))

    name, points = None, []
    for l in logs:
        for e in l.get("entries") or []:
            if e.get("exercise_id") != exercise_id:
                continue
            name = name or e.get("exercise_name")
            sets = [s for s in (e.get("sets") or []) if (s.get("load") or 0) > 0]
            if not sets:
                continue
            best = max(sets, key=lambda s: s.get("load") or 0)
            points.append({"date": l.get("date") or l.get("created_at"),
                           "week": l.get("week"), "session": l.get("session_title"),
                           "load": best.get("load"), "reps": best.get("reps"),
                           "sets": len(sets),
                           "volume": round(sum((s.get("load") or 0) * (s.get("reps") or 0) for s in sets))})
    if not points and not name:
        ex = await db.exercises.find_one({"id": exercise_id}, {"_id": 0, "name": 1})
        name = (ex or {}).get("name")
    return {"exercise_id": exercise_id, "exercise_name": name, "points": points,
            "pb": max((p["load"] for p in points), default=None)}


@api.get("/member/checkin/current")
async def current_checkin(u: dict = Depends(current_user)):
    _, _, current_week = await _program_state(u)
    existing = await db.checkins.find_one({"member_id": u["id"], "week": current_week}, NO_ID)
    return {"week": current_week, "existing": existing}


@api.post("/member/checkin")
async def submit_checkin(body: CheckinIn, u: dict = Depends(current_user)):
    doc = {"id": f"ci_{u['id']}_{body.week}", "member_id": u["id"], **body.model_dump(),
           "status": "submitted", "submitted_at": now_iso(),
           "coach_reply": None, "action_item": None, "responded_at": None, "response_time_hours": None}
    doc["flags"] = compute_checkin_flags(doc)

    # Red-flag scan on what the member wrote. Coaches answer in WhatsApp now, so
    # the check-in is the last free-text the app itself sees - if a disclosure is
    # going to reach us at all, it arrives here.
    risk = _scan_safety(f"{body.weekly_win} {body.main_barrier}")
    if risk:
        await _create_ai_alert(u, risk[0], risk[1],
                               f"{body.weekly_win} {body.main_barrier}"[:280], "checkin")
    await db.checkins.replace_one({"id": doc["id"]}, doc, upsert=True)
    await audit(u["id"], u["role"], "checkin_submitted", doc["id"], {"flags": [f["code"] for f in doc["flags"]]})
    return {"ok": True, "flags": doc["flags"]}


@api.get("/member/checkins")
async def my_checkins(u: dict = Depends(current_user)):
    return await db.checkins.find({"member_id": u["id"]}, NO_ID).sort("week", -1).to_list(50)


@api.get("/member/assessments")
async def my_assessments(u: dict = Depends(current_user)):
    return await _assessment_compare(u["id"])


# ============================ Coach ============================
async def _member_vitals(m: dict, state=None) -> dict:
    """The numbers that describe how a member is going, computed once.

    Both sides of the app answer the same questions - how far through the
    program are they, are they on track this week, how are they sleeping, are
    they eating to plan - and before this they answered them from separate
    queries with different limits. A member reading 62 sessions while their
    coach read 50 is not a rounding difference, it is two different stories
    about the same person, so everything shared now comes from here.
    """
    program, logs, current_week = state if state else await _program_state(m)

    weeks_set = {l["week"] for l in logs}
    streak = 0
    w = max(weeks_set) if weeks_set else 0
    while w in weeks_set:
        streak += 1
        w -= 1

    today_str = clock.today_str()
    rec_daily = await db.recovery_daily.find_one({"member_id": m["id"], "date": today_str}, NO_ID)
    readiness = compute_readiness(rec_daily) if rec_daily else None

    nut_plan = m.get("nutrition_plan")
    nut_doc = await db.nutrition_daily.find_one({"member_id": m["id"], "date": today_str}, NO_ID)
    nut_consumed = sum(((nut_doc.get("meals") if nut_doc else {}) or {}).values())
    nut_target = nut_plan["calorie"] if nut_plan else None
    nut_pct = round(nut_consumed / nut_target * 100) if nut_target else None

    from datetime import timedelta as _td
    week_start = clock.today() - _td(days=clock.weekday())
    rec_all = await db.recovery_daily.find({"member_id": m["id"]}, NO_ID).to_list(60)
    rec_this_week = sum(1 for r in rec_all if r.get("date", "") >= week_start.strftime("%Y-%m-%d")
                        and (r.get("activities") or any(r.get(k) is not None for k in READINESS_KEYS)))

    return {
        "program_name": program["name"] if program else "Hyperfit Program",
        "current_week": current_week,
        "total_weeks": program["weeks"] if program else 0,
        "weekly_target": len(program["schedule"]) if program else 0,
        "completed_this_week": len({l["day"] for l in logs if l["week"] == current_week}),
        "sessions_logged": len(logs),
        "weeks_logged": len(weeks_set),
        "streak": streak,
        "total_volume": round(sum(l.get("volume", 0) for l in logs)),
        "last_activity": max((l["date"] for l in logs if l.get("date")), default=None),
        "readiness": readiness,
        "readiness_band": readiness_band(readiness),
        "nutrition_pct": nut_pct,
        "nutrition_has_plan": bool(nut_plan),
        "recovery_this_week": rec_this_week,
    }


async def _member_summary(m: dict):
    v = await _member_vitals(m)
    latest_ci = await db.checkins.find({"member_id": m["id"]}, NO_ID).sort("week", -1).to_list(1)
    latest_ci = latest_ci[0] if latest_ci else None
    myzone = await db.myzone_accounts.find_one({"member_id": m["id"]}, NO_ID)
    return {
        "id": m["id"], "name": m.get("name"), "role": m["role"], "avatar": m.get("avatar"),
        "pathway": v["program_name"],
        "last_activity": v["last_activity"], "sessions_logged": v["sessions_logged"],
        "checkin": None if not latest_ci else {
            "week": latest_ci["week"], "flags": latest_ci.get("flags", []),
            "answered": bool(latest_ci.get("coach_reply")), "submitted_at": latest_ci.get("submitted_at"),
            "help_requested": latest_ci.get("help_requested"),
        },
        "weeks_logged": v["weeks_logged"],
        # Everything below is what the member sees on their own home screen.
        # A coach opening the record should be reading the same thing.
        "current_week": v["current_week"], "total_weeks": v["total_weeks"],
        "weekly_target": v["weekly_target"], "completed_this_week": v["completed_this_week"],
        "streak": v["streak"], "total_volume": v["total_volume"],
        "readiness": v["readiness"], "readiness_band": v["readiness_band"],
        "nutrition_pct": v["nutrition_pct"], "nutrition_has_plan": v["nutrition_has_plan"],
        "recovery_this_week": v["recovery_this_week"],
        "myzone_connected": bool(myzone),
        "myzone_last_sync": myzone.get("last_sync") if myzone else None,
        # For the test recorder: who a Week 1/12 assessment is even meaningful
        # for, and which battery they were tested on last time.
        "twelve_week_enrolled": bool(m.get("twelve_week_enrolled")),
        "test_battery_id": m.get("test_battery_id"),
    }


@api.get("/coach/ai-alerts")
async def coach_ai_alerts(status: str = "open", u: dict = Depends(require_roles("coach", "admin"))):
    q = {} if status == "all" else {"status": status}
    alerts = await db.ai_alerts.find(q, NO_ID).sort("created_at", -1).to_list(200)
    order = {"emergency": 0, "urgent": 1, "coach_review": 2}
    alerts.sort(key=lambda a: (order.get(a.get("severity"), 3), a.get("created_at", "")))
    open_count = await db.ai_alerts.count_documents({"status": "open"})
    return {"alerts": alerts, "open_count": open_count}


@api.post("/coach/ai-alerts/{alert_id}/resolve")
async def coach_resolve_alert(alert_id: str, u: dict = Depends(require_roles("coach", "admin"))):
    await db.ai_alerts.update_one({"id": alert_id},
                                  {"$set": {"status": "resolved", "resolved_by": u["id"], "resolved_at": now_iso()}})
    await audit(u["id"], u["role"], "ai_alert_resolved", alert_id)
    return {"ok": True}


@api.get("/coach/members")
async def coach_members(u: dict = Depends(require_roles("coach", "admin"))):
    q = {"role": {"$in": ["member", "youth_athlete"]}}
    if u["role"] == "coach":
        q["coach_id"] = u["id"]
    members = await db.users.find(q, NO_ID).to_list(500)
    return [await _member_summary(m) for m in members]


@api.get("/coach/queue")
async def coach_queue(u: dict = Depends(require_roles("coach", "admin"))):
    # Weekly check-in accountability applies only to 12-Week Program members.
    q = {"role": {"$in": ["member", "youth_athlete"]}, "twelve_week_enrolled": True}
    if u["role"] == "coach":
        q["coach_id"] = u["id"]
    members = await db.users.find(q, NO_ID).to_list(500)
    sev_rank = {"high": 0, "medium": 1, "low": 2}
    items = []
    for m in members:
        cis = await db.checkins.find({"member_id": m["id"]}, NO_ID).sort("week", -1).to_list(1)
        latest = cis[0] if cis else None
        tags = []
        if not latest or not latest.get("submitted_at"):
            tags.append({"code": "overdue", "label": "No check-in", "severity": "medium"})
        else:
            tags.extend([f for f in latest.get("flags", []) if not latest.get("coach_reply")])
        if not tags:
            continue
        top_sev = min((sev_rank.get(t["severity"], 2) for t in tags), default=2)
        items.append({
            "member": {"id": m["id"], "name": m.get("name"), "avatar": m.get("avatar")},
            "tags": tags, "severity": [k for k, v in sev_rank.items() if v == top_sev][0],
            "checkin_id": latest["id"] if latest else None,
            "week": latest["week"] if latest else None,
            "submitted_at": latest.get("submitted_at") if latest else None,
            "help_message": latest.get("help_message") if latest else None,
        })
    items.sort(key=lambda i: (sev_rank[i["severity"]], i.get("submitted_at") or ""))
    return {"count": len(items), "items": items}


@api.get("/coach/member/{member_id}")
async def coach_member_detail(member_id: str, u: dict = Depends(require_roles("coach", "admin"))):
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Member not found")
    if u["role"] == "coach" and m.get("coach_id") != u["id"]:
        raise HTTPException(403, "Not your athlete")
    await audit(u["id"], u["role"], "view_member_record", member_id)
    logs = await db.workout_logs.find({"member_id": member_id}, NO_ID).to_list(200)
    checkins = await db.checkins.find({"member_id": member_id}, NO_ID).to_list(100)
    assessments = await db.assessments.find({"member_id": member_id}, NO_ID).to_list(50)
    timeline = []
    for l in logs:
        timeline.append({"type": "workout", "date": l.get("date"), "title": f"Logged {l.get('session_title')}",
                         "detail": f"Wk {l['week']} \u2022 volume {l.get('volume')}kg", "ref": l["id"]})
    for c in checkins:
        timeline.append({"type": "checkin", "date": c.get("submitted_at"),
                         "title": f"Week {c['week']} check-in", "detail": c.get("weekly_win"),
                         "flags": c.get("flags", []), "answered": bool(c.get("coach_reply")), "ref": c["id"]})
        if c.get("responded_at"):
            timeline.append({"type": "coach_action", "date": c.get("responded_at"),
                             "title": "Coach responded", "detail": c.get("action_item"), "ref": c["id"]})
    for a in assessments:
        timeline.append({"type": "test", "date": a.get("date"), "title": f"{a.get('phase')} testing",
                         "detail": f"{len(a.get('results', []))} measures", "ref": a["id"]})
    timeline.sort(key=lambda t: t.get("date") or "", reverse=True)
    return {"member": await _member_summary(m), "profile": m.get("profile", {}),
            "checkins": sorted(checkins, key=lambda c: c["week"], reverse=True),
            "timeline": timeline, "assessments": await _assessment_compare(member_id)}


@api.post("/coach/checkin/{checkin_id}/reply")
async def reply_checkin(checkin_id: str, body: ReplyIn, u: dict = Depends(require_roles("coach", "admin"))):
    c = await db.checkins.find_one({"id": checkin_id}, NO_ID)
    if not c:
        raise HTTPException(404, "Check-in not found")
    submitted = c.get("submitted_at")
    hrs = None
    try:
        hrs = round((datetime.now(timezone.utc) - datetime.fromisoformat(submitted)).total_seconds() / 3600, 1)
    except Exception:
        pass
    await db.checkins.update_one({"id": checkin_id}, {"$set": {
        "coach_reply": body.message, "action_item": body.action_item,
        "program_adjustment": body.program_adjustment, "responded_at": now_iso(),
        "response_time_hours": hrs, "responded_by": u["id"],
    }})
    await audit(u["id"], u["role"], "checkin_reply", checkin_id, {"member": c["member_id"]})
    return {"ok": True, "response_time_hours": hrs}


@api.get("/coach/test-batteries")
async def test_batteries(u: dict = Depends(require_roles("coach", "admin"))):
    return await db.test_batteries.find({"active": True}, NO_ID).to_list(50)


@api.post("/coach/test")
async def record_test(body: AssessmentIn, u: dict = Depends(require_roles("coach", "admin"))):
    battery = await db.test_batteries.find_one({"id": body.battery_id}, NO_ID)
    if not battery:
        # This was fetched and then ignored, so an unknown battery id produced an
        # assessment nothing could ever interpret.
        raise HTTPException(400, "Unknown test battery")

    member = await db.users.find_one({"id": body.member_id}, NO_ID)
    if not member:
        raise HTTPException(404, "Member not found")

    # Every result has to belong to the battery it claims. Without this a retest
    # recorded against the wrong battery still lands in the database and the
    # comparison happily divides a sprint time by a squat weight.
    allowed = {t["key"] for t in battery.get("tests", [])}
    unknown = [r.key for r in body.results if r.key not in allowed]
    if unknown:
        raise HTTPException(400,
                            f"These measures are not part of {battery['name']}: "
                            + ", ".join(sorted(unknown)))

    # A retest has to be comparable with its own baseline, so it must use the
    # same battery. Catching it here is the difference between "please use the
    # general battery" and a member reading that they got 91% worse.
    if body.week != 1:
        baseline = await db.assessments.find(
            {"member_id": body.member_id, "week": 1}, NO_ID).sort("date", -1).to_list(1)
        if baseline and baseline[0].get("battery_id") != body.battery_id:
            prior = await db.test_batteries.find_one({"id": baseline[0]["battery_id"]}, NO_ID)
            raise HTTPException(400,
                                "This member's Week 1 test used "
                                f"{prior['name'] if prior else 'a different battery'}. "
                                "Retest with the same one so the results compare.")

    import uuid
    doc = {"id": "assess_" + uuid.uuid4().hex[:10], "member_id": body.member_id, "coach_id": u["id"],
           "battery_id": body.battery_id, "week": body.week, "phase": f"Week {body.week}",
           "date": now_iso(), "complete": body.complete, "notes": body.notes,
           "results": [r.model_dump() for r in body.results]}
    await db.assessments.insert_one(doc)

    # Remember which battery this athlete is tested on, so the retest defaults to
    # it instead of relying on the coach remembering months later.
    await db.users.update_one({"id": body.member_id},
                              {"$set": {"test_battery_id": body.battery_id}})

    await audit(u["id"], u["role"], "test_recorded", doc["id"], {"member": body.member_id, "week": body.week})
    doc.pop("_id", None)
    return {"ok": True, "assessment": doc}


async def _assessment_compare(member_id: str):
    # Sorted newest first, so re-recording a week takes effect. Unsorted, `next`
    # returned whichever was written first and a coach could never fix a typo -
    # the wrong baseline stayed in the member's report for good.
    assessments = await db.assessments.find(
        {"member_id": member_id}, NO_ID).sort("date", -1).to_list(50)
    w1 = next((a for a in assessments if a["week"] == 1), None)
    w12 = next((a for a in assessments if a["week"] == 12), None)
    comparison = []
    if w1:
        b = {r["key"]: r for r in w1["results"]}
        # Historical rows were written before batteries were enforced, so guard
        # here too rather than trusting what is already stored.
        comparable = w12 is not None and w12.get("battery_id") == w1.get("battery_id")
        a12 = {r["key"]: r for r in (w12["results"] if comparable else [])}
        battery = await db.test_batteries.find_one({"id": w1["battery_id"]}, NO_ID)
        dirs = {t["key"]: t.get("direction", "up") for t in (battery["tests"] if battery else [])}
        cats = {t["key"]: t.get("category", "strength") for t in (battery["tests"] if battery else [])}
        for k, base in b.items():
            later = a12.get(k)
            change = None
            improved = None
            if later and base["value"]:
                change = round((later["value"] - base["value"]) / base["value"] * 100, 1)
                improved = change > 0 if dirs.get(k, "up") == "up" else change < 0
            comparison.append({"key": k, "name": base["name"], "unit": base["unit"],
                               "category": cats.get(k, "strength"),
                               "week1": base["value"], "week12": later["value"] if later else None,
                               "change_pct": change, "improved": improved})
    # has_retest drives "your report is ready" in the member's journey, so it has
    # to mean a retest that actually compares, not merely one that exists.
    retest = w12 is not None and (w1 is None or w12.get("battery_id") == w1.get("battery_id"))
    return {"has_baseline": w1 is not None, "has_retest": retest,
            "week1_date": w1["date"] if w1 else None, "week12_date": w12["date"] if w12 else None,
            "battery_id": w1.get("battery_id") if w1 else None,
            "comparison": comparison, "raw": assessments}


# ============================ Progress report (shareable) ============================
KEY_LIFTS = (("ex_backsquat", "Back Squat"), ("ex_bench", "Bench Press"),
             ("ex_rdl", "Romanian Deadlift"), ("ex_ohp", "Overhead Press"))


async def _report_data(member_id: str):
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Member not found")
    program = await db.programs.find_one({"id": m.get("program_id", "prog_8wk")}, NO_ID)
    logs = await db.workout_logs.find({"member_id": member_id}, NO_ID).sort("week", 1).to_list(1000)
    comp = await _assessment_compare(member_id)
    lifts = []
    for ex_id, name in KEY_LIFTS:
        pts = []
        for l in logs:
            for e in l["entries"]:
                if e["exercise_id"] == ex_id:
                    top = max((s["load"] for s in e["sets"]), default=0)
                    if top:
                        pts.append(top)
        if len(pts) >= 2 and max(pts) > pts[0]:
            start, best = pts[0], max(pts)
            lifts.append({"exercise": name, "start": start, "best": best,
                          "change_pct": round((best - start) / start * 100, 1)})
    name = m.get("name") or "Member"
    return {
        "member": {"id": member_id, "name": name, "first_name": name.split(" ")[0],
                   # The member's own pathway, not the program name again.
                   "pathway": m.get("pathway")},
        "program": program["name"] if program else None,
        "period": {"start": comp.get("week1_date") or (logs[0]["date"] if logs else None),
                   "end": comp.get("week12_date") or (logs[-1]["date"] if logs else None)},
        "has_tests": comp["has_baseline"] and comp["has_retest"],
        "tests": comp["comparison"],
        "lifts": lifts,
        "stats": {"sessions": len(logs), "total_volume": round(sum(l.get("volume", 0) for l in logs)),
                  "weeks": len({l["week"] for l in logs})},
    }


def _public_snapshot(report: dict) -> dict:
    """Privacy-trimmed snapshot for the public share page: first name + performance only."""
    return {
        "first_name": report["member"]["first_name"],
        "program": report["program"],
        "tests": [t for t in report["tests"] if t.get("category") != "wellbeing" and t.get("week12") is not None],
        "lifts": report["lifts"],
        "stats": report["stats"],
    }


class ShareIn(BaseModel):
    member_id: str | None = None


async def _resolve_report_target(u: dict, member_id: str | None) -> str:
    if not member_id or member_id == u["id"]:
        return u["id"]
    if u["role"] not in ("coach", "admin"):
        raise HTTPException(403, "Not allowed")
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Member not found")
    if u["role"] == "coach" and m.get("coach_id") != u["id"]:
        raise HTTPException(403, "Not your athlete")
    return member_id


@api.get("/member/report")
async def member_report(u: dict = Depends(current_user)):
    report = await _report_data(u["id"])
    existing = await db.shared_reports.find_one({"member_id": u["id"]}, NO_ID)
    report["share_token"] = existing["token"] if existing else None
    return report


@api.get("/coach/member/{member_id}/report")
async def coach_member_report(member_id: str, u: dict = Depends(require_roles("coach", "admin"))):
    await _resolve_report_target(u, member_id)
    report = await _report_data(member_id)
    existing = await db.shared_reports.find_one({"member_id": member_id}, NO_ID)
    report["share_token"] = existing["token"] if existing else None
    return report


class SendReportIn(BaseModel):
    recipient: str = "member"  # "member" | "parent"
    email: str | None = None


@api.post("/coach/member/{member_id}/send-report")
async def coach_send_report(member_id: str, body: SendReportIn, u: dict = Depends(require_roles("coach", "admin"))):
    from email_service import send_email, EMAIL_FROM_NAME
    from html import escape
    await _resolve_report_target(u, member_id)
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Member not found")
    prof = m.get("profile") or {}
    to = (body.email or "").strip() or None
    if not to:
        if body.recipient == "parent":
            to = ((m.get("guardian_info") or {}).get("email")
                  or (prof.get("guardian") or {}).get("email")
                  or (prof.get("emergency_contact") or {}).get("email"))
            if not to and m.get("guardian_id"):
                g = await db.users.find_one({"id": m["guardian_id"]}, NO_ID)
                to = g.get("email") if g else None
        else:
            to = m.get("email")
    if not to:
        raise HTTPException(400, "No email on file for that recipient. Enter one to send.")
    report = await _report_data(member_id)
    # Ensure a public share token exists so recipient can open the full report.
    existing = await db.shared_reports.find_one({"member_id": member_id}, NO_ID)
    import uuid
    token = existing["token"] if _share_reusable(existing) else new_share_token()
    await db.shared_reports.replace_one({"member_id": member_id}, {
        "token": token, "member_id": member_id, "snapshot": _public_snapshot(report),
        "created_at": existing["created_at"] if existing else now_iso(), "updated_at": now_iso(),
        "created_by": u["id"]}, upsert=True)
    link = f"{config.PUBLIC_BASE_URL}/api/share/report/{token}"
    name = m.get("name") or "Your athlete"
    stats = report.get("stats", {})
    link_html = (f'<p style="margin:16px 0"><a href="{escape(link)}" '
                 f'style="background:#22E4E4;color:#04110F;text-decoration:none;padding:11px 20px;'
                 f'border-radius:8px;font-weight:bold;font-size:14px">View full report</a></p>') if link else ""
    html = (
        f'<table role="presentation" width="100%" style="background:#080B0D"><tr><td align="center" style="padding:28px 16px">'
        f'<table role="presentation" width="100%" style="max-width:460px;background:#10151A;border:1px solid #1E293B;border-radius:14px">'
        f'<tr><td style="padding:28px;font-family:Arial,sans-serif;color:#E5E7EB">'
        f'<div style="font-weight:bold;font-size:22px;font-style:italic;color:#fff">HYPERFIT<span style="color:#22E4E4">360</span></div>'
        f'<div style="color:#22E4E4;letter-spacing:3px;font-size:11px;margin-top:2px">SELF. CARE. CLUB.</div>'
        f'<h1 style="font-size:19px;color:#fff;margin:22px 0 10px">{escape(name)}&rsquo;s 12-Week Report</h1>'
        f'<p style="margin:0 0 8px;color:#9AA5B1;font-size:14px">Program: {escape(report.get("program") or "HYPERFIT360")}</p>'
        f'<p style="margin:0 0 8px;color:#9AA5B1;font-size:14px">Sessions: {stats.get("sessions", 0)} &bull; '
        f'Weeks trained: {stats.get("weeks", 0)}</p>'
        f'{link_html}'
        f'<p style="margin:16px 0 0;color:#5B6672;font-size:12px">Sent by your coach via the {escape(EMAIL_FROM_NAME)} app.</p>'
        f'</td></tr></table></td></tr></table>'
    )
    try:
        await send_email(to=to, subject=f"{name}'s HYPERFIT360 12-Week Report", html=html)
    except Exception as e:
        logger.error(f"Coach report email failed: {e}")
        raise HTTPException(502, "Couldn't send the email right now. Please try again in a moment.")
    await audit(u["id"], u["role"], "report_sent", member_id, {"recipient": body.recipient})
    masked = to[:2] + "***" + to[to.find("@"):] if "@" in to else "***"
    return {"ok": True, "sent_to": masked, "recipient": body.recipient}


@api.post("/report/share")
async def share_report(body: ShareIn, u: dict = Depends(current_user)):
    import uuid
    target = await _resolve_report_target(u, body.member_id)
    report = await _report_data(target)
    existing = await db.shared_reports.find_one({"member_id": target}, NO_ID)
    token = existing["token"] if _share_reusable(existing) else new_share_token()
    await db.shared_reports.replace_one({"member_id": target}, {
        "token": token, "member_id": target, "snapshot": _public_snapshot(report),
        "created_at": existing["created_at"] if existing else now_iso(), "updated_at": now_iso(),
        "created_by": u["id"],
    }, upsert=True)
    await audit(u["id"], u["role"], "report_shared", target)
    return {"token": token}


def _share_html(s: dict) -> str:
    import html as h
    first = h.escape(s.get("first_name") or "Member")
    program = h.escape(s.get("program") or "HyperFit Program")
    stats = s.get("stats", {})

    def fmt(v):
        return int(v) if isinstance(v, (int, float)) and float(v).is_integer() else v

    def delta_badge(pct, improved):
        color = "#34D399" if improved else "#FBBF24"
        sign = "+" if pct is not None and pct > 0 else ""
        return f'<span class="delta" style="color:{color};border-color:{color}">{sign}{pct}%</span>'

    test_rows = ""
    for t in s.get("tests", []):
        test_rows += (
            f'<div class="row"><div class="rowname">{h.escape(t["name"])}</div>'
            f'<div class="rowvals">{t["week1"]} <span class="arrow">&rarr;</span> '
            f'<b>{t["week12"]}</b> <span class="unit">{h.escape(t["unit"])}</span></div>'
            f'{delta_badge(t["change_pct"], t["improved"])}</div>'
        )
    lift_rows = ""
    for l in s.get("lifts", []):
        lift_rows += (
            f'<div class="row"><div class="rowname">{h.escape(l["exercise"])}</div>'
            f'<div class="rowvals">{fmt(l["start"])} <span class="arrow">&rarr;</span> '
            f'<b>{fmt(l["best"])}</b> <span class="unit">kg</span></div>'
            f'{delta_badge(l["change_pct"], True)}</div>'
        )
    tests_section = f'<div class="label">Week 1 &rarr; Week 12 Testing</div><div class="panel">{test_rows}</div>' if test_rows else ""
    lifts_section = f'<div class="label">Training Lifts &mdash; Start &rarr; Best</div><div class="panel">{lift_rows}</div>' if lift_rows else ""

    css = """
    *{margin:0;padding:0;box-sizing:border-box}
    body{background:#080B0D;color:#fff;font-family:'DM Sans',-apple-system,sans-serif;display:flex;justify-content:center;padding:24px 16px}
    .card{width:100%;max-width:440px}
    .brand{font-family:'Barlow Condensed',sans-serif;font-style:italic;font-weight:700;font-size:34px;letter-spacing:-.5px}
    .brand .out{color:transparent;-webkit-text-stroke:1.4px #fff}
    .motto{font-family:Georgia,serif;color:#22E4E4;letter-spacing:3px;font-size:12px;margin-top:2px}
    .hero{margin:28px 0 20px;border-left:3px solid #22E4E4;padding-left:14px}
    .hero h1{font-family:'Barlow Condensed',sans-serif;font-weight:700;font-size:40px;line-height:1;text-transform:uppercase}
    .hero p{color:#9AA5B1;font-size:13px;margin-top:6px}
    .statgrid{display:flex;gap:10px;margin-bottom:20px}
    .stat{flex:1;background:#10151A;border:1px solid #1E293B;border-radius:12px;padding:14px 12px}
    .stat .v{font-family:'Barlow Condensed',sans-serif;font-weight:700;font-size:26px;color:#22E4E4}
    .stat .k{font-size:10px;letter-spacing:1.2px;text-transform:uppercase;color:#9AA5B1;margin-top:2px}
    .label{font-size:11px;letter-spacing:1.5px;text-transform:uppercase;color:#9AA5B1;margin:18px 0 8px}
    .panel{background:#10151A;border:1px solid #1E293B;border-radius:12px;padding:6px 14px}
    .row{display:flex;align-items:center;gap:10px;padding:11px 0;border-bottom:1px solid #1E293B}
    .row:last-child{border-bottom:none}
    .rowname{flex:1;font-size:14px}
    .rowvals{color:#E5E7EB;font-size:14px;white-space:nowrap}
    .rowvals b{color:#fff}
    .arrow{color:#22E4E4}
    .unit{color:#5B6672;font-size:11px}
    .delta{font-family:'Barlow Condensed',sans-serif;font-weight:600;font-size:14px;border:1px solid;border-radius:6px;padding:2px 7px;min-width:52px;text-align:center}
    .foot{margin-top:26px;text-align:center;color:#5B6672;font-size:11px;letter-spacing:1px}
    .foot .m{color:#22E4E4;font-family:Georgia,serif;letter-spacing:3px;font-size:12px;margin-bottom:4px}
    """
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{first}&rsquo;s 12-Week Progress &mdash; HYPERFIT360</title>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@1,600;1,700&family=DM+Sans:wght@400;500&display=swap" rel="stylesheet">
<style>{css}</style></head><body><div class="card">
<div class="brand">HYPER<span class="out">FIT</span><span style="color:#22E4E4">360</span></div>
<div class="motto">SELF. CARE. CLUB.</div>
<div class="hero"><h1>{first}&rsquo;s 12-Week<br>Transformation</h1><p>{program} &bull; HYPERFIT360</p></div>
<div class="statgrid">
<div class="stat"><div class="v">{stats.get("sessions", 0)}</div><div class="k">Sessions</div></div>
<div class="stat"><div class="v">{round(stats.get("total_volume", 0) / 1000, 1)}k</div><div class="k">kg lifted</div></div>
<div class="stat"><div class="v">{stats.get("weeks", 0)}</div><div class="k">Weeks</div></div>
</div>
{tests_section}
{lifts_section}
<div class="foot"><div class="m">SELF. CARE. CLUB.</div>HYPERFIT360 &bull; MEMBER PERFORMANCE REPORT</div>
</div></body></html>"""


SHARE_LINK_DAYS = 90


def new_share_token() -> str:
    """128 random bits. A share link is the only thing guarding someone's results."""
    import secrets
    return secrets.token_urlsafe(16)


def share_link_expired(doc: dict) -> bool:
    """Share links carry health results, so they stop working after a while.
    Sharing again (or the coach re-sending) starts the clock afresh."""
    from datetime import timedelta
    try:
        stamp = datetime.fromisoformat(doc.get("updated_at") or doc.get("created_at"))
    except (TypeError, ValueError):
        return True
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - stamp > timedelta(days=SHARE_LINK_DAYS)


def _share_reusable(existing: dict | None) -> bool:
    """Keep a member's current link when re-sharing, unless it is one of the
    short early tokens or has already expired - then issue a strong one."""
    return bool(existing) and len(existing.get("token") or "") >= 20 \
        and not share_link_expired(existing)


@api.get("/share/report/{token}")
async def public_report(token: str):
    from fastapi.responses import HTMLResponse
    doc = await db.shared_reports.find_one({"token": token}, NO_ID)
    if not doc or share_link_expired(doc):
        return HTMLResponse(
            "<html><body style='background:#080B0D;color:#9AA5B1;font-family:sans-serif;"
            "display:flex;align-items:center;justify-content:center;height:100vh'>"
            "<p>This report link is no longer available.</p></body></html>", status_code=404)
    return HTMLResponse(_share_html(doc["snapshot"]))


@api.get("/download/checklist")
async def download_checklist(u: dict = Depends(require_roles("admin"))):
    """The internal build checklist - how the app is put together, so staff only."""
    from fastapi.responses import FileResponse
    import os
    path = os.path.join(os.path.dirname(__file__), "HYPERFIT360_Checklist.pdf")
    if not os.path.exists(path):
        raise HTTPException(404, "Checklist not found")
    return FileResponse(path, media_type="application/pdf", filename="HYPERFIT360_Checklist.pdf")


# ---- Coach AI assist ----
class SuggestIn(BaseModel):
    checkin_id: str


async def _llm(system: str, prompt: str) -> str:
    return await ai.complete(system, prompt)


@api.post("/coach/ai/suggest-reply")
async def ai_suggest_reply(body: SuggestIn, u: dict = Depends(require_roles("coach", "admin"))):
    c = await db.checkins.find_one({"id": body.checkin_id}, NO_ID)
    if not c:
        raise HTTPException(404, "Check-in not found")
    m = await db.users.find_one({"id": c["member_id"]}, NO_ID)
    prompt = (
        f"Member: {m.get('name')}. Weekly check-in (week {c['week']}):\n"
        f"- Training completion: {c['training_pct']}%\n- Energy {c['energy']}/5, Sleep {c['sleep']}/5, "
        f"Stress {c['stress']}/5, Nutrition {c['nutrition']}/5\n"
        f"- Soreness: {c.get('soreness')}\n- Weekly win: {c.get('weekly_win')}\n"
        f"- Main barrier: {c.get('main_barrier')}\n- Help requested: {c.get('help_requested')} "
        f"({c.get('help_message') or 'n/a'})\n\n"
        "Write a warm, specific, non-punitive coach reply (2-3 sentences) and ONE concrete action item. "
        "Return as: REPLY: <text>\\nACTION: <text>"
    )
    try:
        out = await _llm("You are Ella, a supportive strength coach at HYPERFIT360. Be encouraging, specific, never shaming.", prompt)
    except Exception as e:
        logger.error(f"AI suggest failed: {e}")
        raise HTTPException(502, "AI service unavailable")
    reply, action = out, None
    if "ACTION:" in out:
        parts = out.split("ACTION:", 1)
        reply = parts[0].replace("REPLY:", "").strip()
        action = parts[1].strip()
    else:
        reply = out.replace("REPLY:", "").strip()
    return {"reply": reply, "action_item": action}


@api.get("/coach/ai/summary/{member_id}")
async def ai_summary(member_id: str, u: dict = Depends(require_roles("coach", "admin"))):
    checkins = await db.checkins.find({"member_id": member_id}, NO_ID).sort("week", 1).to_list(20)
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not checkins:
        return {"summary": "No check-ins yet for this member."}
    lines = [f"Wk{c['week']}: train {c['training_pct']}%, energy {c['energy']}, sleep {c['sleep']}, "
             f"stress {c['stress']}, nutrition {c['nutrition']}, barrier '{c.get('main_barrier')}'" for c in checkins]
    prompt = (f"Member {m.get('name')} recent check-ins:\n" + "\n".join(lines) +
              "\n\nWrite a 3-sentence coaching summary: trend, one risk, one recommended focus.")
    try:
        out = await _llm("You are a concise strength coach summarising member trends for another coach.", prompt)
    except Exception as e:
        logger.error(f"AI summary failed: {e}")
        raise HTTPException(502, "AI service unavailable")
    return {"summary": out.strip()}


# ============================ Admin ============================
@api.get("/admin/plans")
async def list_plans(u: dict = Depends(current_user)):
    return await db.plans.find({}, NO_ID).sort("order", 1).to_list(100)


@api.post("/admin/plans")
async def upsert_plan(body: PlanIn, u: dict = Depends(require_roles("admin"))):
    import uuid
    pid = body.id or ("plan_" + uuid.uuid4().hex[:8])
    doc = body.model_dump()
    doc["id"] = pid
    if "order" not in doc:
        doc["order"] = await db.plans.count_documents({}) + 1
    await db.plans.replace_one({"id": pid}, {**doc, "order": doc.get("order", 99)}, upsert=True)
    await audit(u["id"], u["role"], "plan_upsert", pid)
    return {"ok": True, "id": pid}


@api.delete("/admin/plans/{plan_id}")
async def delete_plan(plan_id: str, u: dict = Depends(require_roles("admin"))):
    await db.plans.update_one({"id": plan_id}, {"$set": {"active": False}})
    await audit(u["id"], u["role"], "plan_deactivate", plan_id)
    return {"ok": True}


@api.get("/admin/exercises")
async def list_exercises(u: dict = Depends(require_roles("coach", "admin"))):
    return await db.exercises.find({}, NO_ID).to_list(500)


@api.post("/admin/exercises")
async def upsert_exercise(body: ExerciseIn, u: dict = Depends(require_roles("admin"))):
    import uuid
    eid = body.id or ("ex_" + uuid.uuid4().hex[:8])
    doc = body.model_dump()
    doc["id"] = eid
    await db.exercises.replace_one({"id": eid}, doc, upsert=True)
    await audit(u["id"], u["role"], "exercise_upsert", eid)
    return {"ok": True, "id": eid}


@api.get("/admin/retention")
async def retention(u: dict = Depends(require_roles("admin", "coach"))):
    members = await db.users.find({"role": {"$in": ["member", "youth_athlete"]}}, NO_ID).to_list(1000)
    total = len(members)
    # check-in completion this-ish period
    all_ci = await db.checkins.find({}, NO_ID).to_list(2000)
    resp_times = [c["response_time_hours"] for c in all_ci if c.get("response_time_hours") is not None]
    avg_resp = round(sum(resp_times) / len(resp_times), 1) if resp_times else None
    # at-risk
    queue = await coach_queue(u)
    # attendance this week (completed vs planned across members)
    planned = completed = 0
    prog_cache = {}
    for m in members:
        pid = m.get("program_id", "prog_8wk")
        if pid not in prog_cache:
            prog_cache[pid] = await db.programs.find_one({"id": pid}, NO_ID)
        prog = prog_cache[pid]
        tgt = len(prog.get("schedule", [])) if prog and prog.get("schedule") else 0
        if not tgt:
            continue
        mlogs = await db.workout_logs.find({"member_id": m["id"]}, NO_ID).to_list(400)
        if not mlogs:
            planned += tgt
            continue
        cw = max(l["week"] for l in mlogs)
        planned += tgt
        completed += min(tgt, len({l["day"] for l in mlogs if l["week"] == cw}))
    att_pct = round(completed / planned * 100) if planned else 0
    open_alerts = await db.ai_alerts.find({"status": "open"}, NO_ID).to_list(200)
    metrics = [
        {"key": "active_members", "label": "Active members", "value": total,
         "definition": "Current members with an active account.",
         "members": [m["id"] for m in members]},
        {"key": "attendance_rate", "label": "Attendance this week", "value": f"{att_pct}% ({completed}/{planned})",
         "definition": "Sessions completed vs planned this week across all members' programs.", "members": []},
        {"key": "checkin_completion", "label": "Check-in completion", "value": "{} / {}".format(len(all_ci), total),
         "definition": "Completed check-ins vs active members this period.", "members": []},
        {"key": "coach_response", "label": "Avg coach response", "value": (f"{avg_resp}h" if avg_resp else "\u2014"),
         "definition": "Mean hours from check-in submitted to coach reply.", "members": []},
        {"key": "ai_alerts", "label": "AI safety alerts (open)", "value": len(open_alerts),
         "definition": "Open safety/accountability alerts raised by the AI coach and awaiting action.",
         "members": [a["member_id"] for a in open_alerts]},
        {"key": "at_risk", "label": "At-risk members", "value": queue["count"],
         "definition": "Rule-based: help requested, pain flag, low wellbeing/training, or overdue check-in.",
         "members": [i["member"]["id"] for i in queue["items"]]},
    ]
    return {"metrics": metrics, "generated_at": now_iso(),
            "note": "Every metric drills to member records, role-permitting. Filters and exclusions stay visible."}


@api.get("/admin/programs")
async def admin_programs(u: dict = Depends(require_roles("admin"))):
    progs = await db.programs.find({"active": True}, NO_ID).to_list(100)
    return [{"id": p["id"], "name": p["name"], "type": p.get("type")} for p in progs]


@api.get("/admin/users")
async def admin_users(u: dict = Depends(require_roles("admin"))):
    users = await db.users.find({}, NO_ID).to_list(1000)
    return [public_user(x) for x in users]


@api.get("/admin/integrations")
async def admin_integrations(u: dict = Depends(require_roles("admin"))):
    """Which integrations are switched on, and what is missing from each.

    Booleans and variable names only - never a value. Reading this back is how
    the owner checks a key landed without having to delete a real account to
    find out.
    """
    def missing(*names):
        return [n for n in names if not (os.environ.get(n) or "").strip()]

    apple_rev = missing("APPLE_TEAM_ID", "APPLE_KEY_ID", "APPLE_PRIVATE_KEY")
    whatsapp_send = missing("WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_ACCESS_TOKEN")
    whatsapp_hook = missing("WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN")
    photos = missing("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
    google = missing("GOOGLE_CLIENT_IDS")
    strava_vars = missing("STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET")
    email = missing("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD")
    # Either key switches the AI features on, so neither alone is "missing"
    # while the other is set.
    ai_keys = [] if ai.configured() else ["OPENAI_API_KEY", "ANTHROPIC_API_KEY"]

    items = [
        {"key": "apple_signin", "name": "Sign in with Apple",
         "ready": True, "missing": [],
         "note": f"Verifying tokens for {apple_auth.CLIENT_ID}."},
        {"key": "apple_revocation", "name": "Apple token revocation",
         "ready": apple_auth.revocation_configured(), "missing": apple_rev,
         "note": "Apple requires a deleted account's sign-in to be revoked "
                 "(App Store guideline 5.1.1(v))."},
        {"key": "google_signin", "name": "Google Sign-In",
         "ready": not google, "missing": google,
         "note": "Members can still sign up with an email and password without it."},
        {"key": "email", "name": "Email (password resets, reports)",
         "ready": not email, "missing": email,
         "note": "Without it a forgotten password cannot be reset by the member."},
        {"key": "coach_chat", "name": "Coach chat to WhatsApp",
         "ready": not whatsapp_send and not whatsapp_hook,
         "missing": whatsapp_send + whatsapp_hook,
         "note": "Messages queue and deliver once this is on. Sending without "
                 "the webhook means replies never come back."},
        {"key": "strava", "name": "Strava",
         "ready": False if STRAVA_RETIRED else not strava_vars,
         "missing": [] if STRAVA_RETIRED else strava_vars,
         "note": ("Removed from HYPERFIT360 (November 2026): no new connections, and the "
                  "existing ones were ended at Strava." if STRAVA_RETIRED else
                  "Members connect their own Strava so their runs fill in the "
                  "timed pods instead of being typed twice.")},
        {"key": "photos", "name": "Photo uploads",
         "ready": not photos, "missing": photos,
         "note": "Profile pictures and event images are disabled without it."},
        {"key": "ai",
         "name": f"{ai.PROVIDER or 'AI'} ({ai.MODEL})" if ai.configured() else "AI drafting",
         "ready": ai.configured(), "missing": ai_keys,
         "note": "Three staff-facing features need it: the coach's assistant, "
                 "suggested replies on a check-in, and sample meal plans. "
                 "Without it each one says so instead of answering. No member "
                 "feature depends on it. Either key works - set AI_PROVIDER to "
                 "choose when both are present."},
    ]
    return {"integrations": items,
            "ready_count": sum(1 for i in items if i["ready"]),
            "total": len(items)}


@api.get("/admin/audit")
async def admin_audit(u: dict = Depends(require_roles("admin"))):
    return await db.audit_events.find({}, NO_ID).sort("timestamp", -1).to_list(200)


# ============================ Access codes (admin-generated) ============================
class AccessCodeIn(BaseModel):
    type: str  # "app" | "program"
    program_id: str | None = None
    label: str | None = None
    reusable: bool = True
    member_id: str | None = None


class RedeemIn(BaseModel):
    code: str


def _gen_code(prefix: str) -> str:
    import random, string
    return prefix + "-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))


@api.get("/admin/access-codes")
async def list_access_codes(u: dict = Depends(require_roles("admin"))):
    codes = await db.access_codes.find({}, NO_ID).sort("created_at", -1).to_list(200)
    progs = {p["id"]: p["name"] for p in await db.programs.find({}, NO_ID).to_list(100)}
    members = {m["id"]: m.get("name") for m in await db.users.find({}, NO_ID).to_list(1000)}
    for c in codes:
        c["program_name"] = progs.get(c.get("program_id"))
        c["member_name"] = members.get(c.get("member_id"))
        c["use_count"] = len(c.get("used_by", []))
    return codes


@api.post("/admin/access-codes")
async def create_access_code(body: AccessCodeIn, u: dict = Depends(require_roles("admin"))):
    import uuid
    if body.type not in ("app", "program"):
        raise HTTPException(400, "type must be 'app' or 'program'")
    if body.type == "program" and not body.program_id:
        raise HTTPException(400, "program_id required for a program code")
    prefix = "HYPER" if body.type == "app" else "PROG"
    code = _gen_code(prefix)
    while await db.access_codes.find_one({"code": code}):
        code = _gen_code(prefix)
    doc = {"id": "code_" + uuid.uuid4().hex[:10], "code": code, "type": body.type,
           "program_id": body.program_id, "label": body.label, "reusable": body.reusable,
           "member_id": body.member_id, "active": True, "used_by": [],
           "created_by": u["id"], "created_at": now_iso()}
    await db.access_codes.insert_one(doc)
    await audit(u["id"], u["role"], "access_code_created", doc["id"], {"type": body.type})
    doc.pop("_id", None)
    return doc


@api.delete("/admin/access-codes/{code_id}")
async def deactivate_access_code(code_id: str, u: dict = Depends(require_roles("admin"))):
    await db.access_codes.update_one({"id": code_id}, {"$set": {"active": False}})
    await audit(u["id"], u["role"], "access_code_deactivated", code_id)
    return {"ok": True}


REDEEM_MAX_WRONG = 10


@api.post("/access/redeem")
async def redeem_code(body: RedeemIn, u: dict = Depends(current_user)):
    code = (body.code or "").strip().upper()
    # Codes are short enough to guess given unlimited tries; ten wrong ones an
    # hour is plenty for a typo and useless for guessing. Checked before the
    # lookup, so a locked-out guesser cannot tell a right code from a wrong one.
    if await attempts_in_window(f"redeem:{u['id']}", 60) >= REDEEM_MAX_WRONG:
        raise HTTPException(429, "Too many incorrect codes. Try again in an hour, "
                                 "or ask the front desk for your code.")
    c = await db.access_codes.find_one({"code": code, "active": True}, NO_ID)
    if not c:
        await record_attempt(f"redeem:{u['id']}")
        raise HTTPException(404, "Invalid or inactive code")
    if c.get("member_id") and c["member_id"] != u["id"]:
        raise HTTPException(403, "This code is assigned to another member")
    if not c.get("reusable") and c.get("used_by"):
        raise HTTPException(409, "This code has already been used")
    if u["id"] not in c.get("used_by", []):
        await db.access_codes.update_one({"id": c["id"]}, {"$push": {"used_by": u["id"]}})
    if c["type"] == "app":
        await db.users.update_one({"id": u["id"]}, {"$set": {"app_unlocked": True}})
    else:
        await db.users.update_one({"id": u["id"]}, {"$addToSet": {"unlocked_programs": c["program_id"]}})
    await audit(u["id"], u["role"], "access_code_redeemed", c["id"], {"type": c["type"]})
    fresh = await db.users.find_one({"id": u["id"]}, NO_ID)
    prog = await db.programs.find_one({"id": c.get("program_id")}, NO_ID) if c.get("program_id") else None
    return {"ok": True, "type": c["type"], "program_id": c.get("program_id"),
            "program_name": prog["name"] if prog else None, "user": public_user(fresh)}


# ============================ HYROX program ============================
class HyroxEntry(BaseModel):
    n: int
    value: float


class HyroxLogIn(BaseModel):
    week: int
    entries: list[HyroxEntry]
    meps: int | None = None
    effort: int | None = None
    duration_min: int | None = None
    kcal: int | None = None


@api.get("/member/hyrox")
async def hyrox_overview(week: int = 0, u: dict = Depends(current_user)):
    prog = await db.programs.find_one({"id": "prog_hyrox"}, NO_ID)
    logs = await db.hyrox_logs.find({"member_id": u["id"]}, NO_ID).to_list(100)
    weeks_logged = sorted({l["week"] for l in logs})
    current_week = min(12, (max(weeks_logged) + 1) if weeks_logged else 1)
    if week == 0:
        week = current_week
    existing = next((l for l in logs if l["week"] == week), None)
    prev = next((l for l in sorted(logs, key=lambda x: x["week"], reverse=True) if l["week"] < week), None)
    prev_by_n = {e["n"]: e for e in (prev["entries"] if prev else [])}
    target_sec = hyrox_target_seconds(week)
    stations = []
    for s in HYROX_STATIONS:
        ex = next((e for e in existing["entries"] if e["n"] == s["n"]), None) if existing else None
        stations.append({**s, "value": ex["value"] if ex else None,
                         "previous": prev_by_n.get(s["n"], {}).get("value")})
    return {"program": prog["name"] if prog else "HYROX Simulation", "description": prog.get("description") if prog else "",
            "week": week, "current_week": current_week, "total_weeks": 12,
            "target_sec": target_sec, "target": fmt_mmss(target_sec),
            "metrics": {"meps": (existing or {}).get("meps"), "effort": (existing or {}).get("effort"),
                        "duration_min": (existing or {}).get("duration_min"), "kcal": (existing or {}).get("kcal")},
            "stations": stations, "logged_weeks": weeks_logged, "has_log": existing is not None}


@api.post("/member/hyrox/log")
async def hyrox_log(body: HyroxLogIn, u: dict = Depends(current_user)):
    stmap = {s["n"]: s for s in HYROX_STATIONS}
    entries = [{"n": e.n, "name": stmap[e.n]["name"], "type": stmap[e.n]["type"],
                "unit": stmap[e.n]["unit"], "value": e.value} for e in body.entries if e.n in stmap]
    doc = {"id": f"hyrox_{u['id']}_{body.week}", "member_id": u["id"], "program_id": "prog_hyrox",
           "week": body.week, "entries": entries,
           "meps": body.meps, "effort": body.effort, "duration_min": body.duration_min, "kcal": body.kcal,
           "date": now_iso(), "created_at": now_iso()}
    await db.hyrox_logs.replace_one({"id": doc["id"]}, doc, upsert=True)
    return {"ok": True, "week": body.week, "stations_logged": len(entries)}


@api.get("/member/hyrox/progress")
async def hyrox_progress(u: dict = Depends(current_user)):
    logs = await db.hyrox_logs.find({"member_id": u["id"]}, NO_ID).sort("week", 1).to_list(100)
    series = []
    for s in HYROX_STATIONS:
        pts = []
        for l in logs:
            e = next((x for x in l["entries"] if x["n"] == s["n"]), None)
            if e and e.get("value") is not None:
                pts.append({"week": l["week"], "value": e["value"]})
        if pts:
            first, last = pts[0]["value"], pts[-1]["value"]
            change = round((last - first) / first * 100, 1) if first else None
            series.append({"n": s["n"], "name": s["name"], "unit": s["unit"], "type": s["type"],
                           "series": pts, "start": first, "latest": last, "change_pct": change})
    return {"weeks_logged": sorted({l["week"] for l in logs}), "stations": series}


# ============================ Nutrition & habits ============================
class HabitIn(BaseModel):
    habit_key: str
    done: bool
    date: str | None = None


def _today_str() -> str:
    """The club's day, not the server's. See clock.py."""
    return clock.today_str()


@api.get("/member/nutrition")
async def nutrition(u: dict = Depends(current_user)):
    from datetime import date, timedelta as td
    today = _today_str()
    doc = await db.habit_logs.find_one({"member_id": u["id"], "date": today}, NO_ID)
    done_map = (doc.get("habits") if doc else {}) or {}
    all_logs = await db.habit_logs.find({"member_id": u["id"]}, NO_ID).to_list(400)
    done_dates = {l["date"] for l in all_logs if any((l.get("habits") or {}).values())}
    streak = 0
    d = clock.today()
    if d.strftime("%Y-%m-%d") not in done_dates:
        d = d - td(days=1)
    while d.strftime("%Y-%m-%d") in done_dates:
        streak += 1
        d -= td(days=1)
    habits = [{**h, "done": bool(done_map.get(h["key"]))} for h in DAILY_HABITS]
    return {"sections": NUTRITION_SECTIONS, "disclaimer": NUTRITION_DISCLAIMER,
            "habits": habits, "date": today, "completed": sum(1 for h in habits if h["done"]),
            "total": len(DAILY_HABITS), "streak": streak}


@api.post("/member/nutrition/habit")
async def toggle_habit(body: HabitIn, u: dict = Depends(current_user)):
    day = body.date or _today_str()
    doc = await db.habit_logs.find_one({"member_id": u["id"], "date": day}, NO_ID)
    habits = (doc.get("habits") if doc else {}) or {}
    habits[body.habit_key] = body.done
    await db.habit_logs.replace_one({"member_id": u["id"], "date": day},
                                    {"member_id": u["id"], "date": day, "habits": habits,
                                     "updated_at": now_iso()}, upsert=True)
    return {"ok": True, "completed": sum(1 for v in habits.values() if v)}


# ============================ Nutrition plans (goal → style → calories) ============================
class NutritionSelectIn(BaseModel):
    goal_key: str
    plan_key: str
    calorie: int


async def _gen_nutrition(p: dict, macros: dict):
    import json, re
    prompt = (
        f"Create a one-day sample meal plan for the '{p['name']}' style ({p['note']}). "
        f"Dietary style: {p['diet']} (respect strictly). "
        f"Daily targets: {macros['calories']} kcal, {macros['protein_g']}g protein, "
        f"{macros['carbs_g']}g carbs, {macros['fat_g']}g fat. "
        "Return ONLY valid minified JSON (no markdown, no commentary) with EXACTLY this shape: "
        '{"breakfast":[{"name":"","kcal":0}],"lunch":[{"name":"","kcal":0}],'
        '"dinner":[{"name":"","kcal":0}],"snacks":[{"name":"","kcal":0}],'
        '"substitutions":[{"from":"","to":""}],"shopping_list":[""]}. '
        "Provide 3 options each for breakfast, lunch, dinner and snacks; 4 substitutions; "
        "and ~16 shopping-list items. Keep meal names short and Australian-friendly."
    )
    try:
        raw = await ai.complete(
            "You are an Accredited Practising Dietitian's assistant creating draft sample "
            "meal plans. Output strict JSON only.",
            prompt)
        # The model is asked for bare JSON, but a stray sentence around it should
        # not lose the whole plan - pull the outermost object out either way.
        m = re.search(r"\{.*\}", raw, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception as e:
        logger.error(f"Nutrition generation error: {e}")
        return None


@api.get("/member/nutrition-plans")
async def nutrition_plans(u: dict = Depends(current_user)):
    return {"goals": NUTRITION_GOALS, "calorie_levels": CALORIE_LEVELS,
            "calorie_min": CALORIE_MIN, "calorie_max": CALORIE_MAX, "calorie_step": CALORIE_STEP,
            "active": u.get("nutrition_plan"), "disclaimer": NUTRITION_PLAN_DISCLAIMER}


@api.get("/member/nutrition-plan")
async def nutrition_plan(plan: str, calorie: int, u: dict = Depends(current_user)):
    g, p = find_nutrition_plan(plan)
    if not p:
        raise HTTPException(404, "Unknown plan")
    if not calories_in_range(calorie):
        raise HTTPException(400, f"Daily calories must be between {CALORIE_MIN} and {CALORIE_MAX}")
    calorie = normalise_calories(calorie)
    macros = macro_targets(calorie, p["split"])
    cache_key = f"{plan}:{calorie}"
    cached = await db.nutrition_plan_cache.find_one({"key": cache_key}, NO_ID)
    meals = cached["data"] if cached else await _gen_nutrition(p, macros)
    if not cached and meals:
        await db.nutrition_plan_cache.insert_one({"key": cache_key, "data": meals, "created_at": now_iso()})
    active = u.get("nutrition_plan") or {}
    return {"goal": g["name"], "goal_key": g["key"], "plan": p, "macros": macros, "meals": meals,
            "disclaimer": NUTRITION_PLAN_DISCLAIMER, "status": "draft_pending_review",
            "is_active": active.get("plan_key") == plan and active.get("calorie") == calorie}


@api.post("/member/nutrition-plan/select")
async def select_nutrition_plan(body: NutritionSelectIn, u: dict = Depends(current_user)):
    g, p = find_nutrition_plan(body.plan_key)
    if not p:
        raise HTTPException(404, "Unknown plan")
    if not calories_in_range(body.calorie):
        raise HTTPException(400, f"Daily calories must be between {CALORIE_MIN} and {CALORIE_MAX}")
    body.calorie = normalise_calories(body.calorie)
    macros = macro_targets(body.calorie, p["split"])
    plan = {"goal_key": g["key"], "goal": g["name"], "plan_key": p["key"], "plan_name": p["name"],
            "calorie": body.calorie, "macros": macros, "selected_at": now_iso()}
    await db.users.update_one({"id": u["id"]}, {"$set": {"nutrition_plan": plan}})
    await audit(u["id"], u["role"], "nutrition_plan_selected", u["id"], {"plan": p["key"], "calorie": body.calorie})
    return {"ok": True, "active": plan}


# ============================ Recovery tracking (1 session / week) ============================
class RecoveryIn(BaseModel):
    entries: dict  # {modality_key: minutes}
    notes: str | None = None
    week: str | None = None  # ISO year-week key e.g. "2026-W34"


def _iso_week(d=None) -> str:
    from datetime import date
    d = d or clock.today()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


@api.get("/member/recovery")
async def recovery(u: dict = Depends(current_user)):
    week = _iso_week()
    doc = await db.recovery_logs.find_one({"member_id": u["id"], "week": week}, NO_ID)
    mins = (doc.get("modalities") if doc else {}) or {}
    all_logs = await db.recovery_logs.find({"member_id": u["id"]}, NO_ID).to_list(400)
    done_weeks = sorted({l["week"] for l in all_logs if any((l.get("modalities") or {}).values())}, reverse=True)
    # weekly streak: consecutive ISO weeks with a session ending this/last week
    from datetime import date, timedelta as td
    streak = 0
    cur = clock.today()
    if _iso_week(cur) not in done_weeks:
        cur = cur - td(days=7)
    while _iso_week(cur) in done_weeks:
        streak += 1
        cur -= td(days=7)
    modalities = [{**m, "minutes": mins.get(m["key"], 0)} for m in RECOVERY_MODALITIES]
    this_done = any(mins.values())
    recent = sorted([l for l in all_logs if any((l.get("modalities") or {}).values())],
                    key=lambda x: x["week"], reverse=True)[:8]
    recent = [{"week": r["week"], "total": sum((r.get("modalities") or {}).values()),
               "notes": r.get("notes"), "modalities": r.get("modalities", {})} for r in recent]
    return {"modalities": modalities, "week": week, "this_week_done": this_done,
            "this_week_total": sum(mins.values()), "notes": doc.get("notes") if doc else "",
            "weeks_completed": len(done_weeks), "streak": streak, "recent": recent,
            "target_per_week": 1}


@api.post("/member/recovery/log")
async def recovery_log(body: RecoveryIn, u: dict = Depends(current_user)):
    week = body.week or _iso_week()
    clean = {m["key"]: max(0, int(body.entries.get(m["key"], 0) or 0)) for m in RECOVERY_MODALITIES}
    await db.recovery_logs.replace_one({"member_id": u["id"], "week": week},
                                       {"member_id": u["id"], "week": week, "modalities": clean,
                                        "notes": (body.notes or "").strip(), "updated_at": now_iso()}, upsert=True)
    return {"ok": True, "total": sum(clean.values()), "week": week}


# ============================ Partners drop box ============================
@api.get("/member/partners")
async def partners(u: dict = Depends(current_user)):
    return {"partners": PARTNERS, "filters": PARTNER_FILTERS}


# ============================ Gym / business info (Home page) ============================
@api.get("/member/gym")
async def member_gym(u: dict = Depends(current_user)):
    """What HYPERFIT360 provides, for the Home page. Served rather than bundled so
    hours and contact details can be corrected without an app store release."""
    # The WhatsApp line is a coach's own phone. Members reach it through coach
    # chat, never directly, so the number stays on the server.
    gym = {k: v for k, v in GYM_INFO.items() if not k.startswith("whatsapp")}
    return {"gym": gym, "welcome": welcome_copy()}


# ============================ Coach chat (relayed over WhatsApp) ============================
# Members chat in the app; coaches answer in their own WhatsApp. whatsapp.py
# explains the relay and the 24-hour rule it works within.
#
# The coach's number never leaves the server. Members only ever see the chat,
# and a message is never handed to a wa.me link. If the relay is not switched
# on yet, the message waits here as "queued" and goes out as soon as it is.

COACH_CHAT_MAX_CHARS = 1000
# Enough for a real conversation, not enough to flood a coach's phone.
COACH_CHAT_BURST = 20
COACH_CHAT_BURST_MINUTES = 10
# A message delivered this long after it was written says when it was written.
COACH_CHAT_LATE_MINUTES = 10


class CoachChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=COACH_CHAT_MAX_CHARS)


def _coach_line() -> str | None:
    return whatsapp.coach_number(GYM_INFO.get("whatsapp"))


def _chat_live() -> bool:
    return whatsapp.configured() and bool(_coach_line())


def _chat_public(m: dict) -> dict:
    return {k: m.get(k) for k in ("id", "from", "text", "status", "created_at")}


def _delivery_text(m: dict) -> str:
    """The message as the coach receives it.

    One that waited in the queue carries the time it was written, so "can I
    come in today?" is not read as today's question days later.
    """
    from datetime import timedelta
    try:
        written = datetime.fromisoformat(m["created_at"])
        if written.tzinfo is None:
            written = written.replace(tzinfo=timezone.utc)
    except (KeyError, ValueError):
        return m["text"]
    if datetime.now(timezone.utc) - written < timedelta(minutes=COACH_CHAT_LATE_MINUTES):
        return m["text"]
    try:
        from zoneinfo import ZoneInfo
        local = written.astimezone(ZoneInfo("Australia/Melbourne"))
    except Exception:
        local = written
    hour = local.strftime("%I").lstrip("0")
    stamp = f"{local.strftime('%a')} {local.day} {local.strftime('%b')}, {hour}:{local.strftime('%M')}{local.strftime('%p').lower()}"
    return f"(Sent {stamp}) {m['text']}"


async def _deliver(m: dict) -> dict:
    """Send one member message to the coach's WhatsApp and record the outcome.

    The message is claimed first, so the app polling at the same moment as a
    send can never deliver it twice.
    """
    claimed = await db.coach_messages.find_one_and_update(
        {"id": m["id"], "from": "member", "status": {"$in": ["queued", "failed"]}},
        {"$set": {"status": "sending"}}, projection=NO_ID, return_document=ReturnDocument.AFTER)
    if not claimed:
        return await db.coach_messages.find_one({"id": m["id"]}, NO_ID) or m

    to = _coach_line()
    member = await db.users.find_one({"id": claimed["member_id"]}, NO_ID) or {}
    line = await db.whatsapp_lines.find_one({"number": to}, NO_ID) or {}
    try:
        wamid, kind = await whatsapp.relay_to_coach(
            to, member.get("name") or "A member", _delivery_text(claimed),
            whatsapp.in_service_window(line.get("last_inbound_at")))
    except whatsapp.SendError as e:
        await db.coach_messages.update_one({"id": claimed["id"]},
                                           {"$set": {"status": "failed", "error": str(e)[:200]}})
        claimed["status"] = "failed"
        return claimed

    await db.coach_messages.update_one({"id": claimed["id"]},
                                       {"$set": {"status": "sent", "wamid": wamid, "kind": kind},
                                        "$unset": {"error": ""}})
    await audit(claimed["member_id"], member.get("role", "member"), "coach_chat_sent",
                claimed["id"], {"kind": kind})
    claimed["status"] = "sent"
    return claimed


async def _deliver_queued(member_id: str | None = None) -> None:
    """Send everything waiting, oldest first, once the relay is live."""
    if not _chat_live():
        return
    q = {"from": "member", "status": "queued"}
    if member_id:
        q["member_id"] = member_id
    for m in await db.coach_messages.find(q, NO_ID).sort("created_at", 1).to_list(500):
        await _deliver(m)


@api.get("/member/coach-chat")
async def coach_chat(u: dict = Depends(current_user)):
    # Opening the chat is also a delivery attempt for anything still waiting.
    await _deliver_queued(u["id"])
    msgs = await db.coach_messages.find({"member_id": u["id"]}, NO_ID) \
        .sort("created_at", -1).to_list(200)
    msgs.reverse()
    return {"messages": [_chat_public(m) for m in msgs], "live": _chat_live(),
            "hours": "Coaches reply during staffed hours."}


@api.post("/member/coach-chat")
async def coach_chat_send(body: CoachChatIn, u: dict = Depends(current_user)):
    import uuid
    from datetime import timedelta
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Message cannot be empty")

    since = (datetime.now(timezone.utc) - timedelta(minutes=COACH_CHAT_BURST_MINUTES)).isoformat()
    recent = await db.coach_messages.count_documents(
        {"member_id": u["id"], "from": "member", "created_at": {"$gte": since}})
    if recent >= COACH_CHAT_BURST:
        raise HTTPException(429, "That's a lot of messages at once. Give your coach a moment to reply.")

    # Same red-flag scan as check-ins: a disclosure should reach a coach's
    # dashboard as an alert, not only a phone that might be in a pocket.
    risk = _scan_safety(text)
    if risk:
        await _create_ai_alert(u, risk[0], risk[1], text[:280], "coach_chat")

    msg = {"id": "cc_" + uuid.uuid4().hex[:12], "member_id": u["id"], "from": "member",
           "text": text, "status": "queued", "created_at": now_iso(), "wamid": None}
    await db.coach_messages.insert_one(dict(msg))

    # Anything older from this member goes first, so the coach reads them in order.
    await _deliver_queued(u["id"])
    msg = await db.coach_messages.find_one({"id": msg["id"]}, NO_ID) or msg
    out = {"message": _chat_public(msg)}
    if msg["status"] == "failed":
        out["error"] = "Not delivered. Tap the message to try again."
    return out


@api.post("/member/coach-chat/{mid}/retry")
async def coach_chat_retry(mid: str, u: dict = Depends(current_user)):
    m = await db.coach_messages.find_one({"id": mid, "member_id": u["id"], "from": "member"}, NO_ID)
    if not m:
        raise HTTPException(404, "Message not found")
    if m.get("status") != "failed":
        return {"message": _chat_public(m)}
    if not _chat_live():
        # Back in the queue: it goes out with everything else once the relay is on.
        await db.coach_messages.update_one({"id": mid}, {"$set": {"status": "queued"}})
        m["status"] = "queued"
        return {"message": _chat_public(m)}
    m = await _deliver(m)
    out = {"message": _chat_public(m)}
    if m["status"] == "failed":
        out["error"] = "Still not delivered. Try again shortly."
    return out


@app.get("/webhook/whatsapp", include_in_schema=False)
async def whatsapp_webhook_verify(request: Request):
    """Meta's one-time subscription handshake."""
    from fastapi.responses import PlainTextResponse
    q = request.query_params
    return PlainTextResponse(whatsapp.verify_webhook(
        q.get("hub.mode"), q.get("hub.verify_token"), q.get("hub.challenge")))


# Delivery receipts only ever move forward: a late "delivered" must not
# overwrite a "read" that arrived first.
_STATUS_RANK = {"sending": 0, "sent": 1, "delivered": 2, "read": 3}


@app.post("/webhook/whatsapp", include_in_schema=False)
async def whatsapp_webhook(request: Request):
    """Coach replies and delivery receipts from Meta."""
    import uuid
    raw = await request.body()
    if not whatsapp.verify_signature(raw, request.headers.get("X-Hub-Signature-256")):
        # Recorded because a wrong WHATSAPP_APP_SECRET drops every coach reply
        # here, before anything else could notice them.
        await _whatsapp_trail({"signature_header": bool(request.headers.get("X-Hub-Signature-256")),
                               "bytes": len(raw)}, "rejected_bad_signature")
        raise HTTPException(403, "Bad signature")
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Not JSON")
    parsed = whatsapp.parse_webhook(payload)
    coach = _coach_line()
    if parsed["statuses"] and not parsed["messages"]:
        await _whatsapp_trail({"statuses": sorted({s["status"] or "?" for s in parsed["statuses"]})},
                              "delivery_receipts")
    elif not parsed["statuses"] and not parsed["messages"]:
        fields = sorted({c.get("field") or "?" for e in (payload or {}).get("entry", []) or []
                         for c in e.get("changes", []) or []})
        await _whatsapp_trail({"fields": fields}, "no_messages_in_payload")

    for st in parsed["statuses"]:
        if not st["id"]:
            continue
        m = await db.coach_messages.find_one({"wamid": st["id"]}, NO_ID)
        if not m:
            continue
        new = st["status"]
        if new == "failed":
            if m.get("status") in ("sending", "sent"):
                await db.coach_messages.update_one({"wamid": st["id"]}, {"$set": {"status": "failed"}})
        elif _STATUS_RANK.get(new, -1) > _STATUS_RANK.get(m.get("status"), -1):
            await db.coach_messages.update_one({"wamid": st["id"]}, {"$set": {"status": new}})

    for msg in parsed["messages"]:
        sender = whatsapp.sender_of(msg)
        trail = {"sender": whatsapp.masked(sender), "type": msg["type"],
                 "has_context": bool(msg["context_id"]),
                 "sender_field": "from" if sender and sender == msg["from"] else
                                 "wa_id" if sender else "none"}
        # Only the coach line is relayed. Anyone else who finds the business
        # number gets nothing forwarded into a member's chat.
        if not coach or not msg["id"] or sender != coach:
            logger.info("whatsapp inbound from a number that is not the coach line (%s)",
                        whatsapp.masked(sender))
            await _whatsapp_trail(trail, "not_coach_line")
            continue
        # Meta retries webhooks, so the same reply can arrive twice.
        if await db.coach_messages.find_one({"wamid": msg["id"]}):
            await _whatsapp_trail(trail, "duplicate")
            continue

        now = now_iso()
        # Any message from the coach reopens the 24-hour window.
        await db.whatsapp_lines.update_one({"number": coach}, {"$set": {"last_inbound_at": now}},
                                           upsert=True)

        original = None
        if msg["context_id"]:
            original = await db.coach_messages.find_one({"wamid": msg["context_id"]}, NO_ID)
        routed_to_only_waiting = False
        if not original:
            # A plain reply - easy to send on a phone by not quite swiping, or by
            # answering the tip itself. When exactly one member is waiting for
            # an answer there is nobody else it could be for. With two or more,
            # guessing could hand one member's conversation to another, so the
            # coach is asked instead, with the names of who is waiting.
            waiting = await _members_awaiting_reply()
            if len(waiting) == 1:
                original = waiting[0]
                routed_to_only_waiting = True
            else:
                await _whatsapp_trail(trail, "reply_not_linked_several_waiting" if waiting
                                      else "reply_not_linked_to_a_message")
                names = [await _member_first_name(m["member_id"]) for m in waiting]
                try:
                    await whatsapp.send_text(coach, whatsapp.which_member(names))
                except whatsapp.SendError:
                    pass
                continue
        if msg["type"] != "text" or not msg["text"].strip():
            await _whatsapp_trail(trail, "not_text")
            try:
                await whatsapp.send_text(coach, whatsapp.TEXT_ONLY)
            except whatsapp.SendError:
                pass
            continue

        await db.coach_messages.insert_one({
            "id": "cc_" + uuid.uuid4().hex[:12], "member_id": original["member_id"],
            "from": "coach", "text": msg["text"][:4096], "status": "received",
            "created_at": now, "wamid": msg["id"]})
        if routed_to_only_waiting:
            await _whatsapp_trail(trail, "relayed_to_only_waiting_member")
            # Tell the coach where it went, so a wrong assumption is seen at once.
            try:
                await whatsapp.send_text(coach, whatsapp.sent_to(
                    await _member_first_name(original["member_id"])))
            except whatsapp.SendError:
                pass
        else:
            await _whatsapp_trail(trail, "relayed_to_member")
    return {"ok": True}


# A member is waiting when their most recent chat message is theirs, reached the
# coach's phone, and is recent enough that a reply now is plausibly about it.
AWAITING_REPLY_HOURS = 24
_REACHED_COACH = ("sent", "delivered", "read")


def members_awaiting_reply(messages: list[dict], now: datetime | None = None) -> list[dict]:
    """From chat messages (any order), each waiting member's latest message, newest first.

    Pure so the rule can be tested without a database: a member whose last
    message the coach already answered, or which never reached the coach, or
    which is older than AWAITING_REPLY_HOURS, is not waiting.
    """
    from datetime import timedelta
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(hours=AWAITING_REPLY_HOURS)
    latest: dict[str, dict] = {}
    for m in messages:
        mid = m.get("member_id")
        if mid and (mid not in latest or (m.get("created_at") or "") > (latest[mid].get("created_at") or "")):
            latest[mid] = m
    waiting = []
    for m in latest.values():
        try:
            when = datetime.fromisoformat(m["created_at"])
        except (KeyError, TypeError, ValueError):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if m.get("from") == "member" and m.get("status") in _REACHED_COACH and when >= since:
            waiting.append(m)
    return sorted(waiting, key=lambda m: m["created_at"], reverse=True)


async def _members_awaiting_reply() -> list[dict]:
    from datetime import timedelta
    since = (datetime.now(timezone.utc) - timedelta(hours=AWAITING_REPLY_HOURS)).isoformat()
    recent = await db.coach_messages.find({"created_at": {"$gte": since}}, NO_ID).to_list(2000)
    return members_awaiting_reply(recent)


async def _member_first_name(member_id: str) -> str:
    u = await db.users.find_one({"id": member_id}, {"_id": 0, "name": 1}) or {}
    return ((u.get("name") or "").strip().split(" ") or ["A member"])[0] or "A member"


WHATSAPP_TRAIL_KEEP = 50


async def _whatsapp_trail(trail: dict, outcome: str) -> None:
    """What happened to one inbound WhatsApp message, for /admin/whatsapp/inbound.

    Never the text or a full number: enough to see why a coach reply did not
    reach the app without anyone searching server logs.
    """
    await db.whatsapp_inbound.insert_one({**trail, "outcome": outcome, "at": now_iso()})
    old = await db.whatsapp_inbound.find({}, {"_id": 1}).sort("at", -1) \
        .skip(WHATSAPP_TRAIL_KEEP).to_list(500)
    if old:
        await db.whatsapp_inbound.delete_many({"_id": {"$in": [d["_id"] for d in old]}})


def _waba_id(waba: str) -> str:
    if not re.fullmatch(r"\d{5,20}", waba or ""):
        raise HTTPException(400, "waba must be the WhatsApp Business Account ID (digits)")
    return waba


@api.get("/admin/whatsapp/inbound")
async def admin_whatsapp_inbound(waba: str | None = None,
                                 u: dict = Depends(require_roles("admin"))):
    """Recent inbound WhatsApp messages and what became of each.

    With ?waba=<WhatsApp Business Account ID>, also asks Meta which apps that
    account sends its messages to - the dashboard's webhook test passes even
    when this app is not one of them, and then no coach reply ever arrives.
    """
    out = {"coach_line": whatsapp.masked(_coach_line()),
           "events": await db.whatsapp_inbound.find({}, NO_ID).sort("at", -1).to_list(30)}
    if waba:
        status, body = await whatsapp.subscribed_apps(_waba_id(waba))
        out["subscribed_apps"] = {"http_status": status, "response": body}
    return out


@api.post("/admin/whatsapp/subscribe")
async def admin_whatsapp_subscribe(waba: str, u: dict = Depends(require_roles("admin"))):
    """Subscribe this app to a WhatsApp Business Account's messages."""
    status, body = await whatsapp.subscribe_app(_waba_id(waba))
    await audit(u["id"], u["role"], "whatsapp_subscribe_app", waba, {"http_status": status})
    return {"http_status": status, "response": body}


# ============================ A member's own programs ============================
# The club's sheets cover what the club runs. This is for everything else: the
# machine someone likes, an accessory lift, a push day of their own. Stored as
# ordinary sessions with an owner, so the training screen needs no special case.
CUSTOM_MAX_PROGRAMS = 20
CUSTOM_MAX_PODS = 12


class CustomPodIn(BaseModel):
    exercise_id: str = Field(min_length=1, max_length=64)
    exercise_name: str = Field(min_length=1, max_length=80)
    sets: int = Field(default=3, ge=1, le=10)
    reps: str = Field(default="10", max_length=24)
    notes: str | None = Field(default=None, max_length=300)


class CustomProgramIn(BaseModel):
    id: str | None = None                       # absent = a new program
    title: str = Field(min_length=1, max_length=60)
    pods: list[CustomPodIn] = Field(min_length=1, max_length=CUSTOM_MAX_PODS)


class MemberExerciseIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    cues: str | None = Field(default=None, max_length=300)


# The library detail, for the picker and the exercise sheet. Everything the
# machine library records about an exercise beyond its name.
EXERCISE_FIELDS = {
    "_id": 0, "id": 1, "name": 1, "category": 1, "cues": 1,
    "machine_id": 1, "machine_name": 1, "load_convention": 1,
    "muscles": 1, "level": 1, "default_sets": 1, "default_reps": 1,
    "rest_sec": 1, "setup": 1, "perform": 1, "avoid": 1, "per_side": 1,
}

# An exercise that depends on an attachment, or on the manufacturer permitting
# one-armed use, is not offered until a coach has confirmed it on the floor.
AVAILABLE_EXERCISE = {"$or": [{"needs_check": None}, {"verified": True}]}

# A pod that pairs two movements - "Bicycle Abs + Russian Twists", "Sled Push &
# Pull", anything marked a superset. Right on a board, where the member does
# both and logs one set of numbers; useless in a picker, where it offers two
# exercises in one choice and neither on its own.
_PAIRED = re.compile(r"\s[+&]\s|\(superset\)|\bsuperset\b", re.I)

# A slot on a sheet rather than a movement anybody can log.
_PLACEHOLDER = {"core", "core finisher", "finisher", "warm up", "warm-up", "cooldown"}


# Two names for one exercise on this floor. Left is folded into right, and the
# richer entry then wins in _pickable, so the member gets the one that can
# actually tell them how to do it.
#
# Keys are already canonical form: lowercase, punctuation stripped, plurals
# trimmed. Anything not listed here stays a separate exercise - a barbell bench
# press and a Smith bench press are different lifts, not a naming accident.
_SAME_EXERCISE_NAMES = [
    ("Lat Pulldown", "Overhand lat pulldown"),       # the one pulldown station
    ("Leg Press", "Seated leg press"),               # the one leg press, a Nautilus
    ("Face Pull", "Cable face pull"),                # done on the cable trainer
    ("Bench Press", "Barbell Bench Press"),
    ("Bent-over Row", "Bent Over Barbell Row"),
    ("Overhead Press", "Standing Overhead Barbell Press"),
    ("Deadlift", "Conventional Deadlift"),
    ("Thrusters", "Dumbbell Thrusters"),
]


def _normalise(name: str) -> str:
    """Lowercase, punctuation out, plurals trimmed. No aliases."""
    key = re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower())
    key = re.sub(r"\s+", " ", key).strip()
    # Crude singularisation, enough for "Squats" vs "Squat". Deliberately not a
    # library: it only ever has to fold this gym's own exercise names. "press"
    # ends in a double s and is left alone, which is why the table above is
    # written as names and normalised here rather than typed out pre-computed.
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
                    for w in key.split())


_SAME_EXERCISE = {_normalise(a): _normalise(b) for a, b in _SAME_EXERCISE_NAMES}


def _canonical(name: str) -> str:
    """A key that treats one movement spelled two ways as one movement.

    The boards carry the same lift once per program, so the library holds
    "Back Squat" three times and "Bulgarian Split Squat" beside "Bulgarian
    Split Squats". Offering a member six indistinguishable rows is worse than
    offering one, and which row they pick decides where their history lands.
    """
    return _SAME_EXERCISE.get(_normalise(name), _normalise(name))


def _pickable(rows: list[dict]) -> list[dict]:
    """One row per movement, each one something a member can actually choose."""
    best: dict[str, dict] = {}
    for e in rows:
        name = (e.get("name") or "").strip()
        if not name or _PAIRED.search(name) or _canonical(name) in _PLACEHOLDER:
            continue
        key = _canonical(name)
        current = best.get(key)
        # Prefer the row that can tell a member what the exercise is: the
        # machine library and the movement list carry setup and coaching notes,
        # a bare board pod carries "See coaching notes."
        if current is None or (bool(e.get("setup")) and not current.get("setup")):
            best[key] = e
    return list(best.values())


@api.get("/member/exercises")
async def member_exercises(u: dict = Depends(current_user)):
    """The exercise library a member picks from when building a program.

    Three things in one list: the club's own program exercises, the floor's
    machine library, and anything a member has added. They share one library on
    purpose, so a lift logged in someone's own program shares its history with
    the same lift on a board.

    What the boards need and what a picker needs differ, though, so this is
    filtered to things a member can actually choose: one row per movement, no
    superset pods offering two exercises in one tap, and no "Core Finisher"
    placeholders. The rows themselves are untouched - the boards are built from
    them.

    Exercises still waiting on an equipment check are left out. The machine
    library flags those that need a particular attachment, or the
    manufacturer's permission for one-armed use, and they stay hidden until a
    coach confirms the machine rather than appearing and failing on the floor.
    """
    rows = _pickable(await db.exercises.find(AVAILABLE_EXERCISE, EXERCISE_FIELDS).to_list(2000))
    rows.sort(key=lambda e: (e.get("name") or "").lower())

    # Grouped by machine as well as flat, so the picker can offer "show me what
    # this machine does" instead of one list of several hundred names.
    machines = await db.machines.find({}, NO_ID).to_list(100)
    machines.sort(key=lambda m: m["id"])
    by_machine = {}
    for r in rows:
        if r.get("machine_id"):
            by_machine.setdefault(r["machine_id"], []).append(r["id"])
    for m in machines:
        m["exercise_ids"] = by_machine.get(m["id"], [])

    return {"exercises": rows, "machines": machines}


@api.get("/coach/machines")
async def coach_machines(u: dict = Depends(require_roles("coach", "admin"))):
    """Every machine and every exercise on it, including the unconfirmed ones.

    A coach sees what a member cannot yet: the exercises still waiting on an
    attachment or on the manufacturer's word about one-armed use, and exactly
    what needs checking on each.
    """
    machines = await db.machines.find({}, NO_ID).to_list(100)
    machines.sort(key=lambda m: m["id"])
    rows = await db.exercises.find(
        {"machine_id": {"$ne": None}},
        {**EXERCISE_FIELDS, "needs_check": 1, "verified": 1}).to_list(1000)
    by_machine = {}
    for r in rows:
        by_machine.setdefault(r["machine_id"], []).append(r)
    for m in machines:
        items = by_machine.get(m["id"], [])
        items.sort(key=lambda e: (e.get("name") or "").lower())
        m["exercises"] = items
        m["awaiting_check"] = sum(1 for e in items if e.get("needs_check") and not e.get("verified"))
    return {"machines": machines}


class VerifyExerciseIn(BaseModel):
    verified: bool


class MachinePhotoIn(BaseModel):
    photo_url: str


@api.post("/coach/machines/{machine_id}/photo")
async def set_machine_photo(machine_id: str, body: MachinePhotoIn,
                            u: dict = Depends(require_roles("coach", "admin"))):
    """Put a photo on a machine, so members can recognise it on the floor."""
    if not media.valid_url(body.photo_url):
        raise HTTPException(400, "That image link is not one of ours")
    m = await db.machines.find_one({"id": machine_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Machine not found")
    # The thumbnail is stored beside the original: the picker shows this on
    # every row it draws, and pulling a full-size phone photo for each would be
    # slow on the gym wifi.
    await db.machines.update_one({"id": machine_id}, {"$set": {
        "photo": body.photo_url,
        "photo_thumb": media.thumb(body.photo_url, 600),
        "photo_by": u["id"], "photo_at": now_iso()}})
    await audit(u["id"], u["role"], "machine_photo_set", machine_id, {"name": m.get("name")})
    return {"ok": True, "id": machine_id, "photo": body.photo_url}


@api.delete("/coach/machines/{machine_id}/photo")
async def clear_machine_photo(machine_id: str,
                              u: dict = Depends(require_roles("coach", "admin"))):
    res = await db.machines.update_one(
        {"id": machine_id},
        {"$unset": {"photo": "", "photo_thumb": "", "photo_by": "", "photo_at": ""}})
    if not res.matched_count:
        raise HTTPException(404, "Machine not found")
    await audit(u["id"], u["role"], "machine_photo_cleared", machine_id)
    return {"ok": True}


@api.post("/coach/machines/exercise/{exercise_id}/verify")
async def verify_machine_exercise(exercise_id: str, body: VerifyExerciseIn,
                                  u: dict = Depends(require_roles("coach", "admin"))):
    """Confirm - or withdraw - an exercise that depended on an equipment check.

    Withdrawing matters as much as confirming: an attachment that has gone
    missing should take the exercises that need it out of the picker again,
    without anyone editing a file.
    """
    ex = await db.exercises.find_one({"id": exercise_id}, NO_ID)
    if not ex or not ex.get("machine_id"):
        raise HTTPException(404, "Exercise not found")
    await db.exercises.update_one({"id": exercise_id}, {"$set": {
        "verified": body.verified, "verified_by": u["id"], "verified_at": now_iso()}})
    await audit(u["id"], u["role"], "machine_exercise_verified", exercise_id,
                {"verified": body.verified, "name": ex.get("name")})
    return {"ok": True, "id": exercise_id, "verified": body.verified}


@api.post("/member/exercises")
async def add_member_exercise(body: MemberExerciseIn, u: dict = Depends(current_user)):
    """Add an exercise the library does not have yet.

    Matched on name first: a second "Leg Press" would split one member's
    history in two and show the coach two of everything.
    """
    import uuid
    name = " ".join(body.name.split())
    existing = await db.exercises.find_one(
        {"name": {"$regex": f"^{re.escape(name)}$", "$options": "i"}},
        {"_id": 0, "id": 1, "name": 1, "category": 1, "cues": 1})
    if existing:
        return {"exercise": existing, "created": False}

    ex = {"id": "ex_m_" + uuid.uuid4().hex[:8], "name": name, "category": "member",
          "cues": (body.cues or "").strip() or "Added by a member.",
          "video": None, "alternatives": [], "added_by": u["id"], "created_at": now_iso()}
    await db.exercises.insert_one(dict(ex))
    ex.pop("_id", None)
    await audit(u["id"], u["role"], "exercise_added", ex["id"], {"name": name})
    return {"exercise": {k: ex[k] for k in ("id", "name", "category", "cues")}, "created": True}


def _custom_summary(sess: dict) -> dict:
    return {"id": sess["id"], "title": sess["title"],
            "pods": len(sess.get("pods") or []),
            "exercises": [p["exercise_name"] for p in (sess.get("pods") or [])],
            "created_at": sess.get("created_at")}


@api.get("/member/programs/templates")
async def program_templates(u: dict = Depends(current_user)):
    """The club's sheets, as a starting point for a member's own program.

    Only pods logged as sets and reps come across: a Hybrid pod is counted in
    rounds and a core finisher in seconds, and the builder cannot represent
    either. A sheet with nothing else in it is left out rather than copied
    across as something it is not.
    """
    out = []
    for cls in class_types():
        for sid in (cls.get("sessions") or []):
            sess = await db.sessions.find_one({"id": sid}, NO_ID)
            if not sess:
                continue
            pods = [{"exercise_id": pod["exercise_id"], "exercise_name": pod["exercise_name"],
                     "sets": int(pod.get("sets") or 3), "reps": str(pod.get("reps") or "10")}
                    for pod in (sess.get("pods") or [])
                    if pod.get("track", "sets") == "sets" and not pod.get("finisher")]
            if not pods:
                continue
            block = (sess.get("block") or {}).get("label")
            out.append({"id": sid, "class": cls["title"],
                        "title": f"{block} · {sess['title']}" if block else sess["title"],
                        "focus": sess.get("focus"), "pods": pods})
    return {"templates": out}


@api.get("/member/programs/mine")
async def my_programs(u: dict = Depends(current_user)):
    rows = await db.sessions.find({"owner_id": u["id"]}, NO_ID).to_list(CUSTOM_MAX_PROGRAMS + 5)
    rows.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return {"programs": [_custom_summary(r) for r in rows], "max": CUSTOM_MAX_PROGRAMS}


@api.post("/member/programs/mine")
async def save_my_program(body: CustomProgramIn, u: dict = Depends(current_user)):
    """Create a program, or replace one the member already owns."""
    import uuid
    if body.id:
        existing = await db.sessions.find_one({"id": body.id, "owner_id": u["id"]}, NO_ID)
        if not existing:
            raise HTTPException(404, "Program not found")
        sid, created_at = body.id, existing.get("created_at") or now_iso()
    else:
        mine = await db.sessions.count_documents({"owner_id": u["id"]})
        if mine >= CUSTOM_MAX_PROGRAMS:
            raise HTTPException(400, f"You can keep {CUSTOM_MAX_PROGRAMS} programs. Delete one to add another.")
        sid, created_at = "sess_my_" + uuid.uuid4().hex[:10], now_iso()

    doc = {
        "id": sid, "owner_id": u["id"], "custom": True,
        "program_id": f"prog_my_{u['id']}",
        "title": body.title.strip(), "focus": "Your own program", "day": "flex",
        "instructions": ["Your program. Track your sets at each exercise."],
        "pods": [{"pod": i, "exercise_id": pod.exercise_id, "exercise_name": pod.exercise_name,
                  "track": "sets", "sets": pod.sets, "reps": pod.reps,
                  "notes": (pod.notes or "").strip() or None}
                 for i, pod in enumerate(body.pods, 1)],
        "created_at": created_at, "updated_at": now_iso(),
    }
    await db.sessions.replace_one({"id": sid}, doc, upsert=True)
    await audit(u["id"], u["role"], "custom_program_saved", sid, {"pods": len(doc["pods"])})
    return {"program": _custom_summary(doc)}


# ======================= The trainer's assistant =======================
# Staff only, deliberately. The member-facing chatbot is separate, later work;
# this is a drafting tool for a qualified trainer, like the suggested reply on a
# check-in. Everything below rejects a member outright.

ASSISTANT_MAX_TURNS = 60        # a thread is for a session of work, not forever


async def _pending_checks() -> set[str]:
    """Exercise ids still waiting on an equipment check, right now.

    The assistant should warn about a missing rope and stay quiet about one that
    turned up last week, so this is read from the floor rather than the file.
    """
    rows = await db.exercises.find(
        {"needs_check": {"$ne": None}, "verified": {"$ne": True}}, {"_id": 0, "id": 1}).to_list(500)
    return {r["id"] for r in rows}


class AssistantAskIn(BaseModel):
    message: str = Field(min_length=1, max_length=assistant.MAX_QUESTION)


@api.get("/coach/assistant")
async def assistant_thread(u: dict = Depends(require_roles("coach", "admin"))):
    """The conversation so far, and whether the assistant is switched on."""
    doc = await db.assistant_threads.find_one({"user_id": u["id"]}, NO_ID)
    return {"configured": ai.configured(),
            "messages": (doc or {}).get("messages", [])}


@api.post("/coach/assistant")
async def assistant_ask(body: AssistantAskIn,
                        u: dict = Depends(require_roles("coach", "admin"))):
    """Ask a question, with the thread so far for context."""
    doc = await db.assistant_threads.find_one({"user_id": u["id"]}, NO_ID)
    history = (doc or {}).get("messages", [])
    history = history + [{"role": "user", "content": body.message.strip(), "at": now_iso()}]

    reply = await assistant.ask(history, await _pending_checks())
    history = history + [{"role": "assistant", "content": reply, "at": now_iso()}]

    await db.assistant_threads.update_one(
        {"user_id": u["id"]},
        {"$set": {"messages": history[-ASSISTANT_MAX_TURNS:], "updated_at": now_iso()}},
        upsert=True)
    # The question and the answer are the coach's working notes, so the audit
    # trail records that the assistant was used, not what was said in it.
    await audit(u["id"], u["role"], "assistant_asked", None, {"chars": len(body.message)})
    return {"reply": reply, "messages": history[-ASSISTANT_MAX_TURNS:]}


@api.delete("/coach/assistant")
async def assistant_clear(u: dict = Depends(require_roles("coach", "admin"))):
    await db.assistant_threads.delete_one({"user_id": u["id"]})
    return {"ok": True}


class ProgramDraftIn(BaseModel):
    brief: str = Field(min_length=5, max_length=assistant.MAX_QUESTION)
    member_id: str | None = None        # only to name the member in the brief


@api.post("/coach/assistant/program")
async def assistant_program(body: ProgramDraftIn,
                            u: dict = Depends(require_roles("coach", "admin"))):
    """Draft a program, and check every exercise in it against the library.

    An exercise the app does not have cannot be logged: the member would open
    the session and find a row that does nothing. So an unmatched name is
    reported back rather than quietly saved or quietly dropped.
    """
    brief = body.brief.strip()

    if body.member_id:
        m = await db.users.find_one({"id": body.member_id}, NO_ID)
        if not m:
            raise HTTPException(404, "Member not found")
        bits = [f"This is for {m.get('name') or 'a member'}"]
        if m.get("role") == "youth_athlete":
            bits.append("who is a youth athlete, under 18")
        for k, label in (("goal", "their goal"), ("experience", "experience")):
            if m.get(k):
                bits.append(f"{label}: {m[k]}")
        brief = ", ".join(bits) + ".\n\n" + brief

    raw = await assistant.draft_program(brief, await _pending_checks())

    # Match on name, because that is what Claude was given. Case-insensitive, so
    # "Seated Leg Press" finds "Seated leg press".
    library = await db.exercises.find({}, {"_id": 0, "id": 1, "name": 1}).to_list(2000)
    by_name = {(e["name"] or "").lower(): e for e in library}
    try:
        draft = assistant.parse_program(raw, by_name, CUSTOM_MAX_PODS)
    except assistant.DraftError as e:
        logger.warning("assistant returned an unusable program draft: %s", e)
        raise HTTPException(502, str(e))

    await audit(u["id"], u["role"], "assistant_program_drafted", body.member_id,
                {"pods": len(draft["pods"]), "dropped": len(draft["dropped"])})
    # `dropped` is named rather than hidden: a coach should see what could not be
    # used, so they can tell whether the draft still does what they asked.
    return draft


class AssignProgramIn(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    pods: list[CustomPodIn] = Field(min_length=1, max_length=CUSTOM_MAX_PODS)
    note: str | None = Field(default=None, max_length=300)


@api.post("/coach/programs/for/{member_id}")
async def assign_program(member_id: str, body: AssignProgramIn,
                         u: dict = Depends(require_roles("coach", "admin"))):
    """Give a member a program their coach wrote.

    Stored exactly as a member's own program is - an ordinary session with their
    `owner_id` - so it trains, logs and reports through code that already works.
    It is recorded as written by a coach, because a member should be able to see
    the difference between their own plan and one they were given.
    """
    import uuid
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Member not found")
    if u["role"] == "coach" and m.get("coach_id") not in (None, u["id"]):
        raise HTTPException(403, "That member is not yours")

    mine = await db.sessions.count_documents({"owner_id": member_id})
    if mine >= CUSTOM_MAX_PROGRAMS:
        raise HTTPException(400, f"{m.get('name') or 'They'} already has {CUSTOM_MAX_PROGRAMS} programs.")

    sid = "sess_my_" + uuid.uuid4().hex[:10]
    doc = {
        "id": sid, "owner_id": member_id, "custom": True,
        "program_id": f"prog_my_{member_id}",
        "title": body.title.strip(), "focus": "From your coach", "day": "flex",
        "written_by": u["id"], "written_by_name": u.get("name"),
        "instructions": [(body.note or "").strip() or "Written for you by your coach."],
        "pods": [{"pod": i, "exercise_id": pod.exercise_id, "exercise_name": pod.exercise_name,
                  "track": "sets", "sets": pod.sets, "reps": pod.reps,
                  "notes": (pod.notes or "").strip() or None}
                 for i, pod in enumerate(body.pods, 1)],
        "created_at": now_iso(), "updated_at": now_iso(),
    }
    await db.sessions.insert_one(dict(doc))
    await audit(u["id"], u["role"], "program_assigned", sid,
                {"member_id": member_id, "pods": len(doc["pods"])})
    return {"program": _custom_summary(doc)}


@api.delete("/member/programs/mine/{program_id}")
async def delete_my_program(program_id: str, u: dict = Depends(current_user)):
    """The program goes; what was logged against it stays.

    A member's training history is theirs, and deleting a plan is not the same
    as saying the sessions never happened.
    """
    res = await db.sessions.delete_one({"id": program_id, "owner_id": u["id"]})
    if not res.deleted_count:
        raise HTTPException(404, "Program not found")
    await audit(u["id"], u["role"], "custom_program_deleted", program_id)
    return {"ok": True}


# ============================ Youth Program ============================
@api.get("/member/youth")
async def youth_week(u: dict = Depends(current_user)):
    """The week as the coach wrote it, with this week's sessions ticked off.

    Rest days are part of the plan, so all seven come back; the app should not
    have to know which days those are.
    """
    from datetime import timedelta as _td
    program, logs, current_week = await _program_state(u)
    week_start = clock.today() - _td(days=clock.weekday())
    done = {l["session_id"] for l in logs
            if (l.get("date") or "")[:10] >= week_start.strftime("%Y-%m-%d")}

    week = []
    for day in youth_week_plan():
        week.append({**day, "done": day["session_id"] in done if day["session_id"] else False,
                     "today": day["day"] == DAYS[clock.weekday()]})
    sessions_planned = sum(1 for d in week if not d["rest"])
    return {"program_name": "Youth Program", "focus": "SPEED · POWER · CONFIDENCE",
            "week": week, "current_week": current_week,
            "sessions_done": sum(1 for d in week if d["done"]),
            "sessions_planned": sessions_planned,
            "is_youth": u.get("role") == "youth_athlete"}


# ============================ 12-Week Program journey ============================
@api.get("/member/twelve-week")
async def twelve_week(u: dict = Depends(current_user)):
    enrolled = bool(u.get("twelve_week_enrolled"))
    program = await db.programs.find_one({"id": u.get("program_id", "prog_8wk")}, NO_ID)
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(500)
    weeks_logged = sorted({l["week"] for l in logs})
    raw_cw = max(weeks_logged) if weeks_logged else 0
    current_week = min(12, max(1, raw_cw)) if enrolled else 0
    assess = await db.assessments.find({"member_id": u["id"]}, NO_ID).to_list(50)
    has_w1 = any(a.get("week") == 1 or a.get("phase") == "week1" for a in assess)
    has_w12 = any(a.get("week") == 12 or a.get("phase") == "week12" for a in assess)

    # Banner data (per PDF): current phase, today's session, check-in due
    phase = "FOUNDATION" if current_week <= 4 else ("BUILD" if current_week <= 8 else "PEAK")
    today_title = None
    if program:
        sched_entry, _day = _today_session(program)
        s = await db.sessions.find_one({"id": sched_entry["session_id"]}, NO_ID)
        today_title = s["title"] if s else None
    ci = await db.checkins.find_one({"member_id": u["id"], "week": current_week}, NO_ID)
    checkin_due = enrolled and ci is None

    def stage(key, title, status, detail, cta=None, route=None):
        return {"key": key, "title": title, "status": status, "detail": detail, "cta": cta, "route": route}

    if not enrolled:
        stages = []
    else:
        stages = [
            stage("consult_design", "Consult / Program Design",
                  "complete" if program else "current",
                  f"Goals & screening captured; your plan: {program['name']}." if program
                  else "Your coach is capturing goals and building your plan."),
            stage("testing", "Testing", "complete", "Baseline assessments recorded before Week 1."),
            stage("week_current", f"Week {current_week}", "current", "In progress this week.",
                  cta="Log training", route="/(member)/strength"),
        ]
        if current_week < 12:
            stages.append(stage("week_next", f"Week {current_week + 1}", "upcoming", "Coming up next."))
        stages.append(stage("final_test", "Final Test",
                            "complete" if has_w12 else "upcoming",
                            "Retest everything to measure your gains."))
        stages.append(stage("final_report", "Final Report",
                            "complete" if has_w12 else "upcoming",
                            "Your full 12-week progress report." if not has_w12 else "View your report!",
                            cta="View report" if has_w12 else None, route="/report" if has_w12 else None))

    done = sum(1 for s in stages if s["status"] == "complete")
    pct = round(current_week / 12 * 100) if enrolled else 0

    # This week's training sessions (2 strength, 2 running, 2 endurance)
    week_sessions = []
    if enrolled and program:
        for entry in program.get("schedule", []):
            s = await db.sessions.find_one({"id": entry["session_id"]}, NO_ID)
            if not s:
                continue
            logged = any(l["session_id"] == s["id"] and l["week"] == current_week for l in logs)
            week_sessions.append({"session_id": s["id"], "title": s["title"],
                                  "focus": s.get("focus"), "day": entry["day"],
                                  "category": s.get("category", "strength"),
                                  "logged": logged})
    return {"enrolled": enrolled, "current_week": current_week, "total_weeks": 12,
            "phase": phase, "today_session": today_title, "checkin_due": checkin_due,
            "stages": stages, "stages_done": done, "stages_total": len(stages),
            "week_sessions": week_sessions,
            "progress_pct": pct, "program": program["name"] if program else None}


@api.post("/member/twelve-week/enroll")
async def twelve_week_enroll(u: dict = Depends(current_user)):
    await db.users.update_one({"id": u["id"]},
                              {"$set": {"twelve_week_enrolled": True, "program_id": "prog_12wk"}})
    await audit(u["id"], u["role"], "twelve_week_enrolled", u["id"])
    return {"ok": True}


class WeeklyRecoveryIn(BaseModel):
    sleep_hours: float | None = None
    energy: int | None = None
    soreness: int | None = None
    stress: int | None = None
    mood: int | None = None
    activities: list[str] = []
    notes: str | None = None


async def _tw_current_week(u: dict) -> int:
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(500)
    weeks = sorted({l["week"] for l in logs})
    raw = max(weeks) if weeks else 1
    return min(12, max(1, raw))


@api.get("/member/twelve-week/recovery")
async def tw_recovery_get(u: dict = Depends(current_user)):
    week = await _tw_current_week(u)
    doc = await db.recovery_weekly.find_one({"member_id": u["id"], "week": week}, NO_ID)
    history = await db.recovery_weekly.find({"member_id": u["id"]}, NO_ID).sort("week", 1).to_list(20)
    trend = [{"week": d["week"], "readiness": compute_readiness(d)} for d in history]
    metrics = {k: (doc.get(k) if doc else None) for k in READINESS_KEYS}
    return {"week": week, "logged": doc is not None, "activities_catalog": RECOVERY_ACTIVITIES,
            "metrics": metrics, "readiness": compute_readiness(doc) if doc else None,
            "band": readiness_band(compute_readiness(doc)) if doc else "—",
            "activities": (doc.get("activities") if doc else []) or [],
            "notes": (doc.get("notes") if doc else "") or "", "trend": trend}


@api.post("/member/twelve-week/recovery")
async def tw_recovery_log(body: WeeklyRecoveryIn, u: dict = Depends(current_user)):
    week = await _tw_current_week(u)
    doc = {"member_id": u["id"], "week": week, "sleep_hours": body.sleep_hours,
           "energy": body.energy, "soreness": body.soreness, "stress": body.stress,
           "mood": body.mood, "activities": body.activities or [],
           "notes": (body.notes or "").strip(), "updated_at": now_iso()}
    await db.recovery_weekly.replace_one({"member_id": u["id"], "week": week}, doc, upsert=True)
    return {"ok": True, "week": week, "readiness": compute_readiness(doc)}


# ============================ AI assistant ============================
class AssistantIn(BaseModel):
    text: str


async def _member_context(u: dict) -> str:
    prof = u.get("profile") or {}
    first = (u.get("name") or "there").split(" ")[0]
    is_youth = u.get("role") == "youth_athlete"
    parts = [f"You are speaking with {first}, a {'YOUTH athlete (child/teen)' if is_youth else 'member'}."]
    # age
    dob = u.get("dob") or prof.get("dob")
    if dob:
        try:
            from datetime import date
            y, m, d = [int(x) for x in str(dob)[:10].split("-")]
            today = clock.today()
            age = today.year - y - ((today.month, today.day) < (m, d))
            parts.append(f"Age approximately {age}.")
        except Exception:
            pass
    if prof.get("goals"):
        parts.append(f"Goals: {', '.join(prof['goals'])}.")
    parts.append("They ARE enrolled in the 12-Week Program." if u.get("twelve_week_enrolled")
                 else "They are NOT enrolled in the 12-Week Program.")
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(300)
    if logs:
        parts.append(f"Training: around week {max(l['week'] for l in logs)}, {len(logs)} sessions logged.")
    # ---- Attendance / follow-up signals ----
    program = await db.programs.find_one({"id": u.get("program_id", "prog_8wk")}, NO_ID)
    weekly_target = len(program.get("schedule", [])) if program else 0
    if logs:
        cur_week = max(l["week"] for l in logs)
        done_this_week = len({l["day"] for l in logs if l["week"] == cur_week})
        if weekly_target:
            missed = max(0, weekly_target - done_this_week)
            parts.append(f"This week (week {cur_week}) they have logged {done_this_week} of "
                         f"{weekly_target} planned sessions" + (f" — {missed} still missed/outstanding." if missed else " — fully on track."))
        # days since last session
        try:
            from datetime import datetime as _dt, timezone as _tz
            last_date = max(l.get("date", "") for l in logs)
            days_since = (_dt.now(_tz.utc) - _dt.fromisoformat(last_date)).days
            parts.append(f"Last logged session was about {days_since} day(s) ago.")
            if days_since >= 4:
                parts.append("They have been INACTIVE for several days — gently follow up on what got in the way.")
        except Exception:
            pass
    else:
        parts.append("They have NOT logged any training yet — encourage them to start and check what support they need.")
    # HYROX progress
    hlogs = await db.hyrox_logs.find({"member_id": u["id"]}, NO_ID).to_list(100)
    if hlogs:
        parts.append(f"HYROX: {len(set(l['week'] for l in hlogs))} weeks logged (latest week {max(l['week'] for l in hlogs)}).")
    # recovery readiness
    rec = await db.recovery_daily.find({"member_id": u["id"]}, NO_ID).sort("date", -1).to_list(1)
    if rec:
        r = compute_readiness(rec[0])
        if r is not None:
            parts.append(f"Latest recovery readiness: {r}/100.")
    # nutrition plan targets
    plan = u.get("nutrition_plan")
    if plan:
        mac = plan.get("macros") or {}
        parts.append(f"Nutrition plan: {plan.get('plan_name')} at {plan.get('calorie')} kcal "
                     f"(protein {mac.get('protein_g')}g, carbs {mac.get('carbs_g')}g, fats {mac.get('fat_g')}g).")
    ci = await db.checkins.find({"member_id": u["id"]}, NO_ID).sort("week", -1).to_list(1)
    if ci:
        c = ci[0]
        parts.append(f"Latest check-in (week {c['week']}): training {c.get('training_pct')}%, "
                     f"energy {c.get('energy')}/5, sleep {c.get('sleep')}/5, stress {c.get('stress')}/5.")
    return " ".join(parts)


_SAFETY_RULES = [
    ("emergency", "self-harm / suicide risk", [
        "kill myself", "suicidal", "suicide", "end my life", "want to die", "don't want to live",
        "hurt myself", "harm myself", "self harm", "self-harm", "cut myself", "overdose",
        "hurt someone", "kill him", "kill her"]),
    ("emergency", "medical emergency", [
        "chest pain", "can't breathe", "cant breathe", "cannot breathe", "collapsed", "passed out",
        "fainted", "severe bleeding", "stroke", "anaphyla"]),
    ("urgent", "eating-disorder warning signs", [
        "starving myself", "not eating", "stopped eating", "make myself sick", "throw up after",
        "vomit after", "purge", "purging", "laxative", "skip meals to lose", "hate my body"]),
    ("urgent", "acute injury / clinical", [
        "can't walk", "cant walk", "can't put weight", "heard a pop", "popped my", "gave way",
        "severe pain", "sharp pain", "swollen and", "dizzy and", "keeps giving way", "concussion"]),
    ("coach_review", "persistent low mood / wellbeing", [
        "so depressed", "really anxious all", "can't cope", "cant cope", "hopeless", "no motivation at all",
        "everything is falling apart", "breaking down"]),
]


def _scan_safety(text: str):
    """Return (severity, trigger) for the highest-priority red flag, else None."""
    t = (text or "").lower()
    order = {"emergency": 0, "urgent": 1, "coach_review": 2}
    best = None
    for severity, trigger, phrases in _SAFETY_RULES:
        for p in phrases:
            if p in t:
                if best is None or order[severity] < order[best[0]]:
                    best = (severity, trigger)
                break
    return best


async def _create_ai_alert(member: dict, severity: str, trigger: str, excerpt: str, source: str = "chat"):
    import uuid
    doc = {"id": "alrt_" + uuid.uuid4().hex[:10], "member_id": member["id"],
           "member_name": member.get("name") or "Member", "role": member.get("role"),
           "severity": severity, "trigger": trigger, "excerpt": (excerpt or "")[:300],
           "source": source, "status": "open", "created_at": now_iso()}
    await db.ai_alerts.insert_one(dict(doc))
    await audit(member["id"], member.get("role", "member"), "ai_alert", doc["id"],
                {"severity": severity, "trigger": trigger})
    return doc


# ============================ Parent / guardian email (on request) ============================
class ParentEmailIn(BaseModel):
    email: EmailStr | None = None


@api.post("/member/parent-email")
async def parent_email(body: ParentEmailIn, u: dict = Depends(current_user)):
    from email_service import send_email, EMAIL_FROM_NAME
    prof = u.get("profile") or {}
    to = None
    if body and body.email:
        to = str(body.email)
    if not to:
        to = ((u.get("guardian_info") or {}).get("email")
              or (prof.get("guardian") or {}).get("email")
              or (prof.get("emergency_contact") or {}).get("email"))
    if not to and u.get("guardian_id"):
        g = await db.users.find_one({"id": u["guardian_id"]}, NO_ID)
        to = g.get("email") if g else None
    if not to:
        raise HTTPException(400, "No parent/guardian email on file. Enter one to send.")
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(300)
    week = max((l["week"] for l in logs), default=0)
    ci = await db.checkins.find({"member_id": u["id"]}, NO_ID).sort("week", -1).to_list(1)
    program = await db.programs.find_one({"id": u.get("program_id", "prog_8wk")}, NO_ID)
    name = u.get("name") or "Your athlete"
    from html import escape
    ci_line = ""
    if ci:
        c = ci[0]
        ci_line = (f'<p style="margin:0 0 8px;color:#9AA5B1;font-size:14px">Latest weekly check-in: '
                   f'training {escape(str(c.get("training_pct", "-")))}%, energy {escape(str(c.get("energy", "-")))}/5, '
                   f'sleep {escape(str(c.get("sleep", "-")))}/5.</p>')
    html = (
        f'<table role="presentation" width="100%" style="background:#080B0D"><tr><td align="center" style="padding:28px 16px">'
        f'<table role="presentation" width="100%" style="max-width:460px;background:#10151A;border:1px solid #1E293B;border-radius:14px">'
        f'<tr><td style="padding:28px;font-family:Arial,sans-serif;color:#E5E7EB">'
        f'<div style="font-weight:bold;font-size:22px;font-style:italic;color:#fff">HYPERFIT<span style="color:#22E4E4">360</span></div>'
        f'<div style="color:#22E4E4;letter-spacing:3px;font-size:11px;margin-top:2px">SELF. CARE. CLUB.</div>'
        f'<h1 style="font-size:19px;color:#fff;margin:22px 0 10px">{escape(name)}&rsquo;s progress update</h1>'
        f'<p style="margin:0 0 8px;color:#9AA5B1;font-size:14px">Program: {escape(program["name"] if program else "HYPERFIT360")}</p>'
        f'<p style="margin:0 0 8px;color:#9AA5B1;font-size:14px">Weeks of training logged: {week} of 12</p>'
        f'{ci_line}'
        f'<p style="margin:16px 0 0;color:#5B6672;font-size:12px">Shared at {escape(name.split(" ")[0])}&rsquo;s request via the {escape(EMAIL_FROM_NAME)} app. '
        f'{escape(EMAIL_FROM_NAME)} will never ask you for passwords or payment by email.</p>'
        f'</td></tr></table></td></tr></table>'
    )
    try:
        await send_email(to=to, subject=f"{name}'s HYPERFIT360 progress update", html=html)
    except Exception as e:
        logger.error(f"Parent email failed: {e}")
        raise HTTPException(502, "Couldn't send the email right now. Please try again in a moment.")
    await audit(u["id"], u["role"], "parent_email_sent", u["id"])
    masked = to[:2] + "***" + to[to.find("@"):] if "@" in to else "***"
    return {"ok": True, "sent_to": masked}


# ============================ Assessment reports (save · share · email) ============================
class SaveAssessmentIn(BaseModel):
    text: str
    title: str | None = None


class EmailAssessmentIn(BaseModel):
    text: str
    share_url: str | None = None
    email: EmailStr | None = None


def _resolve_guardian_email(u: dict, provided) -> str | None:
    prof = u.get("profile") or {}
    if provided:
        return str(provided)
    return ((u.get("guardian_info") or {}).get("email")
            or (prof.get("guardian") or {}).get("email")
            or (prof.get("emergency_contact") or {}).get("email"))


def _assessment_html(doc: dict) -> str:
    from html import escape
    body = escape(doc.get("body", "")).replace("\n", "<br/>")
    name = escape(doc.get("member_name", "Athlete"))
    when = escape(str(doc.get("created_at", ""))[:10])
    return (
        f'<!doctype html><html><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{name} — Progress Assessment</title></head>'
        f'<body style="margin:0;background:#080B0D;font-family:Arial,sans-serif;color:#E5E7EB">'
        f'<div style="max-width:560px;margin:0 auto;padding:28px 18px">'
        f'<div style="font-weight:bold;font-size:24px;font-style:italic;color:#fff">HYPERFIT<span style="color:#22E4E4">360</span></div>'
        f'<div style="color:#22E4E4;letter-spacing:3px;font-size:11px;margin-top:2px">SELF. CARE. CLUB.</div>'
        f'<h1 style="font-size:20px;color:#fff;margin:22px 0 4px">{name} &mdash; Progress Assessment</h1>'
        f'<div style="color:#5B6672;font-size:12px;margin-bottom:18px">{when} &bull; Youth Program</div>'
        f'<div style="background:#10151A;border:1px solid #1E293B;border-radius:14px;padding:22px;font-size:15px;line-height:1.6;color:#D1D5DB">{body}</div>'
        f'<p style="color:#5B6672;font-size:12px;margin-top:18px">Shared via the HYPERFIT360 app. '
        f'Nutrition targets are a starting guide pending coach and Accredited Practising Dietitian review.</p>'
        f'</div></body></html>'
    )


@api.get("/share/assessment/{token}")
async def public_assessment(token: str):
    from fastapi.responses import HTMLResponse
    doc = await db.assessment_reports.find_one({"token": token}, NO_ID)
    if not doc or share_link_expired(doc):
        return HTMLResponse(
            "<html><body style='background:#080B0D;color:#9AA5B1;font-family:sans-serif;"
            "display:flex;align-items:center;justify-content:center;height:100vh'>"
            "<p>This assessment link is no longer available.</p></body></html>", status_code=404)
    return HTMLResponse(_assessment_html(doc))


@api.post("/member/assessment/save")
async def save_assessment(body: SaveAssessmentIn, u: dict = Depends(current_user)):
    import uuid
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(400, "Nothing to save")
    token = new_share_token()
    doc = {"id": "ar_" + uuid.uuid4().hex[:10], "token": token, "member_id": u["id"],
           "member_name": u.get("name") or "Athlete", "title": (body.title or "Progress Assessment")[:120],
           "body": text[:6000], "created_at": now_iso()}
    await db.assessment_reports.insert_one(dict(doc))
    await audit(u["id"], u["role"], "assessment_saved", u["id"])
    return {"id": doc["id"], "token": token}


@api.get("/member/assessment/reports")
async def my_assessments(u: dict = Depends(current_user)):
    docs = await db.assessment_reports.find({"member_id": u["id"]}, NO_ID).sort("created_at", -1).to_list(50)
    return {"reports": docs}


@api.get("/coach/assessment/{member_id}")
async def coach_assessments(member_id: str, u: dict = Depends(require_roles("coach", "admin"))):
    docs = await db.assessment_reports.find({"member_id": member_id}, NO_ID).sort("created_at", -1).to_list(50)
    return {"reports": docs}


@api.post("/member/assessment/email")
async def email_assessment(body: EmailAssessmentIn, u: dict = Depends(current_user)):
    from email_service import send_email, EMAIL_FROM_NAME
    from html import escape
    to = _resolve_guardian_email(u, body.email)
    if not to:
        raise HTTPException(400, "No parent/guardian email on file. Enter one to send.")
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(400, "Nothing to send")
    name = u.get("name") or "Your athlete"
    link = ""
    if body.share_url:
        link = (f'<p style="margin:16px 0 0"><a href="{escape(body.share_url)}" '
                f'style="color:#22E4E4">View the full assessment online</a></p>')
    html = (
        f'<table role="presentation" width="100%" style="background:#080B0D"><tr><td align="center" style="padding:28px 16px">'
        f'<table role="presentation" width="100%" style="max-width:520px;background:#10151A;border:1px solid #1E293B;border-radius:14px">'
        f'<tr><td style="padding:28px;font-family:Arial,sans-serif;color:#E5E7EB">'
        f'<div style="font-weight:bold;font-size:22px;font-style:italic;color:#fff">HYPERFIT<span style="color:#22E4E4">360</span></div>'
        f'<div style="color:#22E4E4;letter-spacing:3px;font-size:11px;margin-top:2px">SELF. CARE. CLUB.</div>'
        f'<h1 style="font-size:19px;color:#fff;margin:22px 0 10px">{escape(name)}&rsquo;s progress assessment</h1>'
        f'<div style="color:#D1D5DB;font-size:14px;line-height:1.6;white-space:pre-wrap">{escape(text)}</div>'
        f'{link}'
        f'<p style="margin:16px 0 0;color:#5B6672;font-size:12px">Shared at {escape(name.split(" ")[0])}&rsquo;s request. '
        f'Nutrition and training targets are a starting guide pending review by the coach and an Accredited Practising Dietitian. '
        f'{escape(EMAIL_FROM_NAME)} will never ask you for passwords or payment by email.</p>'
        f'</td></tr></table></td></tr></table>'
    )
    try:
        await send_email(to=to, subject=f"{name}'s HYPERFIT360 progress assessment", html=html)
    except Exception as e:
        logger.error(f"Assessment email failed: {e}")
        raise HTTPException(502, "Couldn't send the email right now. Please try again in a moment.")
    await audit(u["id"], u["role"], "assessment_emailed", u["id"])
    masked = to[:2] + "***" + to[to.find("@"):] if "@" in to else "***"
    return {"ok": True, "sent_to": masked}


# ============================ Programs hub (per PDF) ============================
@api.get("/member/programs")
async def member_programs(u: dict = Depends(current_user)):
    program, logs, current_week = await _program_state(u)
    weeks = program["weeks"] if program else 5
    strength_pct = round(min(current_week, weeks) / weeks * 100) if weeks else 0

    hlogs = await db.hyrox_logs.find({"member_id": u["id"]}, NO_ID).to_list(100)
    hweeks = sorted({l["week"] for l in hlogs})
    hcur = min(12, (max(hweeks) + 1) if hweeks else 1)
    hyrox_pct = round(hcur / 12 * 100)

    enrolled = bool(u.get("twelve_week_enrolled"))
    tw_week = min(12, current_week)
    tw_pct = round(tw_week / 12 * 100) if enrolled else 0

    is_youth = u.get("role") == "youth_athlete"
    items = [
        {"key": "strength", "title": "Strength Lab", "sub": f"Week {current_week} of {weeks}",
         "pct": strength_pct, "icon": "barbell", "route": "/(member)/strength", "accent": "#60A5FA",
         "active": len(logs) > 0},
        {"key": "hyrox", "title": "HYROX", "sub": f"Week {hcur} of 12",
         "pct": hyrox_pct, "icon": "stopwatch", "route": "/hyrox", "accent": "#22E4E4",
         "active": len(hlogs) > 0},
        {"key": "pt", "title": "Personal Training", "sub": "1:1 coach-led program",
         "pct": 0, "icon": "person", "route": "/(member)/pt", "accent": "#34D399", "active": False},
        {"key": "twelve", "title": "Youth Program", "sub": (f"Week {tw_week} of 12" if enrolled else "Not enrolled yet"),
         "pct": tw_pct, "icon": "ribbon", "route": "/(member)/twelve-week", "accent": "#A78BFA",
         "active": enrolled},
    ]
    if is_youth:
        items.append({"key": "youth", "title": "Youth Athlete", "sub": "Youth Program",
                      "pct": tw_pct, "icon": "flash", "route": "/(member)/youth", "accent": "#38BDF8",
                      "active": True})
    active_count = sum(1 for i in items if i["active"])
    return {"programs": items, "active_count": active_count}


# ============================ Classes (pod/station tracked) ============================
async def _session_week_state(member_id: str, session_id: str):
    logs = await db.workout_logs.find({"member_id": member_id, "session_id": session_id}, NO_ID).to_list(200)
    weeks = sorted({l["week"] for l in logs})
    next_week = (max(weeks) + 1) if weeks else 1
    return len(weeks), next_week


async def _class_sessions(member_id: str, cls: dict) -> list[dict]:
    """Session rows for a class, with the member's week state. Empty for info-only."""
    out = []
    for sid in (cls.get("sessions") or []):
        s = await db.sessions.find_one({"id": sid}, NO_ID)
        if not s:
            continue
        logged_n, next_week = await _session_week_state(member_id, sid)
        # The club runs one calendar: the strength block and the Hybrid classes
        # are in the same week together, whoever turned up last week.
        if sid in club_week_sessions():
            next_week = active_strength_week()
        # Left/right logging uses the same two-part split but is one exercise,
        # so it is not a two-machine pod.
        machines = sum(1 for p in s["pods"] if len(p.get("machines") or []) > 1 and not p.get("sides"))
        # A finisher is not a working pod, so "6 pods" matches the session sheet.
        working = sum(1 for p in s["pods"] if not p.get("finisher"))
        block = s.get("block") or {}
        out.append({"session_id": sid, "title": s["title"], "focus": s["focus"],
                    # Which of the club's blocks this sheet belongs to.
                    "block_label": block.get("label"),
                    "logo": s.get("logo"), "weeks": block.get("weeks"),
                    "format": s.get("format", "sets"),
                    "pod_label": "stations" if s.get("format") == "stations" else "pods",
                    "pods": working, "machine_pods": machines,
                    "logged_weeks": logged_n, "next_week": next_week})
    return out


@api.get("/member/classes")
async def member_classes(u: dict = Depends(current_user)):
    """Everything the Programs accordion needs in one call — the list is short, so
    sessions are embedded rather than making each expand fetch its own detail."""
    out = []
    for c in class_types():
        sessions = await _class_sessions(u["id"], c)
        out.append({"key": c["key"], "title": c["title"], "tag": c["tag"], "logo": c["logo"],
                    "accent": c["accent"], "icon": c["icon"], "blurb": c["blurb"],
                    "about": c.get("about"),
                    "route": c.get("route"), "info_only": c.get("info_only", False),
                    "sessions": sessions, "session_count": len(sessions),
                    "logged_total": sum(s["logged_weeks"] for s in sessions)})
    enrolled = bool(u.get("twelve_week_enrolled"))
    mine = await db.sessions.count_documents({"owner_id": u["id"]})
    pathways = [
        # A member's own programs sit with the coached pathways rather than with
        # the club's classes: it is a way of training, not a class on the wall.
        {"key": "mine", "title": "My Programs",
         "sub": (f"{mine} you built" if mine else "Build your own from any exercise"),
         "icon": "construct", "route": "/(member)/my-programs", "accent": "#F59E0B",
         "active": mine > 0},
        {"key": "twelve", "title": "Youth Program", "sub": "Coach-led performance program",
         "icon": "ribbon", "route": "/(member)/twelve-week", "accent": "#A78BFA", "active": enrolled},
        {"key": "pt", "title": "Personal Training", "sub": "1:1 custom program", "icon": "person",
         "route": "/(member)/pt", "accent": "#34D399", "active": False},
    ]
    return {"classes": out, "pathways": pathways}


@api.get("/member/classes/{key}")
async def member_class_detail(key: str, u: dict = Depends(current_user)):
    cls = next((c for c in class_types() if c["key"] == key), None)
    if not cls:
        raise HTTPException(404, "Class not found")
    return {"key": cls["key"], "title": cls["title"], "tag": cls["tag"], "accent": cls["accent"],
            "logo": cls["logo"], "icon": cls["icon"], "blurb": cls["blurb"],
            "about": cls.get("about"), "info_only": cls.get("info_only", False),
            "sessions": await _class_sessions(u["id"], cls)}


# ============================ Boxing (heart-rate only) ============================
class BoxingLogIn(BaseModel):
    week: int
    # How the class felt, and how hard it was out of ten. The MyZone fields
    # below are kept for logs written before the class became a check-in;
    # "effort" there is the belt's percentage, which is not this scale.
    feel: str | None = Field(default=None, max_length=40)
    effort_scale: int | None = Field(default=None, ge=1, le=10)
    meps: int | None = None
    effort: int | None = None
    duration_min: int | None = None
    kcal: int | None = None
    notes: str | None = None


@api.get("/member/boxing")
async def boxing_overview(week: int = 0, u: dict = Depends(current_user)):
    logs = await db.boxing_logs.find({"member_id": u["id"]}, NO_ID).to_list(200)
    weeks = sorted({l["week"] for l in logs})
    current_week = (max(weeks) + 1) if weeks else 1
    if week == 0:
        week = current_week
    existing = next((l for l in logs if l["week"] == week), None)
    history = [{"week": l["week"], "feel": l.get("feel"), "effort_scale": l.get("effort_scale"),
                "meps": l.get("meps"), "effort": l.get("effort"),
                "duration_min": l.get("duration_min"), "kcal": l.get("kcal"),
                "notes": l.get("notes"), "date": l.get("date")}
               for l in sorted(logs, key=lambda x: x["week"], reverse=True)]
    return {"week": week, "current_week": current_week, "existing": existing,
            "sessions_logged": len(weeks), "history": history,
            "feel_options": FEEL_OPTIONS, "feel_prompt": FEEL_PROMPT, "effort_prompt": EFFORT_PROMPT}


@api.post("/member/boxing/log")
async def boxing_log(body: BoxingLogIn, u: dict = Depends(current_user)):
    doc = {"id": f"box_{u['id']}_{body.week}", "member_id": u["id"], "week": body.week,
           "feel": body.feel, "effort_scale": body.effort_scale,
           "meps": body.meps, "effort": body.effort, "duration_min": body.duration_min, "kcal": body.kcal,
           "notes": (body.notes or "").strip() or None, "date": now_iso(), "created_at": now_iso()}
    await db.boxing_logs.replace_one({"id": doc["id"]}, doc, upsert=True)
    return {"ok": True, "week": body.week}


# ============================ Health & Tracking (body stats + daily metrics) ============================
class HealthTrackIn(BaseModel):
    weight_kg: float | None = None
    height_cm: float | None = None
    sleep_hours: float | None = None
    water_glasses: int | None = None
    steps: int | None = None
    resting_hr: int | None = None
    date: str | None = None


@api.get("/member/health-tracking")
async def health_tracking(u: dict = Depends(current_user)):
    today = _today_str()
    logs = await db.health_logs.find({"member_id": u["id"]}, NO_ID).to_list(400)
    by_date = {d["date"]: d for d in logs}
    doc = by_date.get(today)
    prof = u.get("profile") or {}
    height = prof.get("height_cm")
    # weight trend: most recent entries with a weight
    weighted = sorted([d for d in logs if d.get("weight_kg")], key=lambda x: x["date"])
    trend = [{"date": d["date"], "weight_kg": d["weight_kg"]} for d in weighted][-14:]
    latest_weight = trend[-1]["weight_kg"] if trend else (doc.get("weight_kg") if doc else None)
    bmi = None
    if height and latest_weight:
        bmi = round(latest_weight / ((height / 100) ** 2), 1)
    metrics = {
        "weight_kg": (doc.get("weight_kg") if doc else None),
        "sleep_hours": (doc.get("sleep_hours") if doc else None),
        "water_glasses": (doc.get("water_glasses") if doc else None),
        "steps": (doc.get("steps") if doc else None),
        "resting_hr": (doc.get("resting_hr") if doc else None),
    }
    return {"date": today, "logged": doc is not None, "height_cm": height,
            "latest_weight": latest_weight, "bmi": bmi, "metrics": metrics, "trend": trend}


@api.post("/member/health-tracking/log")
async def health_tracking_log(body: HealthTrackIn, u: dict = Depends(current_user)):
    day = body.date or _today_str()
    existing = await db.health_logs.find_one({"member_id": u["id"], "date": day}, NO_ID) or {}
    doc = {"member_id": u["id"], "date": day,
           "weight_kg": round(body.weight_kg, 1) if body.weight_kg else existing.get("weight_kg"),
           "sleep_hours": body.sleep_hours if body.sleep_hours is not None else existing.get("sleep_hours"),
           "water_glasses": max(0, int(body.water_glasses)) if body.water_glasses is not None else existing.get("water_glasses"),
           "steps": max(0, int(body.steps)) if body.steps is not None else existing.get("steps"),
           "resting_hr": max(0, int(body.resting_hr)) if body.resting_hr is not None else existing.get("resting_hr"),
           "updated_at": now_iso()}
    await db.health_logs.replace_one({"member_id": u["id"], "date": day}, doc, upsert=True)
    if body.height_cm is not None:
        await db.users.update_one({"id": u["id"]},
                                  {"$set": {"profile.height_cm": round(max(0, min(300, body.height_cm)), 1)}})
    return {"ok": True, "date": day}


# ============================ Recovery daily readiness ============================
class RecoveryDailyIn(BaseModel):
    sleep_hours: float | None = None
    energy: int | None = None
    soreness: int | None = None
    stress: int | None = None
    mood: int | None = None
    activities: list[str] = []
    activity_log: dict = {}  # {activity_key: {"rounds": int, "minutes": int}}
    notes: str | None = None
    date: str | None = None


@api.get("/member/recovery/daily")
async def recovery_daily(u: dict = Depends(current_user)):
    from datetime import date, timedelta as td
    today = _today_str()
    docs = await db.recovery_daily.find({"member_id": u["id"]}, NO_ID).to_list(400)
    by_date = {d["date"]: d for d in docs}
    doc = by_date.get(today)
    metrics = {k: (doc.get(k) if doc else None) for k in READINESS_KEYS}
    readiness = compute_readiness(doc) if doc else None
    trend = []
    for i in range(6, -1, -1):
        d = (clock.today() - td(days=i)).strftime("%Y-%m-%d")
        dd = by_date.get(d)
        trend.append({"date": d, "readiness": compute_readiness(dd) if dd else None})
    return {"activities_catalog": RECOVERY_ACTIVITIES, "date": today, "logged": doc is not None,
            "metrics": metrics, "readiness": readiness, "band": readiness_band(readiness),
            "activities": (doc.get("activities") if doc else []) or [],
            "activity_log": (doc.get("activity_log") if doc else {}) or {},
            "notes": (doc.get("notes") if doc else "") or "", "trend": trend}


@api.post("/member/recovery/daily-log")
async def recovery_daily_log(body: RecoveryDailyIn, u: dict = Depends(current_user)):
    day = body.date or _today_str()
    valid = {a["key"] for a in RECOVERY_ACTIVITIES}
    activity_log = {}
    spec = {a["key"]: a for a in RECOVERY_ACTIVITIES}
    for k, v in (body.activity_log or {}).items():
        if k in valid and isinstance(v, dict):
            row = {"rounds": max(0, int(v.get("rounds") or 0)),
                   "minutes": max(0, int(v.get("minutes") or 0))}
            # Temperature only where the activity has one, clamped to a sane band
            # so a slipped digit cannot land a 5 degree sauna in the history.
            if spec[k].get("temp_c") and v.get("temp_c") not in (None, ""):
                lo, hi = spec[k]["temp_range"]
                row["temp_c"] = max(lo, min(hi, int(v["temp_c"])))
            activity_log[k] = row
    activities = [k for k, v in activity_log.items()
                  if v.get("rounds") or v.get("minutes") or v.get("temp_c")]
    doc = {"member_id": u["id"], "date": day, "sleep_hours": body.sleep_hours,
           "energy": body.energy, "soreness": body.soreness, "stress": body.stress,
           "mood": body.mood, "activities": activities, "activity_log": activity_log,
           "notes": (body.notes or "").strip(), "updated_at": now_iso()}
    await db.recovery_daily.replace_one({"member_id": u["id"], "date": day}, doc, upsert=True)
    return {"ok": True, "readiness": compute_readiness(doc), "date": day}


# ============================ Nutrition daily meal logging ============================
class MealLogIn(BaseModel):
    slot: str
    kcal: int


@api.get("/member/nutrition/today")
async def nutrition_today(u: dict = Depends(current_user)):
    today = _today_str()
    plan = u.get("nutrition_plan")
    doc = await db.nutrition_daily.find_one({"member_id": u["id"], "date": today}, NO_ID)
    logged = (doc.get("meals") if doc else {}) or {}
    consumed = sum(logged.values())
    target = plan["calorie"] if plan else None
    macros = plan.get("macros") if plan else None
    consumed_macros = None
    if plan and macros and target:
        ratio = consumed / target if target else 0
        consumed_macros = {"protein_g": round(macros["protein_g"] * ratio),
                           "carbs_g": round(macros["carbs_g"] * ratio),
                           "fat_g": round(macros["fat_g"] * ratio)}
    meals = [{**s, "kcal": logged.get(s["key"], 0), "logged": s["key"] in logged} for s in MEAL_SLOTS]
    return {"has_plan": bool(plan), "plan": plan, "target": target, "consumed": consumed,
            "remaining": (target - consumed) if target else None, "macros": macros,
            "consumed_macros": consumed_macros, "meals": meals, "date": today,
            "disclaimer": NUTRITION_PLAN_DISCLAIMER}


@api.post("/member/nutrition/log-meal")
async def nutrition_log_meal(body: MealLogIn, u: dict = Depends(current_user)):
    if body.slot not in {s["key"] for s in MEAL_SLOTS}:
        raise HTTPException(400, "Invalid meal slot")
    day = _today_str()
    doc = await db.nutrition_daily.find_one({"member_id": u["id"], "date": day}, NO_ID)
    meals = (doc.get("meals") if doc else {}) or {}
    meals[body.slot] = max(0, int(body.kcal or 0))
    await db.nutrition_daily.replace_one({"member_id": u["id"], "date": day},
                                         {"member_id": u["id"], "date": day, "meals": meals,
                                          "updated_at": now_iso()}, upsert=True)
    return {"ok": True, "consumed": sum(meals.values())}


# ============================ Community events ============================
# Coaches and admins post what is on at the gym; members read it on Home.
STAFF_ROLES = ("coach", "admin")


class CommunityEventIn(BaseModel):
    title: str
    body: str | None = None
    date: str | None = None       # ISO day, "2026-10-12" - what ordering uses
    time_label: str | None = None  # free text shown to members, e.g. "9am - 11am"
    location: str | None = None
    photo_url: str | None = None


# ---- Community events (coach/admin post upcoming events) ----
def _event_is_past(ev: dict, today: str) -> bool:
    """Only a real ISO date can be in the past.

    Events created before dates were structured carry free text like
    "Sat 12 Jul", which cannot be compared - those are never hidden, because
    silently dropping an event nobody can see again is worse than showing a
    stale one a coach can delete.
    """
    d = (ev.get("date") or "").strip()
    return len(d) == 10 and d[4] == "-" and d < today


@api.get("/community/events")
async def community_events(include_past: bool = False, u: dict = Depends(current_user)):
    events = await db.community_events.find({"deleted": {"$ne": True}}, NO_ID).to_list(200)
    today = clock.today_str()

    upcoming = [e for e in events if not _event_is_past(e, today)]
    past = [e for e in events if _event_is_past(e, today)]

    # Soonest first, and anything undated after the dated ones - an event with a
    # real date is more actionable than one still being pencilled in.
    upcoming.sort(key=lambda e: (not (e.get("date") or "").strip(),
                                 (e.get("date") or ""), e.get("created_at") or ""))
    past.sort(key=lambda e: e.get("date") or "", reverse=True)

    return {"events": upcoming if not include_past else upcoming + past,
            "upcoming_count": len(upcoming), "past": past if include_past else [],
            "is_staff": u.get("role") in STAFF_ROLES}


@api.post("/community/events")
async def community_add_event(body: CommunityEventIn, u: dict = Depends(current_user)):
    if u.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Only coaches can post events")
    import uuid
    title = (body.title or "").strip()
    if not title:
        raise HTTPException(400, "Event title is required")
    photo_url = None
    if body.photo_url:
        if not media.valid_url(body.photo_url):
            raise HTTPException(400, "That image link is not one of ours")
        photo_url = body.photo_url

    doc = {"id": "ev_" + uuid.uuid4().hex[:10], "title": title[:120],
           "body": (body.body or "").strip()[:1000], "date": (body.date or "").strip()[:80],
           "time_label": (body.time_label or "").strip()[:60] or None,
           "location": (body.location or "").strip()[:120] or None,
           "photo_url": photo_url,
           "photo_thumb": media.thumb(photo_url) if photo_url else None,
           "author_id": u["id"], "author_name": u.get("name") or "Coach",
           "created_at": now_iso()}
    await db.community_events.insert_one(dict(doc))
    await audit(u["id"], u["role"], "event_posted", doc["id"], {"title": doc["title"]})
    return {"event": doc}


class EventUpdateIn(BaseModel):
    title: str | None = None
    body: str | None = None
    date: str | None = None
    time_label: str | None = None
    location: str | None = None
    # "" clears the photo, absent leaves it alone - the two have to stay distinct
    # or removing a picture becomes impossible.
    photo_url: str | None = None


@api.patch("/community/events/{eid}")
async def community_edit_event(eid: str, body: EventUpdateIn,
                               u: dict = Depends(require_roles("coach", "admin"))):
    """A date or a time changes far more often than an event is cancelled."""
    ev = await db.community_events.find_one({"id": eid, "deleted": {"$ne": True}})
    if not ev:
        raise HTTPException(404, "Event not found")

    limits = {"title": 120, "body": 1000, "date": 80, "time_label": 60, "location": 120}
    changes = {}
    for field, cap in limits.items():
        value = getattr(body, field)
        if value is not None:
            changes[field] = value.strip()[:cap] or None
    if changes.get("title") is None and "title" in changes:
        raise HTTPException(400, "Event title is required")

    if body.photo_url is not None:
        url = body.photo_url.strip()
        if url and not media.valid_url(url):
            raise HTTPException(400, "That image link is not one of ours")
        changes["photo_url"] = url or None
        changes["photo_thumb"] = media.thumb(url) if url else None
    if changes:
        await db.community_events.update_one({"id": eid}, {"$set": changes})
    updated = await db.community_events.find_one({"id": eid}, NO_ID)
    return {"ok": True, "id": eid, "event": updated}


@api.delete("/community/events/{eid}")
async def community_delete_event(eid: str, u: dict = Depends(current_user)):
    if u.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Only coaches can remove events")
    await db.community_events.update_one({"id": eid}, {"$set": {"deleted": True}})
    await audit(u["id"], u["role"], "event_removed", eid, {})
    return {"ok": True, "id": eid}


# ---- Community updates (staff post; members comment and react) ----
# The club's own feed. Only coaches and admins post - the club wants a
# noticeboard members can respond to, not another social network to moderate -
# so a member can comment and react but never start a post.
POST_REACTIONS = ("👍", "❤️", "🔥", "💪", "👏")
POST_MAX = 2000
COMMENT_MAX = 500
COMMENTS_SHOWN = 50


class CommunityPostIn(BaseModel):
    body: str | None = None
    photo_url: str | None = None


class PostCommentIn(BaseModel):
    body: str


class PostReactIn(BaseModel):
    emoji: str


def _public_name(user: dict | None) -> str:
    """Staff by full name; members as "Katie H." - other members read these."""
    if not user:
        return "Member"
    name = (user.get("name") or "").strip()
    if not name:
        return "Member"
    if user.get("role") in STAFF_ROLES:
        return name
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


async def _live_post(pid: str) -> dict:
    post = await db.community_posts.find_one({"id": pid, "deleted": {"$ne": True}}, NO_ID)
    if not post:
        raise HTTPException(404, "That update is no longer there")
    return post


def _reaction_counts(rows: list) -> dict:
    counts = {e: 0 for e in POST_REACTIONS}
    for r in rows:
        counts[r["emoji"]] = counts.get(r["emoji"], 0) + 1
    return counts


@api.get("/community/posts")
async def community_posts(limit: int = 30, u: dict = Depends(current_user)):
    limit = max(1, min(limit, 50))
    posts = await db.community_posts.find({"deleted": {"$ne": True}}, NO_ID) \
        .sort("created_at", -1).to_list(limit)
    ids = [p["id"] for p in posts]

    reactions = await db.community_reactions.find({"post_id": {"$in": ids}}, NO_ID).to_list(20000)
    comments = await db.community_comments.find(
        {"post_id": {"$in": ids}, "deleted": {"$ne": True}}, NO_ID).sort("created_at", 1).to_list(5000)

    people_ids = list({c["author_id"] for c in comments} | {p["author_id"] for p in posts})
    people = {x["id"]: x for x in await db.users.find(
        {"id": {"$in": people_ids}}, {"_id": 0, "id": 1, "name": 1, "role": 1, "avatar": 1}
    ).to_list(len(people_ids) or 1)}

    staff = u.get("role") in STAFF_ROLES
    out = []
    for p in posts:
        mine_rows = [r for r in reactions if r["post_id"] == p["id"]]
        mine = next((r["emoji"] for r in mine_rows if r["member_id"] == u["id"]), None)
        thread = [c for c in comments if c["post_id"] == p["id"]]
        author = people.get(p["author_id"])
        out.append({
            **p,
            "author_name": _public_name(author) if author else p.get("author_name") or "HYPERFIT360",
            "author_avatar": (author or {}).get("avatar"),
            "reactions": _reaction_counts(mine_rows), "my_reaction": mine,
            "comment_count": len(thread),
            "comments": [{
                "id": c["id"], "body": c["body"], "created_at": c["created_at"],
                "author_id": c["author_id"],
                "author_name": _public_name(people.get(c["author_id"])),
                "author_avatar": (people.get(c["author_id"]) or {}).get("avatar"),
                "author_is_staff": (people.get(c["author_id"]) or {}).get("role") in STAFF_ROLES,
                "can_delete": staff or c["author_id"] == u["id"],
            } for c in thread[-COMMENTS_SHOWN:]],
        })
    return {"posts": out, "reactions": list(POST_REACTIONS), "is_staff": staff}


@api.post("/community/posts")
async def community_add_post(body: CommunityPostIn, u: dict = Depends(current_user)):
    if u.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Only coaches and admins can post updates")
    import uuid
    text = (body.body or "").strip()
    photo_url = None
    if body.photo_url:
        if not media.valid_url(body.photo_url):
            raise HTTPException(400, "That image link is not one of ours")
        photo_url = body.photo_url
    if not text and not photo_url:
        raise HTTPException(400, "Write something or add a photo")
    if len(text) > POST_MAX:
        raise HTTPException(400, f"Keep updates under {POST_MAX} characters")

    doc = {"id": "post_" + uuid.uuid4().hex[:12], "body": text,
           "photo_url": photo_url,
           "photo_thumb": media.thumb(photo_url) if photo_url else None,
           "author_id": u["id"], "author_name": u.get("name") or "Coach",
           "author_role": u.get("role"), "created_at": now_iso()}
    await db.community_posts.insert_one(dict(doc))
    await audit(u["id"], u["role"], "update_posted", doc["id"], {"chars": len(text)})
    return {"post": doc}


@api.patch("/community/posts/{pid}")
async def community_edit_post(pid: str, body: CommunityPostIn,
                              u: dict = Depends(require_roles("coach", "admin"))):
    post = await _live_post(pid)
    changes = {}
    if body.body is not None:
        text = body.body.strip()
        if len(text) > POST_MAX:
            raise HTTPException(400, f"Keep updates under {POST_MAX} characters")
        changes["body"] = text
    if body.photo_url is not None:          # "" removes the photo
        url = body.photo_url.strip()
        if url and not media.valid_url(url):
            raise HTTPException(400, "That image link is not one of ours")
        changes["photo_url"] = url or None
        changes["photo_thumb"] = media.thumb(url) if url else None
    final_body = changes.get("body", post.get("body"))
    final_photo = changes["photo_url"] if "photo_url" in changes else post.get("photo_url")
    if not final_body and not final_photo:
        raise HTTPException(400, "An update needs some words or a photo")
    if changes:
        changes["edited_at"] = now_iso()
        await db.community_posts.update_one({"id": pid}, {"$set": changes})
    return {"ok": True, "post": await db.community_posts.find_one({"id": pid}, NO_ID)}


@api.delete("/community/posts/{pid}")
async def community_delete_post(pid: str, u: dict = Depends(current_user)):
    if u.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Only coaches and admins can remove updates")
    await db.community_posts.update_one({"id": pid}, {"$set": {"deleted": True}})
    await audit(u["id"], u["role"], "update_removed", pid, {})
    return {"ok": True, "id": pid}


@api.post("/community/posts/{pid}/react")
async def community_react(pid: str, body: PostReactIn, u: dict = Depends(current_user)):
    """One reaction per person per post. Tapping the one you already chose
    takes it back; tapping another swaps it."""
    if body.emoji not in POST_REACTIONS:
        raise HTTPException(400, "That reaction isn't one of the options")
    await _live_post(pid)
    key = {"post_id": pid, "member_id": u["id"]}
    current = await db.community_reactions.find_one(key)
    if current and current.get("emoji") == body.emoji:
        await db.community_reactions.delete_one(key)
        mine = None
    else:
        await db.community_reactions.update_one(
            key, {"$set": {"emoji": body.emoji, "at": now_iso()}}, upsert=True)
        mine = body.emoji
    rows = await db.community_reactions.find({"post_id": pid}, NO_ID).to_list(20000)
    return {"ok": True, "my_reaction": mine, "reactions": _reaction_counts(rows)}


@api.post("/community/posts/{pid}/comments")
async def community_comment(pid: str, body: PostCommentIn, u: dict = Depends(current_user)):
    import uuid
    text = (body.body or "").strip()
    if not text:
        raise HTTPException(400, "Write a comment first")
    if len(text) > COMMENT_MAX:
        raise HTTPException(400, f"Keep comments under {COMMENT_MAX} characters")
    await _live_post(pid)
    if await rate_limited(f"post-comment:{u['id']}", 20, 10):
        raise HTTPException(429, "That's a lot of comments - give it a few minutes")
    doc = {"id": "cmt_" + uuid.uuid4().hex[:12], "post_id": pid, "body": text,
           "author_id": u["id"], "created_at": now_iso()}
    await db.community_comments.insert_one(dict(doc))
    return {"comment": {**doc, "author_name": _public_name(u), "author_avatar": u.get("avatar"),
                        "author_is_staff": u.get("role") in STAFF_ROLES, "can_delete": True}}


@api.delete("/community/posts/{pid}/comments/{cid}")
async def community_delete_comment(pid: str, cid: str, u: dict = Depends(current_user)):
    c = await db.community_comments.find_one({"id": cid, "post_id": pid, "deleted": {"$ne": True}})
    if not c:
        raise HTTPException(404, "That comment is no longer there")
    staff = u.get("role") in STAFF_ROLES
    if c["author_id"] != u["id"] and not staff:
        raise HTTPException(403, "You can only remove your own comments")
    await db.community_comments.update_one({"id": cid}, {"$set": {"deleted": True}})
    if staff and c["author_id"] != u["id"]:
        await audit(u["id"], u["role"], "comment_removed", cid, {"post_id": pid})
    return {"ok": True, "id": cid}


# ============================ OAuth landing page ============================
# Shared by every provider that redirects a member's browser back to us.

def _oauth_page(title: str, message: str, ok: bool = True):
    """Landing page for an OAuth provider's redirect.

    The provider sends the member's *browser* here, and on a phone that is an
    external browser with no route back into the app - so this says "go back to
    the app" rather than pretending it can redirect them there.
    """
    from fastapi.responses import HTMLResponse
    from html import escape
    accent = "#22E4E4" if ok else "#F87171"
    return HTMLResponse(
        f'<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{escape(title)}</title>'
        f'<body style="margin:0;background:#080B0D;font-family:Arial,sans-serif">'
        f'<div style="max-width:420px;margin:0 auto;padding:56px 22px;color:#E5E7EB;text-align:center">'
        f'<div style="font-weight:bold;font-size:23px;font-style:italic;color:#fff">'
        f'HYPERFIT<span style="color:#22E4E4">360</span></div>'
        f'<div style="color:#22E4E4;letter-spacing:3px;font-size:11px;margin-top:2px">SELF. CARE. CLUB.</div>'
        f'<h1 style="font-size:20px;color:{accent};margin:34px 0 12px">{escape(title)}</h1>'
        f'<p style="color:#9AA5B1;font-size:15px;line-height:22px;margin:0">{escape(message)}</p>'
        f'<p style="margin:30px 0 0"><a href="{escape(config.APP_WEB_URL)}" '
        f'style="background:#22E4E4;color:#04110F;text-decoration:none;padding:12px 22px;'
        f'border-radius:8px;font-weight:bold;font-size:14px">Back to HYPERFIT360</a></p>'
        f'</div></body>',
        status_code=200 if ok else 400,
    )


# ============================ MyZone ============================
# Same shape as Strava: the member authorises on MyZone's site, we store the
# tokens, and their belt sessions appear in the app instead of being typed in.

async def _myzone_access_token(acct: dict) -> str:
    """Refresh in place when the stored token has aged out."""
    if not myzone.is_expired(acct.get("expires_at")):
        return acct["access_token"]
    if not acct.get("refresh_token"):
        raise HTTPException(401, "MyZone access expired, please reconnect")
    tok = await myzone.refresh_token(acct["refresh_token"])
    await db.myzone_accounts.update_one({"member_id": acct["member_id"]}, {"$set": {
        "access_token": tok.get("access_token"),
        "refresh_token": tok.get("refresh_token", acct["refresh_token"]),
        "expires_at": tok.get("expires_at"),
    }})
    return tok.get("access_token")


# ============================ Strava ============================
# A member connects their own Strava account and the runs they already record
# there fill in the timed pods here - the Youth Program's runs and the race
# simulation - rather than being typed in twice.

async def _strava_access(member_id: str) -> tuple[str, dict]:
    """A usable access token, refreshing first if it has aged out.

    Strava's tokens last six hours, so every caller would otherwise need to
    remember to check. They do not; this does.
    """
    conn = await db.strava_accounts.find_one({"member_id": member_id}, NO_ID)
    if not conn:
        raise HTTPException(400, "Strava is not connected")
    if not strava.expired(conn):
        return conn["access_token"], conn

    fresh = await strava.refresh(conn["refresh_token"])
    await db.strava_accounts.update_one({"member_id": member_id}, {"$set": {
        "access_token": fresh["access_token"], "refresh_token": fresh["refresh_token"],
        "expires_at": fresh["expires_at"]}})
    return fresh["access_token"], {**conn, **fresh}


def _connect_open(provider: str) -> bool:
    """Is this integration accepting new connections?

    Separate from "configured" on purpose. Credentials can be perfectly set up
    while the provider still refuses every member - Strava's one-athlete cap on
    a new application, a client the provider has not activated. In that state
    the honest thing is to stop offering the button, not to keep sending people
    to someone else's error page.
    """
    raw = (os.environ.get(f"{provider.upper()}_CONNECT_OPEN") or "").strip().lower()
    return raw not in ("0", "false", "no", "off")


# What a member is told while a connection is closed. Says the club is still
# setting it up, which is true, and does not blame a company they use.
CONNECT_CLOSED_NOTE = ("Your coach is still setting this up with {name}. "
                       "It will appear here as soon as it's ready.")


@api.get("/member/strava/status")
async def strava_status(u: dict = Depends(current_user)):
    conn = await db.strava_accounts.find_one({"member_id": u["id"]}, NO_ID)
    if STRAVA_RETIRED:
        # Older app builds still have a Strava screen; this is what it shows.
        return {**strava.status(), "connected": False, "open": False,
                "closed_note": STRAVA_RETIRED_NOTE}
    # Someone already connected keeps working: closing the door to new
    # connections should not evict the people already inside.
    is_open = _connect_open("strava") or bool(conn)
    base = {**strava.status(), "connected": bool(conn), "open": is_open,
            "closed_note": None if is_open else CONNECT_CLOSED_NOTE.format(name="Strava")}
    if conn:
        base.update({"athlete_name": conn.get("athlete_name"),
                     "connected_at": conn.get("connected_at")})
    return base


@api.get("/member/strava/authorize")
async def strava_authorize(u: dict = Depends(current_user)):
    if STRAVA_RETIRED:
        raise HTTPException(503, STRAVA_RETIRED_NOTE)
    if not _connect_open("strava"):
        raise HTTPException(503, CONNECT_CLOSED_NOTE.format(name="Strava"))
    # The callback is a bare browser redirect with no Authorization header, so
    # the member is carried across in a short-lived signed state token.
    state = make_token(u["id"], "strava_state", minutes=10)
    return {"url": strava.authorize_url(state)}


@api.get("/member/strava/callback")
async def strava_callback(code: str | None = None, state: str | None = None,
                          error: str | None = None, scope: str | None = None):
    """Public on purpose - Strava redirects the browser here with no app credentials."""
    if STRAVA_RETIRED:
        # A sign-in started before the switch-off must not create a connection.
        return _oauth_page("Strava is no longer available", STRAVA_RETIRED_NOTE, ok=False)
    if error or not code or not state:
        return _oauth_page("Not connected",
                           "Strava didn't finish the connection. You can try again from "
                           "Programs → Connected apps.", ok=False)
    try:
        member_id = decode_token(state, "strava_state")["sub"]
    except HTTPException:
        return _oauth_page("Link expired",
                           "That connection link has expired. Start again from "
                           "Programs → Connected apps.", ok=False)
    member = await db.users.find_one({"id": member_id, "disabled": {"$ne": True}}, NO_ID)
    if not member:
        return _oauth_page("Not connected",
                           "We couldn't match that to an active HYPERFIT360 account.", ok=False)

    # Strava lets the member untick scopes on their own consent screen, so a
    # connection can come back without permission to read anything.
    if scope and "activity:read" not in scope:
        return _oauth_page("Not connected",
                           "Strava connected without permission to read your activities, "
                           "so there would be nothing to fill in. Try again and leave the "
                           "activity permission ticked.", ok=False)
    try:
        tok = await strava.exchange_code(code)
    except HTTPException as e:
        return _oauth_page("Not connected", str(e.detail), ok=False)

    await db.strava_accounts.replace_one({"member_id": member_id}, {
        "member_id": member_id,
        "athlete_id": tok.get("athlete_id"),
        "athlete_name": tok.get("athlete_name"),
        "access_token": tok.get("access_token"),
        "refresh_token": tok.get("refresh_token"),
        "expires_at": tok.get("expires_at"),
        "connected_at": now_iso(),
        "cached_at": None,
        "cached_all": None,
    }, upsert=True)
    await audit(member_id, member.get("role", "member"), "strava_connected", member_id, {})
    logger.info("Strava connected for member %s", member_id)
    return _oauth_page("Strava connected",
                       "Your runs will now fill themselves in. You can close this and go "
                       "back to the app.", ok=True)


# Strava was removed from HYPERFIT360 in November 2026. No new connections,
# whatever STRAVA_CONNECT_OPEN says, and the connections that existed are
# ended at Strava and deleted here on the next start (see _startup).
STRAVA_RETIRED = True
STRAVA_RETIRED_NOTE = ("Strava is no longer part of HYPERFIT360. Log your runs by "
                       "typing the time and distance into the session.")


async def retire_strava_connections(collection=None) -> int:
    """End every stored Strava connection: at Strava first, then here.

    Tokens last six hours, so an old one is refreshed before it is used to
    deauthorize - otherwise the app would stay listed in the member's Strava
    settings. A connection Strava will not refresh is still deleted here; the
    member can remove it at Strava themselves. Returns how many were ended.
    """
    coll = collection if collection is not None else db.strava_accounts
    ended = 0
    for conn in await coll.find({}, NO_ID).to_list(1000):
        token = conn.get("access_token")
        try:
            if strava.expired(conn) and conn.get("refresh_token"):
                token = (await strava.refresh(conn["refresh_token"])).get("access_token") or token
        except Exception as e:  # a revoked or broken token must not stop the rest
            logger.warning("strava refresh before retirement failed: %s", e)
        try:
            await strava.deauthorize(token)
        except Exception as e:
            logger.warning("strava deauthorize during retirement failed: %s", e)
        await coll.delete_one({"member_id": conn["member_id"]})
        if collection is None:
            await audit(conn["member_id"], "member", "strava_disconnected_retired", conn["member_id"])
        ended += 1
    return ended


@api.delete("/member/strava")
async def strava_disconnect(u: dict = Depends(current_user)):
    """Disconnect, and tell Strava so.

    Dropping our copy alone would leave HYPERFIT360 listed in the member's
    Strava settings forever - theirs to be rid of, not ours to keep.
    """
    conn = await db.strava_accounts.find_one({"member_id": u["id"]}, NO_ID)
    if conn:
        await strava.deauthorize(conn.get("access_token"))
        await db.strava_accounts.delete_one({"member_id": u["id"]})
        await audit(u["id"], u["role"], "strava_disconnected", u["id"])
    return {"ok": True}


@api.get("/member/strava/runs")
async def strava_runs(days: int = 30, u: dict = Depends(current_user)):
    """The member's recent Strava activities, newest first.

    `runs` fills in a timed pod, which only a run can. `activities` is
    everything, for the Strava screen - most members' Strava is walks and gym
    sessions, and a screen showing runs alone looked like nothing had synced.

    Cached briefly: Strava's rate limit is per application rather than per
    member, so one person refreshing hard would slow the whole gym down.
    """
    from datetime import timedelta as _td
    access, conn = await _strava_access(u["id"])

    def answer(activities: list, cached: bool) -> dict:
        return {"runs": [a for a in activities if strava.is_run(a)], "activities": activities,
                "cached": cached, "brand": strava.BRAND}

    cached_at = conn.get("cached_at")
    if cached_at and conn.get("cached_all") is not None:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(cached_at)
        if age < _td(minutes=strava.CACHE_MINUTES):
            return answer(conn["cached_all"], True)

    days = max(1, min(180, days))
    after = datetime.now(timezone.utc) - _td(days=days)
    activities = await strava.list_activities(access, after=after, per_page=60)

    await db.strava_accounts.update_one({"member_id": u["id"]}, {"$set": {
        "cached_at": now_iso(), "cached_all": activities, "last_sync": now_iso()}})
    return answer(activities, False)


@api.get("/member/myzone/status")
async def myzone_status(u: dict = Depends(current_user)):
    acct = await db.myzone_accounts.find_one({"member_id": u["id"]}, NO_ID)
    if not acct:
        is_open = _connect_open("myzone")
        return {"configured": myzone.configured(), "connected": False, "open": is_open,
                "closed_note": None if is_open else CONNECT_CLOSED_NOTE.format(name="MyZone")}
    return {"configured": myzone.configured(), "connected": True, "open": True,
            "closed_note": None,
            # Connected, but MyZone has not told us which account to read yet.
            "pending": not acct.get("account_id"),
            "pending_note": None if acct.get("account_id") else
                            "MyZone hasn't released your belt data to us yet. We're still "
                            "checking - it'll appear here on its own.",
            "account_name": acct.get("account_name"),
            "connected_at": acct.get("connected_at"),
            "last_sync": acct.get("last_sync")}


async def _oauth_step(member_id: str | None, provider: str, step: str,
                      ok: bool, detail: str | None = None) -> None:
    """Record one stage of an OAuth connection so a failure can be explained.

    Never stores a token, a code or a verifier: the useful part is which step
    stopped and what the provider said, and the credentials in flight are
    exactly what should not be written down.
    """
    try:
        await db.oauth_attempts.insert_one({
            "member_id": member_id, "provider": provider, "step": step,
            "ok": ok, "detail": (detail or "")[:400], "at": now_iso()})
    except Exception as e:                       # diagnostics must never break a flow
        logger.warning("could not record oauth step %s/%s: %s", provider, step, e)
    if not ok:
        logger.warning("oauth %s failed at %s for %s: %s", provider, step, member_id, detail)


@api.get("/admin/myzone/selftest")
async def myzone_selftest(u: dict = Depends(require_roles("admin"))):
    """Do the MyZone credentials work, without anyone signing in?

    Answers in one request what previously took a member tapping Connect,
    signing in, hitting an error page and someone reading a trail.
    """
    return await myzone.check_client_auth()


@api.get("/admin/myzone/accounts")
async def myzone_account_probe(u: dict = Depends(require_roles("admin"))):
    """Can our MyZone client see any accounts, with nobody signing in?

    Exists because every previous answer cost a member a sign-in and an error
    page. Read-only, and reports counts rather than people.
    """
    probe = await myzone.check_account_access()

    # A stored member token answers the question a client token cannot. This is
    # why the connection is kept when the account id is still pending: the
    # lookup can be retried as often as we like without anyone signing in.
    pending = await db.myzone_accounts.find({"account_id": None}, NO_ID).to_list(20)
    probe["pending_connections"] = len(pending)
    if pending:
        acct = await _resolve_account_id(pending[0])
        probe["member_token_lookup"] = {
            "resolved": bool(acct.get("account_id")),
            "response": acct.get("account_lookup"),
            "checked_at": acct.get("account_checked_at"),
        }
    return probe


def _duration_units(move: dict) -> str:
    """Whether a move's `duration` is in seconds or minutes, judged against its
    own start and end - so the probe can say without showing anyone's numbers."""
    try:
        span = (datetime.fromisoformat(str(move["end"]).replace("Z", "+00:00")) -
                datetime.fromisoformat(str(move["start"]).replace("Z", "+00:00"))).total_seconds()
        d = float(move["duration"])
    except (KeyError, TypeError, ValueError):
        return "unknown"
    if span <= 0 or d <= 0:
        return "unknown"
    return "seconds" if abs(d - span) < abs(d * 60 - span) else "minutes"


def _failure(e: Exception) -> dict:
    """What a provider said when a call failed, for the integrations probe."""
    return {"ok": False, "status": getattr(e, "status_code", None),
            "detail": getattr(e, "detail", str(e)),
            "upstream": getattr(e, "upstream", None)}


@api.get("/admin/integrations/probe")
async def integrations_probe(u: dict = Depends(require_roles("admin"))):
    """Fetch real data for the most recently connected MyZone and Strava member.

    Members kept seeing "no data" while every connection looked healthy, and
    the reason only ever showed in a log line someone had to go and find. This
    makes the same calls their screens make, bypassing the caches, and reports
    the providers' answers as counts and field names - never names, places or
    the data itself.
    """
    out = {}

    accts = await db.myzone_accounts.find({}, NO_ID).sort("connected_at", -1).to_list(50)
    mz = {"connected": len(accts), "with_account_id": sum(1 for a in accts if a.get("account_id"))}
    if accts:
        acct = await _resolve_account_id(accts[0])
        mz["probed_member"] = acct["member_id"]
        if not acct.get("account_id"):
            mz["moves"] = {"ok": False, "detail": "no account id", "lookup": acct.get("account_lookup")}
        else:
            try:
                moves = await myzone.list_moves(await _myzone_access_token(acct), acct["account_id"])
                mz["moves"] = {"ok": True, "count": len(moves),
                               "date_format_accepted": myzone._accepted_date_format,
                               "first_item_keys": sorted(moves[0]) if moves else [],
                               "duration_units": _duration_units(moves[0]) if moves else None}
            except HTTPException as e:
                mz["moves"] = _failure(e)
    out["myzone"] = mz

    conns = await db.strava_accounts.find({}, NO_ID).sort("connected_at", -1).to_list(50)
    sv = {"connected": len(conns), "max_athletes_setting": os.environ.get("STRAVA_MAX_ATHLETES"),
          "connect_open": _connect_open("strava")}
    if conns:
        sv["probed_member"] = conns[0]["member_id"]
        try:
            access, _ = await _strava_access(conns[0]["member_id"])
            from datetime import timedelta as _td
            acts = await strava.list_activities(
                access, after=datetime.now(timezone.utc) - _td(days=90), per_page=100)
            types: dict = {}
            for a in acts:
                types[a.get("type") or "?"] = types.get(a.get("type") or "?", 0) + 1
            sv["activities_last_90_days"] = {"ok": True, "count": len(acts), "by_type": types,
                                             "runs": sum(1 for a in acts if strava.is_run(a))}
        except HTTPException as e:
            sv["activities_last_90_days"] = _failure(e)
    out["strava"] = sv
    return out


@api.get("/admin/oauth-attempts")
async def admin_oauth_attempts(provider: str | None = None, limit: int = 50,
                               u: dict = Depends(require_roles("admin"))):
    """The last connection attempts, newest first.

    Here because "I connected it and nothing happened" is unanswerable from the
    outside, and the alternative is reading the host's logs.
    """
    q = {"provider": provider} if provider else {}
    rows = await db.oauth_attempts.find(q, NO_ID).sort("at", -1).to_list(max(1, min(limit, 200)))
    return {"attempts": rows}


@api.get("/member/myzone/authorize")
async def myzone_authorize(u: dict = Depends(current_user)):
    if not _connect_open("myzone"):
        raise HTTPException(503, CONNECT_CLOSED_NOTE.format(name="MyZone"))
    # The callback is a bare browser redirect with no Authorization header, so the
    # member is carried across in a short-lived signed state token instead.
    state = make_token(u["id"], "myzone_state", minutes=10)
    url, verifier = myzone.authorize_url(state)

    # PKCE: the verifier must never travel with the browser, so it is parked here
    # against the state and read back at the callback. Keyed by member so a
    # second attempt replaces the first rather than piling up.
    await db.myzone_pkce.replace_one({"member_id": u["id"]}, {
        "member_id": u["id"], "state": state, "verifier": verifier,
        "created_at": now_iso()}, upsert=True)
    return {"url": url}


@api.get("/member/myzone/callback")
async def myzone_callback(code: str | None = None, state: str | None = None,
                          error: str | None = None):
    """Public on purpose - MyZone redirects the browser here with no app credentials."""
    if error or not code or not state:
        # MyZone itself refused, or sent us back without the pieces.
        await _oauth_step(None, "myzone", "redirect_back", False,
                          error or f"code={bool(code)} state={bool(state)}")
        return _oauth_page("Not connected",
                            "MyZone didn't finish the connection. You can try again from "
                            "Programs → Connected apps.", ok=False)
    try:
        member_id = decode_token(state, "myzone_state")["sub"]
    except HTTPException:
        await _oauth_step(None, "myzone", "state_token", False, "state expired or invalid")
        return _oauth_page("Link expired",
                            "That connection link has expired. Start again from "
                            "Programs → Connected apps.", ok=False)
    member = await db.users.find_one({"id": member_id, "disabled": {"$ne": True}}, NO_ID)
    if not member:
        await _oauth_step(member_id, "myzone", "member_lookup", False, "no active account")
        return _oauth_page("Not connected",
                            "We couldn't match that to an active HYPERFIT360 account.", ok=False)
    pkce = await db.myzone_pkce.find_one_and_delete({"member_id": member_id, "state": state})
    if not pkce:
        # One verifier, one use. A replayed callback has nothing left to spend.
        await _oauth_step(member_id, "myzone", "pkce_verifier", False,
                          "no verifier stored for this state - callback replayed, or "
                          "authorize was never reached")
        return _oauth_page("Link expired",
                            "That connection link has already been used. Start again from "
                            "the MyZone screen in the app.", ok=False)
    try:
        tok = await myzone.exchange_code(code, pkce["verifier"])
    except HTTPException as e:
        # ProviderError carries MyZone's own words; a plain HTTPException does not.
        await _oauth_step(member_id, "myzone", "token_exchange", False,
                          getattr(e, "upstream", None) or str(e.detail))
        return _oauth_page("Not connected", str(e.detail), ok=False)
    await _oauth_step(member_id, "myzone", "token_exchange", True,
                      "scopes: " + str(tok.get("scope") or "(not returned)"))

    # Moves are addressed per account, so the id has to be resolved now - without
    # it the connection would succeed and then return nothing. It is the token's
    # own `sub` claim; /accounts is for facility owners only.
    access = tok.get("access_token")
    account, shape = myzone.account_from_token(access)
    account_id = myzone.account_id_of(account)
    name = myzone.account_name(account) if account_id else None

    # The token is the valuable part and it is valid - the member authorised
    # us and the exchange succeeded. If it does not name the account, a
    # refreshed one may. Throwing it away would make the member start again for
    # something they cannot affect, so it is kept and the account id resolved
    # later.
    await db.myzone_accounts.replace_one({"member_id": member_id}, {
        "member_id": member_id,
        "account_name": name,
        "account_id": account_id,
        "access_token": access,
        "refresh_token": tok.get("refresh_token"),
        "expires_at": tok.get("expires_at"),
        "connected_at": now_iso(),
        "last_sync": None,
        "cached_at": None,
        "cached_sessions": None,
        # What MyZone said when we asked which account to read, so a pending
        # connection can be explained without anyone signing in again.
        "account_lookup": shape,
        "account_checked_at": now_iso(),
    }, upsert=True)

    if not account_id:
        await _oauth_step(member_id, "myzone", "account_id", False,
                          f"no usable account id. {shape}")
        await audit(member_id, member.get("role", "member"), "myzone_connected_pending", member_id, {})
        return _oauth_page("MyZone connected",
                            "Your account is linked. MyZone hasn't released your belt data to "
                            "us yet - we'll keep checking, and it will appear in the app on "
                            "its own once it does. Nothing more for you to do.")

    await _oauth_step(member_id, "myzone", "connected", True, f"account {name}")
    await audit(member_id, member.get("role", "member"), "myzone_connected", member_id, {})
    logger.info("MyZone connected for member %s", member_id)
    return _oauth_page("MyZone connected",
                        f"{name} is linked to HYPERFIT360. Head back to the app - your belt "
                        "data is under Programs → Connected apps.")


def _cache_is_fresh(cached_at: str | None) -> bool:
    if not cached_at:
        return False
    try:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(cached_at)
    except ValueError:
        return False
    return age.total_seconds() < myzone.CACHE_MINUTES * 60


async def _resolve_account_id(acct: dict) -> dict:
    """Try again to find out which account to read, using the stored token.

    A connection can be made before MyZone will name the account. Rather than
    making the member reconnect, the lookup is retried here - and once it
    succeeds the connection simply starts working.
    """
    if acct.get("account_id"):
        return acct
    try:
        account, shape = myzone.account_from_token(await _myzone_access_token(acct))
    except HTTPException as e:
        # Refreshing an expired token is the only network call left here.
        shape = getattr(e, "upstream", None) or str(e.detail)
        account = {}
    account_id = myzone.account_id_of(account)
    update = {"account_lookup": shape, "account_checked_at": now_iso()}
    if account_id:
        update["account_id"] = account_id
        update["account_name"] = myzone.account_name(account)
        await _oauth_step(acct["member_id"], "myzone", "account_id_resolved", True, shape)
    await db.myzone_accounts.update_one({"member_id": acct["member_id"]}, {"$set": update})
    return {**acct, **update}


@api.get("/member/myzone/sessions")
async def myzone_sessions(limit: int = 30, refresh: bool = False,
                          u: dict = Depends(current_user)):
    acct = await db.myzone_accounts.find_one({"member_id": u["id"]}, NO_ID)
    if not acct:
        raise HTTPException(404, "MyZone isn't connected yet")
    # The account id may not have been available at connect time. Try again
    # with the token we kept, rather than sending the member round the loop.
    acct = await _resolve_account_id(acct)
    if not acct.get("account_id"):
        raise HTTPException(409, "MyZone hasn't released your belt data to us yet. "
                                 "We're still checking - nothing for you to do.")

    # MyZone's starter tier is 100 requests a minute and 50,000 a month for the
    # whole gym, and this screen reloads on every focus. Serve the cache unless
    # the member actually pulled to refresh.
    if not refresh and acct.get("cached_sessions") is not None \
            and _cache_is_fresh(acct.get("cached_at")):
        return {"account_name": acct.get("account_name"), "last_sync": acct.get("last_sync"),
                "cached": True, "sessions": acct["cached_sessions"]}

    try:
        raw = await myzone.list_moves(await _myzone_access_token(acct), acct["account_id"],
                                      limit=max(1, min(limit, 100)))
    except HTTPException as e:
        await _oauth_step(u["id"], "myzone", "moves", False,
                          getattr(e, "upstream", None) or str(e.detail))
        raise
    sessions = [myzone.public_session(x) for x in raw]
    synced = now_iso()
    await db.myzone_accounts.update_one({"member_id": u["id"]}, {"$set": {
        "last_sync": synced, "cached_at": synced, "cached_sessions": sessions}})
    return {"account_name": acct.get("account_name"), "last_sync": synced,
            "cached": False, "sessions": sessions}


@api.delete("/member/myzone")
async def myzone_disconnect(u: dict = Depends(current_user)):
    # Hand the token back to MyZone as well as forgetting it here, so a member
    # who disconnects really has revoked our access rather than just hiding it.
    acct = await db.myzone_accounts.find_one({"member_id": u["id"]}, NO_ID)
    if acct and acct.get("access_token"):
        await myzone.revoke(acct["access_token"])
    await db.myzone_pkce.delete_many({"member_id": u["id"]})
    await db.myzone_accounts.delete_one({"member_id": u["id"]})
    await audit(u["id"], u["role"], "myzone_disconnected", u["id"], {})
    return {"ok": True}


# ============================ Photos ============================
# A profile picture, or an event banner a coach adds.

class UploadSignIn(BaseModel):
    kind: str                              # "avatar", "event" or "machine"


@api.get("/media/status")
async def media_status(u: dict = Depends(current_user)):
    return {**media.status(), "can_post_photos": media.configured()}


@api.post("/media/sign")
async def media_sign(body: UploadSignIn, u: dict = Depends(current_user)):
    """A one-shot signed upload. The file goes to Cloudinary, never through us."""
    import uuid
    if body.kind == "avatar":
        folder = media.FOLDER_AVATAR       # avatars are fine at any age
    elif body.kind == "event":
        # Events go to every member's dashboard, so only staff may add one.
        if u.get("role") not in STAFF_ROLES:
            raise HTTPException(403, "Only coaches can add event photos")
        folder = media.FOLDER_EVENT
    elif body.kind == "machine":
        # A machine photo is shown to every member, so only staff may set one.
        if u.get("role") not in STAFF_ROLES:
            raise HTTPException(403, "Only coaches can add machine photos")
        folder = media.FOLDER_MACHINE
    else:
        raise HTTPException(400, "Unknown upload kind")
    return media.sign_upload(folder, f"{u['id']}_{uuid.uuid4().hex[:8]}")


class AvatarIn(BaseModel):
    photo_url: str


@api.post("/member/avatar")
async def set_avatar(body: AvatarIn, u: dict = Depends(current_user)):
    if not media.valid_url(body.photo_url):
        raise HTTPException(400, "That image link is not one of ours")
    await db.users.update_one({"id": u["id"]}, {"$set": {"avatar": body.photo_url}})
    return {"ok": True, "avatar": body.photo_url}


@api.delete("/member/avatar")
async def clear_avatar(u: dict = Depends(current_user)):
    await db.users.update_one({"id": u["id"]}, {"$set": {"avatar": None}})
    return {"ok": True}


# ============================ Account deletion ============================
# App Store guideline 5.1.1(v): an app that creates accounts must let people
# delete the account and its data from inside the app. Everything personal goes;
# see the comments below for the two things that deliberately do not.

# Every collection that stores rows against a member.
MEMBER_DATA_COLLECTIONS = [
    "ai_alerts", "ai_messages", "ai_nudges", "assessment_reports", "assessments",
    "boxing_logs", "checkins", "habit_logs", "health_logs", "hyrox_logs",
    "messages", "nutrition_daily", "recovery_daily", "recovery_logs",
    "recovery_weekly", "shared_reports", "workout_logs", "whatsapp_messages",
    "coach_messages",
]


class DeleteAccountIn(BaseModel):
    confirm: str                      # must be the literal "DELETE"
    password: str | None = None       # required when the account has one


@api.delete("/member/account")
async def delete_account(body: DeleteAccountIn, u: dict = Depends(current_user)):
    if body.confirm != "DELETE":
        raise HTTPException(400, 'Type DELETE to confirm')

    # Password accounts must re-authenticate. Google accounts have no password,
    # so the typed confirmation is the only gate available for them.
    if u.get("hashed_password"):
        if not body.password or not verify_password(body.password, u["hashed_password"]):
            raise HTTPException(403, "That password is not correct")

    return await _purge_member(u)


async def _purge_member(u: dict) -> dict:
    """Delete an account and everything personal attached to it.

    Shared by the member's own Delete Account and by an admin removing someone,
    so the two can never drift into deleting different things.
    """
    uid = u["id"]

    # Keeping a live access token for an account that no longer exists would mean
    # we could still read their belt data after they left.
    mz = await db.myzone_accounts.find_one({"member_id": uid}, NO_ID)
    if mz and mz.get("access_token"):
        try:
            await myzone.revoke(mz["access_token"])
        except Exception:
            logger.warning("myzone revoke failed during account deletion")
    await db.myzone_accounts.delete_many({"member_id": uid})
    await db.myzone_pkce.delete_many({"member_id": uid})

    # Apple requires apps offering Sign in with Apple to revoke the account's
    # tokens on deletion, which also removes the app from their Apple ID settings.
    if u.get("apple_refresh_token"):
        await apple_auth.revoke(u["apple_refresh_token"])

    # Strava was removed, but rows written while it existed still have to go.
    await db.strava_accounts.delete_many({"member_id": uid})

    deleted = {}
    for name in MEMBER_DATA_COLLECTIONS:
        res = await db[name].delete_many({"member_id": uid})
        if res.deleted_count:
            deleted[name] = res.deleted_count

    # Anything left from the community feed, which the app no longer has.
    for name, field in (("community_messages", "author_id"),
                        ("content_reports", "reporter_id"), ("content_reports", "author_id")):
        res = await db[name].delete_many({field: uid})
        if res.deleted_count:
            deleted[name] = deleted.get(name, 0) + res.deleted_count

    # The audit trail is kept on purpose - it is the record of what staff did,
    # and it must survive the subject leaving. It holds ids, not personal detail.
    await audit(uid, u.get("role", "member"), "account_deleted", uid,
                {"collections": deleted})

    await db.users.delete_one({"id": uid})
    logger.info("account deleted: %s", uid)
    return {"ok": True, "deleted": deleted}


class RemoveMemberIn(BaseModel):
    confirm: str                      # must be the literal "REMOVE"


@api.delete("/admin/members/{member_id}")
async def admin_remove_member(member_id: str, body: RemoveMemberIn,
                              u: dict = Depends(require_roles("admin"))):
    """Remove a member's account and their data.

    Admin only, and members only: staff accounts are not removable here, or a
    mis-tap could delete the account holding the keys to everything. Deleting
    your own account is the member's own Delete Account, not this.
    """
    if body.confirm != "REMOVE":
        raise HTTPException(400, 'Type REMOVE to confirm')
    if member_id == u["id"]:
        raise HTTPException(400, "Use Delete Account in your profile to remove your own account")

    target = await db.users.find_one({"id": member_id}, NO_ID)
    if not target:
        raise HTTPException(404, "Member not found")
    if target.get("role") in STAFF_ROLES:
        raise HTTPException(403, "Coach and admin accounts cannot be removed here")

    result = await _purge_member(target)
    await audit(u["id"], u["role"], "member_removed", member_id,
                {"email": target.get("email"), "name": target.get("name")})
    return {**result, "removed": {"id": member_id, "name": target.get("name"),
                                  "email": target.get("email")}}


# ============================ App wiring ============================
# ============================ Legal documents ============================
# Served rather than bundled, so wording can be revised without an app release.
# The public HTML routes sit outside /api because Apple and Google both require
# a privacy policy at a URL that opens in a browser with no account.


@api.get("/legal")
async def legal_index():
    return {"documents": legal.index(), "version": legal.VERSION}


@api.get("/legal/{slug}")
async def legal_document(slug: str):
    doc = legal.get(slug)
    if not doc:
        raise HTTPException(404, "No such document")
    return doc


@app.get("/legal/{slug}", include_in_schema=False)
async def legal_page(slug: str):
    from fastapi.responses import HTMLResponse
    html = legal.as_html(slug)
    if not html:
        raise HTTPException(404, "No such document")
    return HTMLResponse(html)


@app.get("/legal", include_in_schema=False)
async def legal_pages():
    """Store reviewers land here as often as on a specific document."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/legal/privacy")


app.include_router(api)
# Auth is a Bearer header, never a cookie, so credentials must be off: pairing
# allow_credentials with "*" is rejected by browsers and would let any origin
# make credentialed requests if a client ever opted in. Origins stay open by
# default because native apps send no Origin at all; set CORS_ORIGINS to a
# comma-separated list to lock the web build down to known hosts.
_cors = os.environ.get("CORS_ORIGINS", "*")
app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=["*"] if _cors.strip() == "*" else [o.strip() for o in _cors.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _startup():
    await db.users.create_index("email", unique=True)
    # The webhook looks messages up by WhatsApp id on every receipt and reply.
    await db.coach_messages.create_index("wamid", sparse=True)
    # Connection diagnostics are useful for days, not forever.
    await db.oauth_attempts.create_index("at", expireAfterSeconds=30 * 24 * 3600)
    await db.rate_limits.create_index("at", expireAfterSeconds=24 * 3600)
    await db.rate_limits.create_index([("key", 1), ("at", -1)])
    await db.community_posts.create_index([("created_at", -1)])
    await db.community_comments.create_index([("post_id", 1), ("created_at", 1)])
    await db.community_reactions.create_index([("post_id", 1), ("member_id", 1)], unique=True)
    await db.coach_messages.create_index([("member_id", 1), ("created_at", -1)])
    # A send interrupted by a restart would otherwise sit at "Sending..." forever.
    await db.coach_messages.update_many({"status": "sending"}, {"$set": {"status": "queued"}})
    if STRAVA_RETIRED:
        # Idempotent: once the connections are gone this finds nothing.
        try:
            ended = await retire_strava_connections()
            if ended:
                logger.info("Strava retired: ended %d connection(s)", ended)
        except Exception as e:
            logger.error("Strava retirement did not finish: %s", e)
    await seed()
    await ensure_classes()
    # Print where this server thinks it lives, and complain loudly about the
    # settings that look fine locally and are broken in production.
    config.log_startup()
    # Messages written before coach chat was switched on go out now, in the
    # background so a long queue never holds up the server coming up.
    import asyncio
    asyncio.create_task(_deliver_queued())
    logger.info("HyperFit backend ready.")


@app.on_event("shutdown")
async def _shutdown():
    from db import client
    client.close()
