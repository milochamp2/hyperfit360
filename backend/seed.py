"""Idempotent seed for HyperFit Mitcham."""
import os
from datetime import datetime, timedelta, timezone

from db import db, now_iso, compute_checkin_flags
from security import hash_password
from content import (
    active_strength_weeks,
    YOUTH_PROGRAM_ID, YOUTH_SESSIONS, YOUTH_SCHEDULE,
    HYROX_STATIONS, class_types, CLASS_SESSION_DEFS, SESSION_LOGOS,
    TWELVE_WEEK_ID, TWELVE_WEEK_SCHEDULE, TWELVE_WEEK_SESSIONS, LOWER_BODY_SESSION, UPPER_BODY_SESSION,
    HYBRID_SESSIONS, STRENGTH_P1_SESSIONS, STRENGTH_P2_SESSIONS, STRENGTH_P4_SESSIONS, STRENGTH_P5_SESSIONS,
)
from machines import MACHINES, MACHINE_EXERCISE_DOCS
from movements import MOVEMENT_DOCS

SEED_VERSION = 8


def iso_days_ago(d: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=d)).isoformat()


# ---- Static content -------------------------------------------------------
PLANS = [
    {"id": "plan_earlybird", "name": "EarlyBird", "price": 55, "cycle": "week", "currency": "AUD",
     "locked_for_life": True, "trial": False, "coached": False, "order": 1,
     "inclusions": ["24/7 gym access", "8-week Hyperfit program", "Self-tracked progression"],
     "entitlements": ["strength_self", "checkins", "classes"], "active": True,
     "note": "Foundation all-member rate. Locked for life on sign-up."},
    {"id": "plan_trial", "name": "2-Week Trial", "price": 65, "cycle": "once", "currency": "AUD",
     "locked_for_life": False, "trial": True, "trial_days": 14, "coached": False, "order": 2,
     "inclusions": ["2 weeks full access", "Intro session"], "entitlements": ["strength_self", "checkins"],
     "active": True, "note": "Converts to a paid pathway."},
    {"id": "plan_allaccess", "name": "All-Access", "price": None, "cycle": "week", "currency": "AUD",
     "locked_for_life": False, "trial": False, "coached": True, "order": 3,
     "inclusions": ["Everything in EarlyBird", "Classes", "Recovery"], "entitlements": ["strength_self", "checkins", "classes", "nutrition"],
     "active": True, "note": "Price TBC \u2014 configure before launch."},
    {"id": "plan_pt", "name": "Personal Training / Tailored", "price": None, "cycle": "package", "currency": "AUD",
     "locked_for_life": False, "trial": False, "coached": True, "order": 4,
     "inclusions": ["12-week tailored program", "Coach allocation", "Week 1 / Week 12 testing", "Reviews"],
     "entitlements": ["strength_pt", "checkins", "testing", "nutrition"], "active": True,
     "note": "PT package price TBD \u2014 configure per client."},
    {"id": "plan_youth", "name": "Youth Performance", "price": 55, "cycle": "week", "currency": "AUD",
     "locked_for_life": False, "trial": False, "coached": True, "order": 5, "age_min": 16, "age_max": 20,
     "inclusions": ["Tailored/coached pathway", "Weekly check-ins", "Week 1 / Week 12 testing"],
     "entitlements": ["strength_pt", "checkins", "testing"], "active": True,
     "note": "OPEN DECISION: does this clash with the EarlyBird $55 all-member rate? Left configurable."},
    {"id": "plan_u21", "name": "Under-21 Self-Guided", "price": 45, "cycle": "week", "currency": "AUD",
     "locked_for_life": False, "trial": False, "coached": False, "order": 6, "age_min": 16, "age_max": 20,
     "inclusions": ["Gym access", "Hyperfit program access"], "entitlements": ["strength_self"],
     "active": True, "note": "No individual coaching or weekly follow-up."},
]

