"""End-to-end backend tests for HyperFit Mitcham API."""
import time
import uuid
import requests
import pytest

def _claude_configured() -> bool:
    """Coach drafts and generated meals need an Anthropic key; skip without one."""
    import sys
    from pathlib import Path as _P
    sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
    import ai
    return ai.configured()

# ---------- Auth ----------
class TestAuth:
    """Roles come back right on sign-in. The passwords live in conftest, which
    knows which database this run is pointed at."""

    def test_login_member_ok(self, member_auth):
        assert member_auth["token"] and member_auth["user"]["role"] == "member"

    def test_login_coach_ok(self, coach_auth):
        assert coach_auth["user"]["role"] == "coach"

    def test_login_admin_ok(self, admin_auth):
        assert admin_auth["user"]["role"] == "admin"

    def test_login_bad_password(self, api, s):
        r = s.post(f"{api}/auth/login", json={"email": "member@hyperfit.com.au", "password": "wrong!"})
        assert r.status_code == 401

    def test_me_requires_token(self, api, s):
        r = s.get(f"{api}/auth/me")
        assert r.status_code == 401

    def test_me_bad_token(self, api, s):
        r = s.get(f"{api}/auth/me", headers={"Authorization": "Bearer bad.token.here"})
        assert r.status_code == 401

    def test_me_ok(self, api, s, member_auth):
        r = s.get(f"{api}/auth/me", headers=member_auth["headers"])
        assert r.status_code == 200 and r.json()["email"] == "member@hyperfit.com.au"

    def test_register_new_member(self, api, s):
        email = f"TEST_{uuid.uuid4().hex[:8]}@example.com"
        r = s.post(f"{api}/auth/register", json={
            "email": email, "mobile": "0400111222", "password": "Testpass123!", "name": "TEST User"
        })
        assert r.status_code == 200
        j = r.json()
        assert j["user"]["role"] == "member" and j["user"]["onboarded"] is False


# ---------- Onboarding ----------
class TestOnboarding:
    def _new_member(self, s, api):
        email = f"TEST_{uuid.uuid4().hex[:8]}@example.com"
        r = s.post(f"{api}/auth/register", json={
            "email": email, "mobile": "0400111333", "password": "Testpass123!", "name": "TEST Onboard"
        })
        assert r.status_code == 200
        return r.json()["access_token"]

    def test_onboarding_minor_requires_guardian(self, api, s):
        tok = self._new_member(s, api)
        r = s.post(f"{api}/onboarding", headers={"Authorization": f"Bearer {tok}"}, json={
            "dob": "2012-01-01", "emergency_contact": {"name": "P", "phone": "0400"},
            "pathway": "plan_youth", "waiver_accepted": True, "privacy_accepted": True,
        })
        assert r.status_code == 400

    def test_onboarding_minor_with_guardian_sets_youth(self, api, s):
        tok = self._new_member(s, api)
        r = s.post(f"{api}/onboarding", headers={"Authorization": f"Bearer {tok}"}, json={
            "dob": "2012-01-01", "emergency_contact": {"name": "P", "phone": "0400"},
            "pathway": "plan_youth", "waiver_accepted": True, "privacy_accepted": True,
            "guardian": {"name": "Parent", "phone": "0400", "email": "p@p.com"},
            "guardian_consent": True,
        })
        assert r.status_code == 200
        assert r.json()["role"] == "youth_athlete" and r.json()["onboarded"] is True

    def test_onboarding_adult(self, api, s):
        tok = self._new_member(s, api)
        r = s.post(f"{api}/onboarding", headers={"Authorization": f"Bearer {tok}"}, json={
            "dob": "1990-01-01", "emergency_contact": {"name": "P", "phone": "0400"},
            "pathway": "plan_allaccess", "waiver_accepted": True, "privacy_accepted": True,
        })
        assert r.status_code == 200 and r.json()["onboarded"] is True


