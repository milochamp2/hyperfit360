"""Remove automated-test leftovers from a database.

Test runs create throwaway accounts and events that are harmless in development
but must never appear in production. Run this before go-live, and any time the
working database gets noisy.

    python clean_test_data.py            # show what would go
    python clean_test_data.py --delete   # actually remove it

Deliberately narrow: it only matches the patterns the test suite itself creates,
so it can never take a real member with it.
"""
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv(Path(__file__).parent / ".env")

# Patterns the test suite generates. Anything not matching these is left alone.
TEST_EMAIL = {"$regex": r"@example\.com$"}
TEST_TITLE = {"$regex": r"^TEST_"}
# Posts earlier test runs left behind: the tagged ones, plus the "hello <hex>"
# shape an older version of the suite used.
TEST_MSG = {"$regex": r"^(TEST_|hello [0-9a-f]{6}$|hello everyone$)"}


async def main(delete: bool) -> int:
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ.get("DB_NAME", "hyperfit360")]

    users = await db.users.find({"email": TEST_EMAIL}, {"_id": 0, "id": 1, "email": 1}).to_list(1000)
    ids = [u["id"] for u in users]
    events = await db.community_events.count_documents({"title": TEST_TITLE})
    # Soft-deleted rows are already invisible to members; count only live ones.
    msgs = await db.community_messages.count_documents({"text": TEST_MSG, "deleted": {"$ne": True}})

    # Everything those accounts left behind.
    owned = ["workout_logs", "checkins", "assessments", "assessment_reports", "hyrox_logs",
             "habit_logs", "messages", "recovery_logs", "recovery_daily", "nutrition_daily",
             "boxing_logs", "health_logs", "ai_alerts", "ai_messages", "shared_reports",
             "strava_accounts", "whatsapp_messages"]

    print(f"test users      : {len(users)}")
    print(f"test events     : {events}")
    print(f"test messages   : {msgs}")
    total = 0
    for c in owned:
        n = await db[c].count_documents({"member_id": {"$in": ids}}) if ids else 0
        total += n
        if n:
            print(f"  {c:20s}: {n}")
    print(f"their records   : {total}")

    if not delete:
        print("\nDry run. Re-run with --delete to remove.")
        return 0

    for c in owned:
        if ids:
            await db[c].delete_many({"member_id": {"$in": ids}})
    await db.community_events.delete_many({"title": TEST_TITLE})
    await db.community_messages.delete_many({"text": TEST_MSG})
    await db.users.delete_many({"email": TEST_EMAIL})
    await db.login_attempts.delete_many({"email": TEST_EMAIL})
    print(f"\nDeleted {len(users)} users, {events} events and {total} records.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main("--delete" in sys.argv)))
