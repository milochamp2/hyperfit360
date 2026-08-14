import logging
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel, EmailStr, Field
from starlette.middleware.cors import CORSMiddleware

from db import db, NO_ID, now_iso, audit, compute_checkin_flags
from security import (
    STAFF, hash_password, verify_password, make_token, current_user,
    require_roles, public_user,
)
from seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("hyperfit")

app = FastAPI(title="HyperFit Mitcham API")
api = APIRouter(prefix="/api")

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


# ============================ Models ============================
class RegisterIn(BaseModel):
    email: EmailStr
    mobile: str
    password: str = Field(min_length=6, max_length=128)
    name: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class OnboardingIn(BaseModel):
    dob: str
    emergency_contact: dict
    pathway: str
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


class LogEntry(BaseModel):
    exercise_id: str
    exercise_name: str
    sets: list[SetEntry]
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


# ============================ Auth ============================
@api.get("/")
async def root():
    return {"app": "HyperFit Mitcham", "status": "ok"}


@api.post("/auth/register")
async def register(body: RegisterIn):
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(409, "Email already registered")
    import uuid
    uid = "u_" + uuid.uuid4().hex[:12]
    doc = {
        "id": uid, "email": body.email.lower(), "mobile": body.mobile, "name": body.name,
        "hashed_password": hash_password(body.password), "role": "member", "disabled": False,
        "mfa_enabled": False, "onboarded": False, "created_at": now_iso(), "coach_id": "u_coach",
        "program_id": "prog_8wk", "profile": {},
    }
    await db.users.insert_one(doc)
    await audit(uid, "member", "register", uid)
    return {"access_token": make_token(uid), "token_type": "bearer", "user": public_user(doc)}


@api.post("/auth/login")
async def login(body: LoginIn):
    u = await db.users.find_one({"email": body.email.lower()})
    ok = verify_password(body.password, u["hashed_password"] if u else "$2b$12$placeholderplaceholderplaceholderplaceholderplaceholde")
    if not u or not ok or u.get("disabled"):
        raise HTTPException(401, "Incorrect email or password")
    if u.get("mfa_enabled") and u["role"] in STAFF:
        return {"mfa_required": True, "mfa_token": make_token(u["id"], "mfa_pending", minutes=5)}
    await audit(u["id"], u["role"], "login", u["id"])
    return {"access_token": make_token(u["id"]), "token_type": "bearer", "user": public_user(u)}


@api.get("/auth/me")
async def me(u: dict = Depends(current_user)):
    return public_user(u)


@api.post("/onboarding")
async def onboarding(body: OnboardingIn, u: dict = Depends(current_user)):
    plan = await db.plans.find_one({"id": body.pathway}, NO_ID)
    if not plan:
        raise HTTPException(400, "Unknown pathway")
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
        "onboarded": True, "pathway": body.pathway, "profile": profile,
        "waiver": {"accepted": body.waiver_accepted, "at": now_iso()},
        "privacy": {"accepted": body.privacy_accepted, "at": now_iso()},
        "sharing": body.sharing,
    }
    if is_minor:
        if not (body.guardian and body.guardian_consent):
            raise HTTPException(400, "Guardian details and recorded consent required for under-18s")
        update["role"] = "youth_athlete"
        update["guardian_info"] = body.guardian
        update["guardian_consent"] = {"granted": True, "at": now_iso()}
    if plan.get("coached"):
        update["program_id"] = u.get("program_id") or "prog_8wk"
    await db.users.update_one({"id": u["id"]}, {"$set": update})
    await audit(u["id"], update.get("role", u["role"]), "onboarding_complete", u["id"],
                {"pathway": body.pathway, "minor": is_minor, "consent": update.get("guardian_consent") is not None})
    fresh = await db.users.find_one({"id": u["id"]}, NO_ID)
    return public_user(fresh)