# ---------- Member endpoints ----------
class TestMember:
    def test_home(self, api, s, member_auth):
        r = s.get(f"{api}/member/home", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        for k in ("current_week", "today", "streak", "checkin", "snapshot"):
            assert k in j, f"missing key {k}"
        assert "session_id" in j["today"]

    def test_week(self, api, s, member_auth):
        r = s.get(f"{api}/member/week", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert isinstance(j["sessions"], list) and len(j["sessions"]) > 0

    def test_session_detail_with_previous(self, api, s, member_auth):
        home = s.get(f"{api}/member/home", headers=member_auth["headers"]).json()
        sid = home["today"]["session_id"]
        r = s.get(f"{api}/member/session/{sid}", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert "pods" in j["session"]
        # should have at least one pod with 'previous' key present
        assert all("previous" in p for p in j["session"]["pods"])

    def test_workout_log_and_volume(self, api, s, member_auth):
        home = s.get(f"{api}/member/home", headers=member_auth["headers"]).json()
        sid = home["today"]["session_id"]
        day = home["today"]["day"]
        week = home["current_week"]
        payload = {
            "session_id": sid, "session_title": "TEST", "week": week, "day": day,
            "entries": [{
                "exercise_id": "ex_backsquat", "exercise_name": "Back Squat",
                "sets": [{"load": 100, "reps": 5, "rpe": 7}, {"load": 100, "reps": 5, "rpe": 8}],
                "completed": True, "pain_flag": False,
            }],
            "session_rpe": 7.5,
        }
        r = s.post(f"{api}/member/workout-log", headers=member_auth["headers"], json=payload)
        assert r.status_code == 200
        assert r.json()["volume"] == 1000

    def test_progress(self, api, s, member_auth):
        r = s.get(f"{api}/member/progress", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert "volume_series" in j and "pbs" in j and "consistency" in j

    def test_checkin_current(self, api, s, member_auth):
        r = s.get(f"{api}/member/checkin/current", headers=member_auth["headers"])
        assert r.status_code == 200 and "week" in r.json()

    def test_checkin_submit_flags(self, api, s, member_auth):
        cur = s.get(f"{api}/member/checkin/current", headers=member_auth["headers"]).json()
        r = s.post(f"{api}/member/checkin", headers=member_auth["headers"], json={
            "week": cur["week"], "training_pct": 30, "energy": 2, "sleep": 2, "stress": 4,
            "nutrition": 3, "soreness": {"area": "shoulder", "severity": 4},
            "weekly_win": "TEST", "main_barrier": "TEST", "help_requested": True,
            "help_message": "TEST need help",
        })
        assert r.status_code == 200
        codes = {f["code"] for f in r.json()["flags"]}
        # help_requested should produce high, pain severity>=3 should produce high, training<50 medium, low wellbeing medium
        assert len(codes) >= 2


# ---------- Coach endpoints ----------
class TestCoach:
    def test_members_list(self, api, s, coach_auth):
        r = s.get(f"{api}/coach/members", headers=coach_auth["headers"])
        assert r.status_code == 200 and isinstance(r.json(), list) and len(r.json()) > 0

    def test_queue_sorted(self, api, s, coach_auth):
        r = s.get(f"{api}/coach/queue", headers=coach_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert "items" in j
        # sorted by severity: high(0) < medium(1) < low(2)
        sev_rank = {"high": 0, "medium": 1, "low": 2}
        ranks = [sev_rank[i["severity"]] for i in j["items"]]
        assert ranks == sorted(ranks)

    def test_member_detail(self, api, s, coach_auth):
        members = s.get(f"{api}/coach/members", headers=coach_auth["headers"]).json()
        mid = members[0]["id"]
        r = s.get(f"{api}/coach/member/{mid}", headers=coach_auth["headers"])
        assert r.status_code == 200
        for k in ("member", "timeline", "checkins", "assessments"):
            assert k in r.json()

    def test_member_not_owned_by_coach_returns_403(self, api, s, coach_auth, admin_auth):
        # admin_auth user should not be visible/owned to coach
        r = s.get(f"{api}/coach/member/{admin_auth['user']['id']}", headers=coach_auth["headers"])
        assert r.status_code in (403, 404)

    def test_coach_reply(self, api, s, coach_auth):
        queue = s.get(f"{api}/coach/queue", headers=coach_auth["headers"]).json()
        if not queue["items"] or not queue["items"][0].get("checkin_id"):
            pytest.skip("no queue items to reply to")
        cid = queue["items"][0]["checkin_id"]
        r = s.post(f"{api}/coach/checkin/{cid}/reply", headers=coach_auth["headers"],
                   json={"message": "TEST reply", "action_item": "TEST action"})
        assert r.status_code == 200
        assert "response_time_hours" in r.json()

    def test_test_batteries(self, api, s, coach_auth):
        r = s.get(f"{api}/coach/test-batteries", headers=coach_auth["headers"])
        assert r.status_code == 200 and isinstance(r.json(), list)

    def test_record_assessment(self, api, s, coach_auth):
        batteries = s.get(f"{api}/coach/test-batteries", headers=coach_auth["headers"]).json()
        assert batteries, "no batteries seeded"
        b = batteries[0]
        members = s.get(f"{api}/coach/members", headers=coach_auth["headers"]).json()
        mid = members[0]["id"]
        results = [{"key": t["key"], "name": t["name"], "unit": t["unit"], "value": 10.0} for t in b["tests"][:2]]
        r = s.post(f"{api}/coach/test", headers=coach_auth["headers"], json={
            "member_id": mid, "battery_id": b["id"], "week": 1, "results": results, "notes": "TEST"
        })
        assert r.status_code == 200 and r.json()["ok"] is True


# ---------- RBAC ----------
class TestRBAC:
    def test_member_cannot_hit_coach_queue(self, api, s, member_auth):
        r = s.get(f"{api}/coach/queue", headers=member_auth["headers"])
        assert r.status_code == 403

    def test_member_cannot_post_admin_plan(self, api, s, member_auth):
        r = s.post(f"{api}/admin/plans", headers=member_auth["headers"], json={"name": "TEST"})
        assert r.status_code == 403

    def test_coach_cannot_post_admin_plan(self, api, s, coach_auth):
        r = s.post(f"{api}/admin/plans", headers=coach_auth["headers"], json={"name": "TEST"})
        assert r.status_code == 403

    def test_coach_cannot_list_admin_users(self, api, s, coach_auth):
        r = s.get(f"{api}/admin/users", headers=coach_auth["headers"])
        assert r.status_code == 403


# ---------- Admin ----------
class TestAdmin:
    def test_list_plans_any_user(self, api, s, member_auth):
        r = s.get(f"{api}/admin/plans", headers=member_auth["headers"])
        assert r.status_code == 200 and isinstance(r.json(), list)

    def test_upsert_plan_admin(self, api, s, admin_auth):
        pid = f"plan_TEST_{uuid.uuid4().hex[:6]}"
        r = s.post(f"{api}/admin/plans", headers=admin_auth["headers"], json={
            "id": pid, "name": "TEST Plan", "price": 10, "cycle": "week", "active": True,
        })
        assert r.status_code == 200 and r.json()["id"] == pid
        # verify GET
        plans = s.get(f"{api}/admin/plans", headers=admin_auth["headers"]).json()
        assert any(p["id"] == pid for p in plans)

    def test_retention_metrics(self, api, s, admin_auth):
        r = s.get(f"{api}/admin/retention", headers=admin_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert "metrics" in j and len(j["metrics"]) >= 5
        assert all("definition" in m for m in j["metrics"])

    def test_admin_users(self, api, s, admin_auth):
        r = s.get(f"{api}/admin/users", headers=admin_auth["headers"])
        assert r.status_code == 200 and len(r.json()) > 5


# ---------- AI (Emergent LLM) ----------
class TestAI:
    @pytest.mark.skipif(not _claude_configured(), reason="no Anthropic key on this machine")
    def test_ai_suggest_reply(self, api, s, coach_auth):
        queue = s.get(f"{api}/coach/queue", headers=coach_auth["headers"]).json()
        cid = None
        for it in queue["items"]:
            if it.get("checkin_id"):
                cid = it["checkin_id"]; break
        if not cid:
            pytest.skip("no checkin available")
        r = s.post(f"{api}/coach/ai/suggest-reply", headers=coach_auth["headers"],
                   json={"checkin_id": cid}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json().get("reply")

    @pytest.mark.skipif(not _claude_configured(), reason="no Anthropic key on this machine")
    def test_ai_summary(self, api, s, coach_auth):
        members = s.get(f"{api}/coach/members", headers=coach_auth["headers"]).json()
        mid = next((m["id"] for m in members if m.get("checkin")), members[0]["id"])
        r = s.get(f"{api}/coach/ai/summary/{mid}", headers=coach_auth["headers"], timeout=60)
        assert r.status_code == 200 and "summary" in r.json()
