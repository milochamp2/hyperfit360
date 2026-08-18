"""Backend tests for the progress-tracking pivot: access codes, HYROX, nutrition, chat, onboarding, admin programs, retention regression."""
import uuid
import pytest
import requests


# ---------- Access codes ----------
class TestAccessCodes:
    def test_list_admin_only(self, api, s, admin_auth, member_auth, coach_auth):
        r = s.get(f"{api}/admin/access-codes", headers=member_auth["headers"])
        assert r.status_code == 403
        r = s.get(f"{api}/admin/access-codes", headers=coach_auth["headers"])
        assert r.status_code == 403
        r = s.get(f"{api}/admin/access-codes", headers=admin_auth["headers"])
        assert r.status_code == 200
        codes = r.json()
        assert any(c["code"] == "HYPER-2026" for c in codes)
        assert any(c["code"] == "HYROX-GO" for c in codes)

    def test_create_app_code_admin(self, api, s, admin_auth):
        r = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                   json={"type": "app", "label": "TEST welcome"})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["type"] == "app" and j["code"].startswith("HYPER-")
        # cleanup: deactivate
        s.delete(f"{api}/admin/access-codes/{j['id']}", headers=admin_auth["headers"])

    def test_create_program_code_admin(self, api, s, admin_auth):
        r = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                   json={"type": "program", "program_id": "prog_hyrox", "label": "TEST hyrox"})
        assert r.status_code == 200
        j = r.json()
        assert j["type"] == "program" and j["program_id"] == "prog_hyrox"
        s.delete(f"{api}/admin/access-codes/{j['id']}", headers=admin_auth["headers"])

    def test_program_code_missing_program_id(self, api, s, admin_auth):
        r = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                   json={"type": "program"})
        assert r.status_code == 400

    def test_non_admin_cannot_create(self, api, s, coach_auth, member_auth):
        r = s.post(f"{api}/admin/access-codes", headers=coach_auth["headers"], json={"type": "app"})
        assert r.status_code == 403
        r = s.post(f"{api}/admin/access-codes", headers=member_auth["headers"], json={"type": "app"})
        assert r.status_code == 403

    def test_delete_admin_only(self, api, s, admin_auth, coach_auth):
        # create one to delete
        c = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"], json={"type": "app"}).json()
        r = s.delete(f"{api}/admin/access-codes/{c['id']}", headers=coach_auth["headers"])
        assert r.status_code == 403
        r = s.delete(f"{api}/admin/access-codes/{c['id']}", headers=admin_auth["headers"])
        assert r.status_code == 200

    def test_new_member_starts_locked_and_redeems(self, api, s):
        email = f"TEST_{uuid.uuid4().hex[:8]}@example.com"
        reg = s.post(f"{api}/auth/register", json={
            "email": email, "mobile": "0400111222", "password": "Testpass123!", "name": "TEST Locked"
        })
        assert reg.status_code == 200
        j = reg.json()
        tok = j["access_token"]
        # public_user should reflect app_unlocked False
        assert j["user"].get("app_unlocked") is False
        headers = {"Authorization": f"Bearer {tok}"}

        # invalid code -> 404
        bad = s.post(f"{api}/access/redeem", headers=headers, json={"code": "NO-SUCH-CODE"})
        assert bad.status_code == 404

        # redeem HYPER-2026 -> unlocks app
        r = s.post(f"{api}/access/redeem", headers=headers, json={"code": "HYPER-2026"})
        assert r.status_code == 200, r.text
        assert r.json()["type"] == "app"
        me = s.get(f"{api}/auth/me", headers=headers).json()
        assert me["app_unlocked"] is True

        # redeem HYROX-GO -> program added
        r = s.post(f"{api}/access/redeem", headers=headers, json={"code": "HYROX-GO"})
        assert r.status_code == 200
        assert r.json()["program_id"] == "prog_hyrox"
        me = s.get(f"{api}/auth/me", headers=headers).json()
        assert "prog_hyrox" in me.get("unlocked_programs", [])

    def test_member_assigned_code_blocks_other(self, api, s, admin_auth):
        # find two members
        users = s.get(f"{api}/admin/users", headers=admin_auth["headers"]).json()
        members = [u for u in users if u["role"] in ("member", "youth_athlete")]
        assert len(members) >= 2
        target = members[0]["id"]

        c = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                   json={"type": "app", "member_id": target, "label": "TEST assigned"}).json()

        # Different member (Jordan) tries to redeem
        tok = s.post(f"{api}/auth/login", json={"email": "jordan@example.com", "password": "Hyperfit#1"}).json()["access_token"]
        r = s.post(f"{api}/access/redeem", headers={"Authorization": f"Bearer {tok}"}, json={"code": c["code"]})
        assert r.status_code == 403
        s.delete(f"{api}/admin/access-codes/{c['id']}", headers=admin_auth["headers"])


