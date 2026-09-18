"""Backend tests for the progress-tracking pivot: access codes, HYROX, nutrition, onboarding, admin programs, retention regression.

Chat was removed when coach messaging moved to WhatsApp; test_events.py asserts
those endpoints stay gone.
"""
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
        assert isinstance(r.json(), list)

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

    def test_new_member_starts_locked_and_redeems(self, api, s, admin_auth):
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

        # an app code the admin makes for this test unlocks the app
        app_code = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                          json={"type": "app", "label": "TEST unlock"}).json()
        r = s.post(f"{api}/access/redeem", headers=headers, json={"code": app_code["code"]})
        assert r.status_code == 200, r.text
        assert r.json()["type"] == "app"
        me = s.get(f"{api}/auth/me", headers=headers).json()
        assert me["app_unlocked"] is True

        # a program code adds that program
        prog_code = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                           json={"type": "program", "program_id": "prog_hyrox", "label": "TEST hyrox"}).json()
        r = s.post(f"{api}/access/redeem", headers=headers, json={"code": prog_code["code"]})
        assert r.status_code == 200, r.text
        assert r.json()["program_id"] == "prog_hyrox"
        me = s.get(f"{api}/auth/me", headers=headers).json()
        assert "prog_hyrox" in me.get("unlocked_programs", [])

        for c in (app_code, prog_code):
            s.delete(f"{api}/admin/access-codes/{c['id']}", headers=admin_auth["headers"])

    def test_member_assigned_code_blocks_other(self, api, s, admin_auth):
        # find two members
        users = s.get(f"{api}/admin/users", headers=admin_auth["headers"]).json()
        members = [u for u in users if u["role"] in ("member", "youth_athlete")]
        assert len(members) >= 2
        target = members[0]["id"]

        c = s.post(f"{api}/admin/access-codes", headers=admin_auth["headers"],
                   json={"type": "app", "member_id": target, "label": "TEST assigned"}).json()

        # Somebody else's account must not be able to redeem it.
        other = s.post(f"{api}/auth/register", json={
            "email": f"TEST_{uuid.uuid4().hex[:8]}@example.com", "password": "Testpass123!",
            "name": "TEST Other"}).json()
        r = s.post(f"{api}/access/redeem", headers={"Authorization": f"Bearer {other['access_token']}"},
                   json={"code": c["code"]})
        assert r.status_code == 403
        s.delete(f"{api}/admin/access-codes/{c['id']}", headers=admin_auth["headers"])


# ---------- HYROX ----------
class TestHyrox:
    def test_overview_default_current_week(self, api, s, member_auth):
        r = s.get(f"{api}/member/hyrox", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert j["total_weeks"] == 12
        assert 1 <= j["current_week"] <= 12
        assert len(j["stations"]) == 15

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
        assert "prog_8wk" in ids, f"the member program is missing: {sorted(ids)}"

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