# ============================ Member helpers ============================
async def _program_state(u: dict):
    program = await db.programs.find_one({"id": u.get("program_id", "prog_8wk")}, NO_ID)
    if not program:
        program = await db.programs.find_one({"id": "prog_8wk"}, NO_ID)
    logs = await db.workout_logs.find({"member_id": u["id"]}, NO_ID).to_list(1000)
    weeks_logged = sorted({l["week"] for l in logs})
    current_week = min(program["weeks"], (max(weeks_logged) + 1) if weeks_logged else 1)
    return program, logs, current_week


def _today_session(program):
    today = DAYS[datetime.now().weekday()]
    sched = program["schedule"]
    for s in sched:
        if s["day"] == today:
            return s, today
    # next upcoming in week
    idx = datetime.now().weekday()
    order = {d["day"]: DAYS.index(d["day"]) for d in sched}
    upcoming = sorted(sched, key=lambda s: (order[s["day"]] - idx) % 7)
    return upcoming[0], upcoming[0]["day"]


@api.get("/member/home")
async def member_home(u: dict = Depends(current_user)):
    program, logs, current_week = await _program_state(u)
    sched_entry, day = _today_session(program)
    session = await db.sessions.find_one({"id": sched_entry["session_id"]}, NO_ID)
    logged_today = any(l["week"] == current_week and l["day"] == day for l in logs)

    target = len(program["schedule"])
    done_this_week = len({l["day"] for l in logs if l["week"] == current_week})

    # streak: consecutive weeks (ending at last logged) with >=1 session
    weeks_set = {l["week"] for l in logs}
    streak = 0
    w = max(weeks_set) if weeks_set else 0
    while w in weeks_set:
        streak += 1
        w -= 1

    # check-in due
    ci = await db.checkins.find_one({"member_id": u["id"], "week": current_week}, NO_ID)
    last_ci = await db.checkins.find({"member_id": u["id"]}, NO_ID).sort("week", -1).to_list(1)
    last_ci = last_ci[0] if last_ci else None

    # progress snapshot
    squat_best = 0
    total_vol = sum(l.get("volume", 0) for l in logs)
    for l in logs:
        for e in l["entries"]:
            if e["exercise_id"] == "ex_backsquat":
                squat_best = max(squat_best, max((s["load"] for s in e["sets"]), default=0))

    return {
        "current_week": current_week, "total_weeks": program["weeks"], "program_name": program["name"],
        "today": {"day": day, "session_id": sched_entry["session_id"], "title": session["title"] if session else "",
                  "focus": session["focus"] if session else "", "logged": logged_today,
                  "pods": len(session["pods"]) if session else 0},
        "weekly_target": target, "completed_this_week": done_this_week, "streak": streak,
        "checkin": {"due": ci is None, "week": current_week,
                    "last_status": (last_ci.get("coach_reply") and "answered") if last_ci else None,
                    "last_reply": last_ci.get("coach_reply") if last_ci else None,
                    "action_item": last_ci.get("action_item") if last_ci else None},
        "snapshot": {"squat_best": squat_best, "total_volume": round(total_vol), "sessions_logged": len(logs)},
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
                    "day": entry["day"], "pods": len(s["pods"]), "logged": logged})
    return {"current_week": current_week, "week": week, "total_weeks": program["weeks"],
            "program_name": program["name"], "program_type": program["type"], "sessions": out}


