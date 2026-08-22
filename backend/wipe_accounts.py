import asyncio
from db import db

WIPE = [
    "users", "access_codes", "ai_messages", "assessments", "audit_events",
    "checkins", "habit_logs", "hyrox_logs", "messages", "nutrition_daily",
    "recovery_daily", "recovery_logs", "shared_reports", "workout_logs", "password_resets",
]

async def main():
    for c in WIPE:
        r = await db[c].delete_many({})
        print(f"cleared {c}: {r.deleted_count}")
    # Reset the first-user-admin bootstrap marker so the next registrant becomes admin.
    await db.meta.update_one({"_id": "auth_control"}, {"$set": {"admin_claimed": False}}, upsert=True)
    print("auth_control reset -> admin_claimed=False (next registrant becomes admin)")
    users = await db.users.count_documents({})
    progs = await db.programs.count_documents({})
    print(f"users now: {users} | programs kept: {progs}")

asyncio.run(main())
