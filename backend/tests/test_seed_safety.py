"""The seed must never delete real members.

`seed()` runs on every startup and resets itself whenever SEED_VERSION changes.
It used to wipe `users`, `workout_logs`, `checkins`, `assessments` and the audit
trail as part of that reset - which is a convenience on a dev database and a
catastrophe on a live one, where a routine deploy would take the whole membership
with it.

These tests run the real seed against a scratch database, so a regression here is
caught before it can reach production rather than after.
"""
import os
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _scratch_db():
    """A throwaway database, so this never touches the working one."""
    from motor.motor_asyncio import AsyncIOMotorClient
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    name = f"hf_seedtest_{uuid.uuid4().hex[:8]}"
    return client, client[name], name


async def _run_seed_against(target_db, allow_wipe: bool, monkeypatch):
    """Run the real seed with `db` pointed at a scratch database."""
    import db as db_module
    import seed as seed_module
    monkeypatch.setattr(db_module, "db", target_db)
    monkeypatch.setattr(seed_module, "db", target_db)
    if allow_wipe:
        monkeypatch.setenv("SEED_ALLOW_WIPE", "1")
    else:
        monkeypatch.delenv("SEED_ALLOW_WIPE", raising=False)
    await seed_module.seed()


class TestSeedPreservesMembers:
    async def test_a_real_member_survives_a_reseed(self, monkeypatch):
        """The core guarantee: a deploy must not delete the membership."""
        client, sdb, name = await _scratch_db()
        try:
            await sdb.users.insert_one({
                "id": "u_real", "email": "real.member@hyperfit.com.au",
                "name": "Real Member", "role": "member"})
            await sdb.workout_logs.insert_one({"member_id": "u_real", "week": 3})
            await sdb.checkins.insert_one({"member_id": "u_real", "week": 3})

            await _run_seed_against(sdb, allow_wipe=False, monkeypatch=monkeypatch)

            assert await sdb.users.count_documents({"id": "u_real"}) == 1, \
                "seed deleted a real member"
            assert await sdb.workout_logs.count_documents({"member_id": "u_real"}) == 1, \
                "seed deleted a member's training history"
            assert await sdb.checkins.count_documents({"member_id": "u_real"}) == 1, \
                "seed deleted a member's check-ins"
        finally:
            await client.drop_database(name)

    async def test_content_is_still_refreshed(self, monkeypatch):
        """Preserving members must not stop app content being rebuilt."""
        client, sdb, name = await _scratch_db()
        try:
            await sdb.sessions.insert_one({"id": "sess_stale", "title": "Stale"})
            await _run_seed_against(sdb, allow_wipe=False, monkeypatch=monkeypatch)
            assert await sdb.sessions.count_documents({"id": "sess_stale"}) == 0, \
                "stale content should be cleared"
            assert await sdb.sessions.count_documents({"id": "sess_upper"}) == 1, \
                "current content should be seeded"
        finally:
            await client.drop_database(name)

    async def test_admin_password_is_not_reset_on_redeploy(self, monkeypatch):
        """A live admin's password must survive a deploy."""
        client, sdb, name = await _scratch_db()
        try:
            await sdb.users.insert_one({
                "id": "u_admin", "email": "admin@hyperfit.com.au", "name": "Admin",
                "role": "admin", "hashed_password": "CHANGED-BY-THE-ADMIN"})
            await _run_seed_against(sdb, allow_wipe=False, monkeypatch=monkeypatch)
            doc = await sdb.users.find_one({"email": "admin@hyperfit.com.au"})
            assert doc["hashed_password"] == "CHANGED-BY-THE-ADMIN", \
                "a redeploy must not reset the admin password"
        finally:
            await client.drop_database(name)

    async def test_opt_in_wipe_still_works_for_dev(self, monkeypatch):
        """The dev convenience is intact when explicitly asked for."""
        client, sdb, name = await _scratch_db()
        try:
            await sdb.users.insert_one({"id": "u_throwaway", "email": "x@example.com",
                                        "name": "X", "role": "member"})
            await _run_seed_against(sdb, allow_wipe=True, monkeypatch=monkeypatch)
            assert await sdb.users.count_documents({"id": "u_throwaway"}) == 0
        finally:
            await client.drop_database(name)