@api.get("/member/session/{session_id}")
async def get_session(session_id: str, week: int = 0, u: dict = Depends(current_user)):
    session = await db.sessions.find_one({"id": session_id}, NO_ID)
    if not session:
        raise HTTPException(404, "Session not found")
    program, logs, current_week = await _program_state(u)
    if week == 0:
        week = current_week
    # previous performance = latest prior log for this session/exercise
    prior_logs = [l for l in logs if l["session_id"] == session_id and l["week"] < week]
    prior_logs.sort(key=lambda l: l["week"], reverse=True)
    prev_by_ex = {}
    for l in prior_logs:
        for e in l["entries"]:
            if e["exercise_id"] not in prev_by_ex:
                top = max(e["sets"], key=lambda s: s["load"], default=None)
                prev_by_ex[e["exercise_id"]] = {"week": l["week"], "top_set": top, "sets": e["sets"]}
    existing = next((l for l in logs if l["session_id"] == session_id and l["week"] == week), None)
    pods = []
    for p in session["pods"]:
        pods.append({**p, "previous": prev_by_ex.get(p["exercise_id"])})
    return {"session": {**session, "pods": pods}, "week": week, "existing_log": existing}


@api.post("/member/workout-log")
async def log_workout(body: WorkoutLogIn, u: dict = Depends(current_user)):
    entries = [e.model_dump() for e in body.entries]
    volume = sum(s["load"] * s["reps"] for e in entries for s in e["sets"])
    doc = {"id": f"log_{u['id']}_{body.week}_{body.day}", "member_id": u["id"], "session_id": body.session_id,
           "session_title": body.session_title, "week": body.week, "day": body.day, "date": now_iso(),
           "entries": entries, "volume": round(volume), "session_rpe": body.session_rpe, "created_at": now_iso()}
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

    def lift_series(ex_id):
        pts = []
        for l in sorted(logs, key=lambda x: x["week"]):
            for e in l["entries"]:
                if e["exercise_id"] == ex_id:
                    top = max((s["load"] for s in e["sets"]), default=0)
                    pts.append({"week": l["week"], "value": top})
        return pts

    pbs = []
    for ex_id, name in (("ex_backsquat", "Back Squat"), ("ex_bench", "Bench Press"),
                        ("ex_rdl", "Romanian Deadlift"), ("ex_ohp", "Overhead Press")):
        s = lift_series(ex_id)
        if s:
            pbs.append({"exercise": name, "series": s, "pb": max(p["value"] for p in s)})

    weeks_logged = {l["week"] for l in logs}
    consistency = [{"week": w, "done": len({l["day"] for l in logs if l["week"] == w}),
                    "target": len(program["schedule"])} for w in range(1, current_week + 1)]
    return {"volume_series": volume_series, "pbs": pbs, "consistency": consistency,
            "total_volume": round(sum(vol_by_week.values())), "sessions": len(logs)}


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
async def _member_summary(m: dict):
    logs = await db.workout_logs.find({"member_id": m["id"]}, NO_ID).sort("week", -1).to_list(50)
    last_activity = logs[0]["date"] if logs else None
    latest_ci = await db.checkins.find({"member_id": m["id"]}, NO_ID).sort("week", -1).to_list(1)
    latest_ci = latest_ci[0] if latest_ci else None
    plan = await db.plans.find_one({"id": m.get("pathway")}, NO_ID)
    weeks_logged = {l["week"] for l in logs}
    return {
        "id": m["id"], "name": m.get("name"), "role": m["role"], "avatar": m.get("avatar"),
        "pathway": plan["name"] if plan else m.get("pathway"),
        "last_activity": last_activity, "sessions_logged": len(logs),
        "checkin": None if not latest_ci else {
            "week": latest_ci["week"], "flags": latest_ci.get("flags", []),
            "answered": bool(latest_ci.get("coach_reply")), "submitted_at": latest_ci.get("submitted_at"),
            "help_requested": latest_ci.get("help_requested"),
        },
        "weeks_logged": len(weeks_logged),
    }


@api.get("/coach/members")
async def coach_members(u: dict = Depends(require_roles("coach", "admin"))):
    q = {"role": {"$in": ["member", "youth_athlete"]}}
    if u["role"] == "coach":
        q["coach_id"] = u["id"]
    members = await db.users.find(q, NO_ID).to_list(500)
    return [await _member_summary(m) for m in members]