LOWER_PODS = [
    ("ex_backsquat", "Back Squat", 3, "10", "3-0-1", 120, 8, "Brace hard, full depth."),
    ("ex_rdl", "Romanian Deadlift", 3, "10", "3-1-1", 120, 7, "Hinge, feel hamstrings."),
    ("ex_split", "Bulgarian Split Squat", 3, "10", "2-0-1", 90, 8, "Each leg. Control the descent."),
    ("ex_legpress", "Leg Press", 3, "10", "2-0-1", 90, 8, "Knees track over toes."),
    ("ex_lunge", "Walking Lunge", 3, "10", "2-0-1", 75, 7, "10 per leg."),
    ("ex_calf", "Standing Calf Raise", 3, "10", "2-1-1", 60, 8, "Full stretch, pause top."),
]
UPPER_PODS = [
    ("ex_bench", "Bench Press", 3, "10", "3-0-1", 120, 8, "Retract scapula, controlled."),
    ("ex_row", "Bent-over Row", 3, "10", "2-0-1", 120, 7, "Flat back, drive elbows."),
    ("ex_ohp", "Overhead Press", 3, "10", "2-0-1", 120, 8, "Squeeze glutes, no arch."),
    ("ex_pulldown", "Lat Pulldown", 3, "10", "2-1-1", 90, 8, "Chest tall, pull to collarbone."),
    ("ex_incline", "DB Incline Press", 3, "10", "2-0-1", 90, 7, "30\u00b0 bench."),
    ("ex_facepull", "Face Pull", 3, "10", "2-1-1", 60, 8, "High elbows, external rotation."),
]

TEST_BATTERIES = [
    {"id": "bat_general", "name": "Tailored General", "for": "general", "active": True, "tests": [
        {"key": "squat_1rm", "name": "Back Squat 1RM", "category": "strength", "unit": "kg", "direction": "up"},
        {"key": "bench_1rm", "name": "Bench Press 1RM", "category": "strength", "unit": "kg", "direction": "up"},
        {"key": "row_2k", "name": "2km Row", "category": "conditioning", "unit": "sec", "direction": "down"},
        {"key": "wellbeing", "name": "Wellbeing Score", "category": "wellbeing", "unit": "/25", "direction": "up"},
    ]},
    {"id": "bat_footballer", "name": "Footballer", "for": "footballer", "active": True, "tests": [
        {"key": "sprint_20m", "name": "20m Sprint", "category": "speed", "unit": "sec", "direction": "down"},
        {"key": "cmj", "name": "Countermovement Jump", "category": "power", "unit": "cm", "direction": "up"},
        {"key": "agility_505", "name": "505 Agility", "category": "sport", "unit": "sec", "direction": "down"},
        {"key": "yoyo", "name": "Yo-Yo Test", "category": "conditioning", "unit": "level", "direction": "up"},
    ]},
]