# ---------- HYROX ----------
class TestHyrox:
    def test_overview_default_current_week(self, api, s, member_auth):
        r = s.get(f"{api}/member/hyrox", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        # Sam seeded with weeks 1-3 -> current_week = 4
        assert j["current_week"] == 4
        assert j["total_weeks"] == 12
        assert len(j["stations"]) == 15
        # previous should be populated (from prior weeks logs)
        assert any(st.get("previous") is not None for st in j["stations"])

    def test_target_week1_is_3_00(self, api, s, member_auth):
        r = s.get(f"{api}/member/hyrox?week=1", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert j["target"] == "3:00"
        assert j["target_sec"] == 180

    def test_target_week12_is_4_50(self, api, s, member_auth):
        r = s.get(f"{api}/member/hyrox?week=12", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert j["target"] == "4:50"
        assert j["target_sec"] == 290

    def test_target_formula_week6(self, api, s, member_auth):
        r = s.get(f"{api}/member/hyrox?week=6", headers=member_auth["headers"])
        j = r.json()
        assert j["target_sec"] == 180 + 5 * 10  # 230
        assert j["target"] == "3:50"

    def test_log_and_progress(self, api, s):
        # Create a NEW member so we don't pollute Sam's seed
        email = f"TEST_{uuid.uuid4().hex[:8]}@example.com"
        j = s.post(f"{api}/auth/register", json={
            "email": email, "mobile": "0400111", "password": "Testpass123!", "name": "TEST Hyrox"
        }).json()
        tok = j["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        # unlock
        s.post(f"{api}/access/redeem", headers=h, json={"code": "HYPER-2026"})

        # Log week 1 & week 2 with improving run distance station 1
        s.post(f"{api}/member/hyrox/log", headers=h,
               json={"week": 1, "entries": [{"n": 1, "value": 600}, {"n": 14, "value": 40}]})
        r = s.post(f"{api}/member/hyrox/log", headers=h,
                   json={"week": 2, "entries": [{"n": 1, "value": 650}, {"n": 14, "value": 45}]})
        assert r.status_code == 200
        assert r.json()["stations_logged"] == 2

        prog = s.get(f"{api}/member/hyrox/progress", headers=h).json()
        st1 = next(x for x in prog["stations"] if x["n"] == 1)
        assert st1["start"] == 600 and st1["latest"] == 650
        assert st1["change_pct"] > 0


# ---------- Nutrition ----------
class TestNutrition:
    def test_get_nutrition_shape(self, api, s, member_auth):
        r = s.get(f"{api}/member/nutrition", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert len(j["sections"]) == 4
        assert len(j["habits"]) == 5
        assert isinstance(j["streak"], int)
        assert "not clinical nutrition advice" in j["disclaimer"].lower() or "not clinical" in j["disclaimer"].lower()

    def test_toggle_habit_updates_completed(self, api, s):
        # use a fresh member so streak is deterministic
        email = f"TEST_{uuid.uuid4().hex[:8]}@example.com"
        j = s.post(f"{api}/auth/register", json={
            "email": email, "mobile": "0400", "password": "Testpass123!", "name": "TEST Nutri"
        }).json()
        h = {"Authorization": f"Bearer {j['access_token']}"}
        r = s.post(f"{api}/member/nutrition/habit", headers=h, json={"habit_key": "protein", "done": True})
        assert r.status_code == 200 and r.json()["completed"] == 1
        r = s.post(f"{api}/member/nutrition/habit", headers=h, json={"habit_key": "water", "done": True})
        assert r.json()["completed"] == 2
        # toggle off
        r = s.post(f"{api}/member/nutrition/habit", headers=h, json={"habit_key": "protein", "done": False})
        assert r.json()["completed"] == 1
        # streak should be at least 1 today
        info = s.get(f"{api}/member/nutrition", headers=h).json()
        assert info["completed"] == 1
        assert info["streak"] >= 1


# ---------- Chat ----------
class TestChat:
    def test_member_chat_thread_shape(self, api, s, member_auth):
        r = s.get(f"{api}/member/chat", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert "coach" in j and "messages" in j and j["me"] == member_auth["user"]["id"]
        assert isinstance(j["messages"], list)

    def test_member_sends_and_coach_sees_thread_with_unread(self, api, s, member_auth, coach_auth):
        txt = f"TEST_MEMBER_{uuid.uuid4().hex[:6]}"
        r = s.post(f"{api}/member/chat", headers=member_auth["headers"], json={"text": txt})
        assert r.status_code == 200 and r.json()["text"] == txt

        threads = s.get(f"{api}/coach/chat/threads", headers=coach_auth["headers"]).json()["threads"]
        sam = next(t for t in threads if t["member"]["id"] == member_auth["user"]["id"])
        assert sam["last"]["text"] == txt
        assert sam["unread"] >= 1

        # Coach opens thread -> messages contain txt, unread marked read
        thr = s.get(f"{api}/coach/chat/{member_auth['user']['id']}", headers=coach_auth["headers"]).json()
        assert any(m["text"] == txt for m in thr["messages"])

        # After open, unread should be 0 in threads list
        threads2 = s.get(f"{api}/coach/chat/threads", headers=coach_auth["headers"]).json()["threads"]
        sam2 = next(t for t in threads2 if t["member"]["id"] == member_auth["user"]["id"])
        assert sam2["unread"] == 0

    def test_coach_sends_message(self, api, s, member_auth, coach_auth):
        txt = f"TEST_COACH_{uuid.uuid4().hex[:6]}"
        r = s.post(f"{api}/coach/chat/{member_auth['user']['id']}", headers=coach_auth["headers"], json={"text": txt})
        assert r.status_code == 200

    def test_coach_403_on_non_athlete(self, api, s, coach_auth, admin_auth):
        # admin is not Ella's athlete
        r = s.get(f"{api}/coach/chat/{admin_auth['user']['id']}", headers=coach_auth["headers"])
        assert r.status_code in (403, 404)

    def test_empty_message_rejected(self, api, s, member_auth):
        r = s.post(f"{api}/member/chat", headers=member_auth["headers"], json={"text": "   "})
        assert r.status_code == 400


# ---------- Onboarding (pathway removed) ----------
class TestOnboardingNoPathway:
    def _new_member(self, s, api):
        email = f"TEST_{uuid.uuid4().hex[:8]}@example.com"
        r = s.post(f"{api}/auth/register", json={
            "email": email, "mobile": "0400111333", "password": "Testpass123!", "name": "TEST Onb"
        })
        return r.json()["access_token"]

    def test_onboarding_without_pathway_ok(self, api, s):
        tok = self._new_member(s, api)
        r = s.post(f"{api}/onboarding", headers={"Authorization": f"Bearer {tok}"}, json={
            "dob": "1990-01-01",
            "emergency_contact": {"name": "P", "phone": "0400"},
            "waiver_accepted": True, "privacy_accepted": True,
        })
        assert r.status_code == 200, r.text
        assert r.json()["onboarded"] is True

    def test_onboarding_minor_still_requires_guardian(self, api, s):
        tok = self._new_member(s, api)
        r = s.post(f"{api}/onboarding", headers={"Authorization": f"Bearer {tok}"}, json={
            "dob": "2012-01-01",
            "emergency_contact": {"name": "P", "phone": "0400"},
            "waiver_accepted": True, "privacy_accepted": True,
        })
        assert r.status_code == 400


# ---------- Admin programs ----------
class TestAdminPrograms:
    def test_admin_programs_lists_all(self, api, s, admin_auth):
        r = s.get(f"{api}/admin/programs", headers=admin_auth["headers"])
        assert r.status_code == 200
        ids = {p["id"] for p in r.json()}
        for expected in ("prog_8wk", "prog_pt_ava", "prog_hyrox"):
            assert expected in ids

    def test_admin_programs_not_public(self, api, s, member_auth, coach_auth):
        assert s.get(f"{api}/admin/programs", headers=member_auth["headers"]).status_code == 403
        assert s.get(f"{api}/admin/programs", headers=coach_auth["headers"]).status_code == 403


# ---------- Retention regression ----------
class TestRetentionRegression:
    def test_retention_no_removed_keys(self, api, s, admin_auth):
        r = s.get(f"{api}/admin/retention", headers=admin_auth["headers"])
        assert r.status_code == 200
        keys = {m["key"] for m in r.json()["metrics"]}
        assert "trial_conversion" not in keys
        assert "coached_clients" not in keys