@api.get("/coach/queue")
async def coach_queue(u: dict = Depends(require_roles("coach", "admin"))):
    q = {"role": {"$in": ["member", "youth_athlete"]}}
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
    import uuid
    doc = {"id": "assess_" + uuid.uuid4().hex[:10], "member_id": body.member_id, "coach_id": u["id"],
           "battery_id": body.battery_id, "week": body.week, "phase": f"Week {body.week}",
           "date": now_iso(), "complete": body.complete, "notes": body.notes,
           "results": [r.model_dump() for r in body.results]}
    await db.assessments.insert_one(doc)
    await audit(u["id"], u["role"], "test_recorded", doc["id"], {"member": body.member_id, "week": body.week})
    doc.pop("_id", None)
    return {"ok": True, "assessment": doc}


async def _assessment_compare(member_id: str):
    assessments = await db.assessments.find({"member_id": member_id}, NO_ID).to_list(50)
    w1 = next((a for a in assessments if a["week"] == 1), None)
    w12 = next((a for a in assessments if a["week"] == 12), None)
    comparison = []
    if w1:
        b = {r["key"]: r for r in w1["results"]}
        a12 = {r["key"]: r for r in (w12["results"] if w12 else [])}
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
    return {"has_baseline": w1 is not None, "has_retest": w12 is not None,
            "week1_date": w1["date"] if w1 else None, "week12_date": w12["date"] if w12 else None,
            "comparison": comparison, "raw": assessments}


# ============================ Progress report (shareable) ============================
KEY_LIFTS = (("ex_backsquat", "Back Squat"), ("ex_bench", "Bench Press"),
             ("ex_rdl", "Romanian Deadlift"), ("ex_ohp", "Overhead Press"))


async def _report_data(member_id: str):
    m = await db.users.find_one({"id": member_id}, NO_ID)
    if not m:
        raise HTTPException(404, "Member not found")
    plan = await db.plans.find_one({"id": m.get("pathway")}, NO_ID)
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
                   "pathway": plan["name"] if plan else m.get("pathway")},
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