async def seed():
    meta = await db.meta.find_one({"_id": "seed"})
    if meta and meta.get("version") == SEED_VERSION:
        return

    # App content: regenerated from content.py every time, so resetting it is safe.
    CONTENT = ("plans", "programs", "sessions", "exercises", "test_batteries", "announcements")

    # Everything members create. Wiping this in production would delete the whole
    # membership and its training history on a SEED_VERSION bump, so it only
    # happens when explicitly allowed - set SEED_ALLOW_WIPE=1 for a dev database.
    MEMBER_DATA = ("users", "workout_logs", "checkins", "assessments", "audit_events",
                   "access_codes", "hyrox_logs", "habit_logs", "messages",
                   "recovery_logs", "ai_messages")

    for c in CONTENT:
        await db[c].delete_many({})

    if os.environ.get("SEED_ALLOW_WIPE") == "1":
        for c in MEMBER_DATA:
            await db[c].delete_many({})
    else:
        print("seed: member data preserved (set SEED_ALLOW_WIPE=1 to reset it)")

    # Plans
    await db.plans.insert_many(PLANS)

    # Exercises library
    exercises = []
    for pid, name, *_ in LOWER_PODS:
        exercises.append({"id": pid, "name": name, "category": "lower", "cues": "See coaching notes.",
                          "video": None, "alternatives": []})
    for pid, name, *_ in UPPER_PODS:
        exercises.append({"id": pid, "name": name, "category": "upper", "cues": "See coaching notes.",
                          "video": None, "alternatives": []})
    await db.exercises.insert_many(exercises)

    # 5-week strength block + Tue Lower / Thu Upper six-pod sessions
    program = {"id": "prog_8wk", "name": "Hyperfit Strength \u2013 Block A", "type": "self_guided",
               "weeks": 5, "coach_id": "u_coach", "member_id": None, "active": True,
               "schedule": [{"day": "tuesday", "session_id": "sess_lower"},
                            {"day": "thursday", "session_id": "sess_upper"}]}
    await db.programs.insert_one(program)

    def build_pods(pods):
        out = []
        for i, (pid, name, sets, reps, tempo, rest, rpe, note) in enumerate(pods, 1):
            out.append({"pod": i, "exercise_id": pid, "exercise_name": name, "sets": sets,
                        "reps": reps, "tempo": tempo, "rest_sec": rest, "target_rpe": rpe, "notes": note})
        return out

    await db.sessions.insert_many([
        {"id": "sess_lower", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
         "focus": "Squat \u2022 Hinge \u2022 Unilateral", "pods": build_pods(LOWER_PODS)},
        {"id": "sess_upper", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
         "focus": "Push \u2022 Pull \u2022 Press", "pods": build_pods(UPPER_PODS)},
    ])

    await db.test_batteries.insert_many(TEST_BATTERIES)

    # Users
    def mk(uid, email, name, role, **kw):
        base = {"id": uid, "email": email, "name": name, "role": role,
                "hashed_password": hash_password(kw.pop("pw", "Hyperfit#1")),
                "mobile": kw.pop("mobile", "+61400000000"), "disabled": False,
                "mfa_enabled": role in ("coach", "admin") and kw.pop("mfa", False),
                "onboarded": kw.pop("onboarded", True), "created_at": iso_days_ago(kw.pop("age_days", 60)),
                "avatar": kw.pop("avatar", None),
                "app_unlocked": kw.pop("app_unlocked", True),
                "unlocked_programs": kw.pop("unlocked_programs", []),
                "twelve_week_enrolled": kw.pop("twelve_week_enrolled", False)}
        base.update(kw)
        return base

    # Upsert rather than insert: when member data is preserved the admin already
    # exists, and insert_many would collide with the unique email index.
    admin = mk("u_admin", "admin@hyperfit.com.au", "Hyperfit Admin", "admin", pw="Hyperfit9#", mfa=False)
    existing = await db.users.find_one({"email": admin["email"]})
    if existing:
        # Never reset a live admin's password on a redeploy.
        admin.pop("hashed_password", None)
        await db.users.update_one({"email": admin["email"]}, {"$set": admin})
    else:
        await db.users.insert_one(admin)

    # HYROX simulation program (stations from content.py; open to all members)
    await db.programs.insert_one({
        "id": "prog_hyrox", "name": "HYROX Simulation", "type": "hyrox", "weeks": 12,
        "coach_id": "u_admin", "member_id": None, "active": True, "open_to_all": True,
        "description": "HYROX simulation: 7 stations and 8 runs. Week 1 = 3:00 for every leg, +10s each week, Week 12 = 4:50.",
        "stations": HYROX_STATIONS,
    })

    # Go-live: no demo members, activity, messages, reports or access codes.
    # Members self-register and unlock with an admin-generated access code.
    await db.meta.update_one({"_id": "seed"}, {"$set": {"version": SEED_VERSION, "at": now_iso()}}, upsert=True)
    return
    # ---- demo data below intentionally skipped for launch (unreachable) ----
    # A tailored 12-week PT program for Ava
    await db.programs.insert_one({"id": "prog_pt_ava", "name": "Ava \u2013 12-Week Tailored", "type": "pt",
                                  "weeks": 12, "coach_id": "u_coach", "member_id": "u_ava", "active": True,
                                  "start_date": iso_days_ago(21), "phase": "Phase 1 \u2013 Base",
                                  "schedule": [{"day": "tuesday", "session_id": "sess_lower"},
                                               {"day": "thursday", "session_id": "sess_upper"}]})

    # Demo member workout logs across 4 weeks (progressive) for charts
    base_loads = {"ex_backsquat": 80, "ex_rdl": 70, "ex_split": 20, "ex_legpress": 120, "ex_lunge": 16, "ex_calf": 40,
                  "ex_bench": 60, "ex_row": 55, "ex_ohp": 35, "ex_pulldown": 50, "ex_incline": 22, "ex_facepull": 20}
    logs = []
    for wk in range(1, 5):
        for day, sess, pods in (("tuesday", "sess_lower", LOWER_PODS), ("thursday", "sess_upper", UPPER_PODS)):
            entries = []
            for pid, name, sets, reps, *_ in pods:
                load = base_loads[pid] + (wk - 1) * 2.5
                rep_n = int(reps)
                entries.append({"exercise_id": pid, "exercise_name": name,
                                "sets": [{"load": load, "reps": rep_n, "rpe": 7 + (0 if s < sets - 1 else 1)} for s in range(sets)],
                                "completed": True, "substitution": None, "pain_flag": False, "notes": None})
            vol = sum(s["load"] * s["reps"] for e in entries for s in e["sets"])
            days_ago = (4 - wk) * 7 + (5 if day == "tuesday" else 3)
            logs.append({"id": f"log_{wk}_{day}", "member_id": "u_member", "session_id": sess,
                         "session_title": "Lower Body" if day == "tuesday" else "Upper Body",
                         "week": wk, "day": day, "date": iso_days_ago(days_ago), "entries": entries,
                         "volume": round(vol), "session_rpe": 8, "created_at": iso_days_ago(days_ago)})
    await db.workout_logs.insert_many(logs)

    # Check-ins (drive the at-risk queue)
    def checkin(uid, week, training, energy, sleep, stress, nutrition, win, barrier,
                help_req=False, help_msg=None, soreness=None, days=2, replied=False):
        c = {"id": f"ci_{uid}_{week}", "member_id": uid, "week": week, "training_pct": training,
             "energy": energy, "sleep": sleep, "stress": stress, "nutrition": nutrition,
             "soreness": soreness or {"area": None, "severity": 0}, "weekly_win": win,
             "main_barrier": barrier, "help_requested": help_req, "help_message": help_msg,
             "status": "submitted", "submitted_at": iso_days_ago(days),
             "coach_reply": None, "action_item": None, "responded_at": None, "response_time_hours": None}
        c["flags"] = compute_checkin_flags(c)
        if replied:
            c["coach_reply"] = "Great work this week \u2013 keep the momentum."
            c["action_item"] = "Add 2.5kg to squat next Tuesday."
            c["responded_at"] = iso_days_ago(days - 1)
            c["response_time_hours"] = 20
        return c

    checkins = [
        checkin("u_member", 4, 100, 4, 4, 3, 4, "Squat PB!", "Time on Thursdays", days=2, replied=True),
        checkin("u_member", 3, 100, 4, 3, 3, 3, "Consistent week", "Late nights", days=9, replied=True),
        checkin("u_jordan", 4, 40, 2, 2, 4, 3, "Made it to one session", "Work travel + poor sleep",
                help_req=True, help_msg="Struggling to fit training in, can we talk?", days=1),
        checkin("u_mia", 4, 80, 3, 3, 3, 3, "Hit all lifts", "Shoulder niggle on press",
                soreness={"area": "Left shoulder", "severity": 3}, days=1),
        checkin("u_liam", 4, 45, 3, 3, 3, 2, "Showed up", "Motivation dipping", days=2),
        checkin("u_sophie", 4, 100, 5, 4, 2, 4, "Deadlift felt strong", "None really", days=3, replied=True),
        checkin("u_noah", 4, 90, 4, 4, 2, 3, "Faster on 20m sprint", "School exams", days=2),
    ]
    for c in checkins:
        await db.checkins.insert_one(c)

    # Week 1 baseline assessment for PT client Ava
    await db.assessments.insert_one({
        "id": "assess_ava_w1", "member_id": "u_ava", "coach_id": "u_coach", "battery_id": "bat_general",
        "week": 1, "phase": "Week 1", "date": iso_days_ago(21), "complete": True,
        "results": [{"key": "squat_1rm", "name": "Back Squat 1RM", "unit": "kg", "value": 70},
                    {"key": "bench_1rm", "name": "Bench Press 1RM", "unit": "kg", "value": 45},
                    {"key": "row_2k", "name": "2km Row", "unit": "sec", "value": 512},
                    {"key": "wellbeing", "name": "Wellbeing Score", "unit": "/25", "value": 17}],
        "notes": "Solid base. Focus on squat depth and pressing volume.",
    })

    # Week 12 retest for Ava (drives the shareable Week 1 -> Week 12 report)
    await db.assessments.insert_one({
        "id": "assess_ava_w12", "member_id": "u_ava", "coach_id": "u_coach", "battery_id": "bat_general",
        "week": 12, "phase": "Week 12", "date": iso_days_ago(1), "complete": True,
        "results": [{"key": "squat_1rm", "name": "Back Squat 1RM", "unit": "kg", "value": 92.5},
                    {"key": "bench_1rm", "name": "Bench Press 1RM", "unit": "kg", "value": 57.5},
                    {"key": "row_2k", "name": "2km Row", "unit": "sec", "value": 478},
                    {"key": "wellbeing", "name": "Wellbeing Score", "unit": "/25", "value": 21}],
        "notes": "Outstanding block. Squat +32%, row PB. Ready for Phase 2.",
    })

    # Week 1 + Week 12 testing for demo member Sam so the member report demos fully
    await db.assessments.insert_many([
        {"id": "assess_sam_w1", "member_id": "u_member", "coach_id": "u_coach", "battery_id": "bat_general",
         "week": 1, "phase": "Week 1", "date": iso_days_ago(28), "complete": True,
         "results": [{"key": "squat_1rm", "name": "Back Squat 1RM", "unit": "kg", "value": 80},
                     {"key": "bench_1rm", "name": "Bench Press 1RM", "unit": "kg", "value": 60},
                     {"key": "row_2k", "name": "2km Row", "unit": "sec", "value": 505},
                     {"key": "wellbeing", "name": "Wellbeing Score", "unit": "/25", "value": 16}],
         "notes": "Baseline testing."},
        {"id": "assess_sam_w12", "member_id": "u_member", "coach_id": "u_coach", "battery_id": "bat_general",
         "week": 12, "phase": "Week 12", "date": iso_days_ago(1), "complete": True,
         "results": [{"key": "squat_1rm", "name": "Back Squat 1RM", "unit": "kg", "value": 100},
                     {"key": "bench_1rm", "name": "Bench Press 1RM", "unit": "kg", "value": 72.5},
                     {"key": "row_2k", "name": "2km Row", "unit": "sec", "value": 468},
                     {"key": "wellbeing", "name": "Wellbeing Score", "unit": "/25", "value": 22}],
         "notes": "Retest. Big jumps across the board."},
    ])

    await db.announcements.insert_many([
        {"id": "ann_1", "title": "New Block A starts Tuesday", "body": "Fresh 8-week Lower/Upper block. Log every set.",
         "date": iso_days_ago(1), "audience": "all"},
        {"id": "ann_2", "title": "Recovery hub open Saturdays", "body": "Book with Jarrod for mobility + recovery.",
         "date": iso_days_ago(4), "audience": "all"},
    ])

    # HYROX 12-week simulation program (open to all members)
    await db.programs.insert_one({
        "id": "prog_hyrox", "name": "HYROX Simulation", "type": "hyrox", "weeks": 12,
        "coach_id": "u_coach", "member_id": None, "active": True, "open_to_all": True,
        "description": "HYROX simulation: 7 stations and 8 runs. Week 1 = 3:00 for every leg, +10s each week, Week 12 = 4:50.",
        "stations": HYROX_STATIONS,
    })

    # Demo HYROX logs for Sam (weeks 1-3) so the progress view demos fully
    def hyrox_val(station, wk):
        base = {"run": 620, "distance": 210, "reps": 42}[station["type"]]
        # runs & ergs improve with distance; reps improve; scaled by week
        return round(base + (wk - 1) * (18 if station["type"] == "run" else 10 if station["type"] == "distance" else 3))

    hlogs = []
    for wk in range(1, 4):
        entries = [{"n": s["n"], "name": s["name"], "type": s["type"], "unit": s["unit"],
                    "value": hyrox_val(s, wk)} for s in HYROX_STATIONS]
        hlogs.append({"id": f"hyrox_u_member_{wk}", "member_id": "u_member", "program_id": "prog_hyrox",
                      "week": wk, "entries": entries, "date": iso_days_ago((3 - wk) * 7 + 2),
                      "created_at": iso_days_ago((3 - wk) * 7 + 2)})
    await db.hyrox_logs.insert_many(hlogs)

    # Demo access codes (admin-generated). App-unlock + a HYROX program unlock.
    await db.access_codes.insert_many([
        {"id": "code_app_demo", "code": "HYPER-2026", "type": "app", "program_id": None,
         "label": "Member welcome code", "reusable": True, "member_id": None,
         "active": True, "used_by": [], "created_by": "u_admin", "created_at": now_iso()},
        {"id": "code_prog_hyrox", "code": "HYROX-GO", "type": "program", "program_id": "prog_hyrox",
         "label": "HYROX simulation unlock", "reusable": True, "member_id": None,
         "active": True, "used_by": [], "created_by": "u_admin", "created_at": now_iso()},
    ])

    await db.meta.update_one({"_id": "seed"}, {"$set": {"version": SEED_VERSION, "at": now_iso()}}, upsert=True)



