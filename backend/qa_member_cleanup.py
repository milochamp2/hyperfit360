"""Cleanup QA member and its logs (per review-request instructions)."""
import asyncio
from db import db

async def main():
    uid = "u_qa_member"
    r1 = await db.users.delete_one({"email": "qa_member@hyperfit.com.au"})
    r2 = await db.workout_logs.delete_many({"member_id": uid})
    r3 = await db.recovery_weekly.delete_many({"member_id": uid})
    r4 = await db.recovery_daily.delete_many({"member_id": uid})
    r5 = await db.ai_messages.delete_many({"member_id": uid})
    print(f"users:{r1.deleted_count} workout_logs:{r2.deleted_count} recovery_weekly:{r3.deleted_count} recovery_daily:{r4.deleted_count} ai_messages:{r5.deleted_count}")

asyncio.run(main())
