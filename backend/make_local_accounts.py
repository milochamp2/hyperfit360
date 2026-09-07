"""Create the coach and member accounts the test suite expects, locally only.

seed.py only creates the admin, so a fresh local database can run roughly a
third of the suite - everything needing `coach_auth` or `member_auth` errors
out at login. This fills that gap on a developer machine.

    python make_local_accounts.py

Refuses to run against anything but a local MongoDB, because it writes known
passwords and those must never reach a shared or production database.
"""
import asyncio
import os
import sys

from db import db
from security import hash_password

LOCAL_HOSTS = ("localhost", "127.0.0.1")

# (id, email, name, role, password). The passwords are the ones the test files
# already hard-code - these accounts exist on the preview backend, so a local
# database is the only place they go missing.
ACCOUNTS = [
    ("u_coach_local", "coach@hyperfit.com.au", "Local Coach", "coach", "Hyperfit#1"),
    ("u_member_local", "member@hyperfit.com.au", "Local Member", "member", "Hyperfit#1"),
    ("u_testmember_local", "testmember@hyperfit.com.au", "AJ Tester", "member", "Test1234#"),
    ("u_qa_local", "qa_member@hyperfit.com.au", "QA Member", "member", "Qa1234#pass"),
]


async def main():
    url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
    if not any(h in url for h in LOCAL_HOSTS):
        sys.exit(f"refusing to write test accounts to a non-local database: {url}")

    for uid, email, name, role, password in ACCOUNTS:
        doc = {
            "id": uid, "email": email, "name": name, "role": role,
            "hashed_password": hash_password(password),
            "mobile": "+61400000000", "disabled": False, "mfa_enabled": False,
            "onboarded": True, "avatar": None, "app_unlocked": True,
            "unlocked_programs": [], "twelve_week_enrolled": False,
            "created_at": "2026-01-01T00:00:00",
            # An adult date of birth: the youth guard blocks photo posting, and
            # a missing dob would make the community tests fail for that reason
            # rather than the one under test.
            "profile": {"dob": "1990-01-01"},
        }
        # Coach views are ownership-gated ("Not your athlete"), so the local
        # members have to belong to the local coach or half the coach-side
        # endpoints answer 403 instead of exercising anything.
        if role != "coach":
            doc["coach_id"] = "u_coach_local"
        existing = await db.users.find_one({"email": email})
        if existing:
            doc.pop("hashed_password", None)     # don't clobber a password in use
            await db.users.update_one({"email": email}, {"$set": doc})
            print(f"updated  {email} ({role})")
        else:
            await db.users.insert_one(doc)
            print(f"created  {email} ({role})  password: {password}")


if __name__ == "__main__":
    asyncio.run(main())