# ============================ Non-destructive class migration ============================
def _build_class_pods(pods):
    out = []
    for i, (pid, name, machines) in enumerate(pods, 1):
        pod = {"pod": i, "exercise_id": pid, "exercise_name": name, "sets": 3,
               "reps": "10", "tempo": "2-0-1", "rest_sec": 90, "target_rpe": 8,
               "notes": "3 working sets of 10 reps."}
        if machines and machines > 1:
            pod["machines"] = [f"Machine {n}" for n in range(1, machines + 1)]
        out.append(pod)
    return out


async def ensure_machines():
    """Idempotent: the floor's machines and every exercise they support.

    Separate from the club's program exercises. These are what a member picks
    from when they build their own program, so a fix to a setup note or a rep
    range should reach them on the next deploy without a reseed.

    `verified` is written only on insert. A coach confirming a conditional
    exercise on the floor is a fact about the gym, not about this file, and a
    deploy must not undo it.
    """
    for m in MACHINES:
        await db.machines.update_one({"id": m["id"]}, {"$set": m}, upsert=True)

    # The free-weight and bodyweight movements that the boards only ever show
    # inside a pair, so each can be chosen on its own.
    for doc in MOVEMENT_DOCS:
        await db.exercises.update_one({"id": doc["id"]}, {"$set": dict(doc)}, upsert=True)

    for doc in MACHINE_EXERCISE_DOCS:
        d = dict(doc)
        verified = d.pop("verified")
        await db.exercises.update_one(
            {"id": d["id"]},
            {"$set": d, "$setOnInsert": {"verified": verified}},
            upsert=True)


