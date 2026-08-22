import asyncio
from db import db, now_iso
from security import hash_password

async def main():
    await db.users.delete_one({"email": "qa_member@hyperfit.com.au"})
    uid = "u_qa_member"
    doc = {
        "id": uid, "email": "qa_member@hyperfit.com.au", "mobile": "0400111222", "name": "AJ QA",
        "hashed_password": hash_password("Qa1234#pass"), "role": "member", "disabled": False,
        "mfa_enabled": False, "onboarded": True, "created_at": now_iso(), "coach_id": "u_coach",
        "program_id": "prog_8wk", "profile": {"goals": ["HYROX"]}, "app_unlocked": True,
        "unlocked_programs": [], "twelve_week_enrolled": True,
    }
    await db.users.insert_one(doc)
    # a couple workout logs -> current_week 4
    await db.workout_logs.delete_many({"member_id": uid})
    for wk, day in [(3, "tuesday"), (4, "tuesday")]:
        await db.workout_logs.insert_one({
            "id": f"log_{uid}_{wk}_{day}", "member_id": uid, "session_id": "sess_lower",
            "session_title": "Lower Body", "week": wk, "day": day, "date": now_iso(),
            "entries": [], "volume": 0, "session_rpe": None, "created_at": now_iso()})
    print("QA member ready: qa_member@hyperfit.com.au / Qa1234#pass (marker untouched)")

asyncio.run(main())