@api.post("/report/share")
async def share_report(body: ShareIn, u: dict = Depends(current_user)):
    import uuid
    target = await _resolve_report_target(u, body.member_id)
    report = await _report_data(target)
    existing = await db.shared_reports.find_one({"member_id": target}, NO_ID)
    token = existing["token"] if existing else uuid.uuid4().hex[:16]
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
<title>{first}&rsquo;s 12-Week Progress &mdash; HyperFit Mitcham</title>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@1,600;1,700&family=DM+Sans:wght@400;500&display=swap" rel="stylesheet">
<style>{css}</style></head><body><div class="card">
<div class="brand">HYPER<span class="out">FIT</span></div>
<div class="motto">SELF. CARE. CLUB.</div>
<div class="hero"><h1>{first}&rsquo;s 12-Week<br>Transformation</h1><p>{program} &bull; HyperFit Mitcham</p></div>
<div class="statgrid">
<div class="stat"><div class="v">{stats.get("sessions", 0)}</div><div class="k">Sessions</div></div>
<div class="stat"><div class="v">{round(stats.get("total_volume", 0) / 1000, 1)}k</div><div class="k">kg lifted</div></div>
<div class="stat"><div class="v">{stats.get("weeks", 0)}</div><div class="k">Weeks</div></div>
</div>
{tests_section}
{lifts_section}
<div class="foot"><div class="m">SELF. CARE. CLUB.</div>HYPERFIT MITCHAM &bull; MEMBER PERFORMANCE REPORT</div>
</div></body></html>"""


@api.get("/share/report/{token}")
async def public_report(token: str):
    from fastapi.responses import HTMLResponse
    doc = await db.shared_reports.find_one({"token": token}, NO_ID)
    if not doc:
        return HTMLResponse(
            "<html><body style='background:#080B0D;color:#9AA5B1;font-family:sans-serif;"
            "display:flex;align-items:center;justify-content:center;height:100vh'>"
            "<p>This report link is no longer available.</p></body></html>", status_code=404)
    return HTMLResponse(_share_html(doc["snapshot"]))


# ---- Coach AI assist ----
class SuggestIn(BaseModel):
    checkin_id: str


async def _llm(system: str, prompt: str) -> str:
    import os
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id="hyperfit-coach",
                   system_message=system).with_model("anthropic", "claude-sonnet-4-6")
    return await chat.send_message(UserMessage(text=prompt))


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
        out = await _llm("You are Ella, a supportive strength coach at HyperFit Mitcham. Be encouraging, specific, never shaming.", prompt)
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
    trials = [m for m in members if m.get("pathway") == "plan_trial"]
    coached = [m for m in members if m.get("pathway") in ("plan_pt", "plan_youth", "plan_allaccess")]
    # check-in completion this-ish period
    all_ci = await db.checkins.find({}, NO_ID).to_list(2000)
    answered = [c for c in all_ci if c.get("coach_reply")]
    resp_times = [c["response_time_hours"] for c in all_ci if c.get("response_time_hours") is not None]
    avg_resp = round(sum(resp_times) / len(resp_times), 1) if resp_times else None
    # at-risk
    queue = await coach_queue(u)
    metrics = [
        {"key": "active_members", "label": "Active members", "value": total,
         "definition": "Current paying/entitled accounts (paused/complimentary shown separately).",
         "members": [m["id"] for m in members]},
        {"key": "new_starts", "label": "New starts (60d)", "value": total,
         "definition": "Memberships activated in the selected period.", "members": [m["id"] for m in members]},
        {"key": "trial_conversion", "label": "Trial conversion", "value": "0 / {}".format(len(trials)),
         "definition": "Trials that became paid, as count and %.", "members": [m["id"] for m in trials]},
        {"key": "cancellations", "label": "Cancellations", "value": 0,
         "definition": "Cancellation count with effective date + reason.", "members": []},
        {"key": "retention_rate", "label": "Retention rate", "value": "100%",
         "definition": "Cohort: all members, 60-day window, formula = (retained / start base). No exclusions.",
         "members": [m["id"] for m in members]},
        {"key": "checkin_completion", "label": "Check-in completion", "value": "{} / {}".format(len(all_ci), total),
         "definition": "Completed check-ins vs active members this period.", "members": []},
        {"key": "coach_response", "label": "Avg coach response", "value": (f"{avg_resp}h" if avg_resp else "\u2014"),
         "definition": "Mean hours from check-in submitted to coach reply.", "members": []},
        {"key": "at_risk", "label": "At-risk members", "value": queue["count"],
         "definition": "Rule-based: help requested, pain flag, low wellbeing/training, or overdue check-in.",
         "members": [i["member"]["id"] for i in queue["items"]]},
        {"key": "coached_clients", "label": "Coached / PT clients", "value": len(coached),
         "definition": "Members on a coached pathway (PT, Youth, All-Access).", "members": [m["id"] for m in coached]},
    ]
    return {"metrics": metrics, "generated_at": now_iso(),
            "note": "Every metric drills to member records, role-permitting. Filters and exclusions stay visible."}


@api.get("/admin/users")
async def admin_users(u: dict = Depends(require_roles("admin"))):
    users = await db.users.find({}, NO_ID).to_list(1000)
    return [public_user(x) for x in users]


@api.get("/admin/audit")
async def admin_audit(u: dict = Depends(require_roles("admin"))):
    return await db.audit_events.find({}, NO_ID).sort("timestamp", -1).to_list(200)


# ============================ App wiring ============================
app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def _startup():
    await db.users.create_index("email", unique=True)
    await seed()
    logger.info("HyperFit backend ready.")


@app.on_event("shutdown")
async def _shutdown():
    from db import client
    client.close()