async def ensure_classes():
    """Idempotent: upsert class programs, sessions and their exercises.
    NEVER touches users or workout logs."""
    await ensure_machines()
    exercises = {}
    for sid, (title, focus, category, pods) in CLASS_SESSION_DEFS.items():
        for pid, name, _m in pods:
            exercises[pid] = {"id": pid, "name": name, "category": category,
                              "cues": "See coaching notes.", "video": None, "alternatives": []}
        session = {"id": sid, "program_id": f"prog_{category}", "day": "flex",
                   "title": title, "focus": focus, "category": category,
                   "logo": SESSION_LOGOS.get(sid),
                   "pods": _build_class_pods(pods)}
        await db.sessions.replace_one({"id": sid}, session, upsert=True)
    # Boxing restructured into 5 Hyper Chamber sessions — remove retired session docs.
    await db.sessions.delete_many({"id": {"$in": ["sess_boxing_a", "sess_boxing_b"]}})
    for ex in exercises.values():
        await db.exercises.update_one({"id": ex["id"]}, {"$setOnInsert": ex}, upsert=True)

    # Engine retired — drop its program, sessions and class exercises so it stops
    # appearing for members who were seeded before it was removed.
    await db.programs.delete_many({"id": "prog_engine"})
    await db.sessions.delete_many({"id": {"$in": ["sess_engine_a", "sess_engine_b"]}})
    await db.exercises.delete_many({"id": {"$regex": "^ex_eng_"}})

    # Retired class docs: Boxing is no longer tracked, and the old Hybrid A/B
    # sessions were replaced by Hybrid Core, Power and X below.
    await db.programs.delete_many({"id": {"$in": ["prog_hybrid", "prog_boxing"]}})
    await db.sessions.delete_many({"id": {"$in": ["sess_hybrid_a", "sess_hybrid_b"]}})

    # ---- Hybrid Core, Power and X (non-destructive: sessions only, never logs) ----
    for sess in HYBRID_SESSIONS:
        await db.sessions.replace_one({"id": sess["id"]}, dict(sess), upsert=True)
        for p in sess["pods"]:
            await db.exercises.update_one({"id": p["exercise_id"]}, {"$setOnInsert": {
                "id": p["exercise_id"], "name": p["exercise_name"], "category": "hybrid",
                "cues": p.get("notes", "See coaching notes."), "video": None, "alternatives": []}},
                upsert=True)

    # ---- Strength Lab · Programs #1, #2, #4 and #5: the club's other blocks, alongside #3 ----
    for sess in STRENGTH_P1_SESSIONS + STRENGTH_P2_SESSIONS + STRENGTH_P4_SESSIONS + STRENGTH_P5_SESSIONS:
        await db.sessions.replace_one({"id": sess["id"]}, dict(sess), upsert=True)
        cat = "lower" if "lower" in sess["id"] else "upper"
        for p in sess["pods"]:
            await db.exercises.update_one({"id": p["exercise_id"]}, {"$setOnInsert": {
                "id": p["exercise_id"], "name": p["exercise_name"], "category": cat,
                "cues": p.get("notes", "See coaching notes."), "video": None, "alternatives": []}},
                upsert=True)

    # ---- Strength Lab · Lower & Upper Body: apply current 5-week blocks (non-destructive) ----
    for sess in (LOWER_BODY_SESSION, UPPER_BODY_SESSION):
        await db.sessions.replace_one({"id": sess["id"]}, dict(sess), upsert=True)
        cat = "lower" if sess is LOWER_BODY_SESSION else "upper"
        for p in sess["pods"]:
            await db.exercises.update_one({"id": p["exercise_id"]}, {"$setOnInsert": {
                "id": p["exercise_id"], "name": p["exercise_name"], "category": cat,
                "cues": p.get("notes", "See coaching notes."), "video": None, "alternatives": []}}, upsert=True)

    # Keep the program doc in step with the block on the wall, so the progress
    # percentage in /member/programs matches the sheet a member is training.
    await db.programs.update_one({"id": "prog_8wk"},
                                 {"$set": {"weeks": active_strength_weeks()}})

    # Class programs. strength=prog_8wk, hyrox=prog_hyrox already exist.
    for c in class_types():
        if c["key"] in ("strength", "hyrox"):
            continue
        pid = f"prog_{c['key']}"
        await db.programs.replace_one({"id": pid}, {
            "id": pid, "name": c["title"], "type": "class", "class_key": c["key"],
            "weeks": 8, "coach_id": "u_admin", "member_id": None, "active": True,
            "open_to_all": True, "sessions": c["sessions"]}, upsert=True)

    # ---- Youth Program: two strength days, two runs, one conditioning day ----
    for s in YOUTH_SESSIONS:
        await db.sessions.replace_one({"id": s["id"]}, {**s, "program_id": YOUTH_PROGRAM_ID}, upsert=True)
        for p in s["pods"]:
            await db.exercises.update_one({"id": p["exercise_id"]}, {"$setOnInsert": {
                "id": p["exercise_id"], "name": p["exercise_name"], "category": "youth",
                "cues": p.get("notes", "See coaching notes."), "video": None, "alternatives": []}},
                upsert=True)
    await db.programs.replace_one({"id": YOUTH_PROGRAM_ID}, {
        "id": YOUTH_PROGRAM_ID, "name": "Youth Program", "type": "youth", "weeks": 8,
        "coach_id": "u_admin", "member_id": None, "active": True,
        "schedule": YOUTH_SCHEDULE}, upsert=True)
    # Youth athletes created before this program existed still point at the adult
    # block, which is not the plan their coach wrote for them.
    await db.users.update_many({"role": "youth_athlete", "program_id": {"$ne": YOUTH_PROGRAM_ID}},
                               {"$set": {"program_id": YOUTH_PROGRAM_ID}})

    # Remove retired Hyper Chamber session docs (boxing simplified to heart-rate only).
    await db.sessions.delete_many({"id": {"$in": [
        "sess_hc_tempo", "sess_hc_stride", "sess_hc_sweat", "sess_hc_skill", "sess_hc_rumble"]}})

    # ---- 12-Week Performance Program: 6 sessions/week (2 strength, 2 running, 2 endurance) ----
    for sid, (day, title, focus, category) in TWELVE_WEEK_SESSIONS.items():
        await db.sessions.replace_one({"id": sid}, {
            "id": sid, "program_id": TWELVE_WEEK_ID, "day": day,
            "title": title, "focus": focus, "category": category, "pods": []}, upsert=True)
    await db.programs.replace_one({"id": TWELVE_WEEK_ID}, {
        "id": TWELVE_WEEK_ID, "name": "12-Week Performance", "type": "twelve_week",
        "weeks": 12, "coach_id": "u_admin", "member_id": None, "active": True,
        "schedule": TWELVE_WEEK_SCHEDULE}, upsert=True)
