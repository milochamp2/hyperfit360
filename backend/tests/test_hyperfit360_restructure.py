"""Iteration 5 — HYPERFIT360 restructure tests.

Covers:
- 12-Week Program endpoints (GET /member/twelve-week + POST enroll)
- AI Assistant (Claude Sonnet 4.6) — POST /member/assistant + GET history
- Recovery WEEKLY endpoint semantics (ISO-week keyed, target_per_week=1)
- Parent email endpoint (delivered@resend.dev + missing-email 400)
- Coach queue scoping (only 12-week-enrolled members surface)
"""
import time
import pytest
import requests


# ---------------------------- 12-Week Program ----------------------------
class TestTwelveWeek:
    def test_member_enrolled_shape(self, api, member_auth, s):
        r = s.get(f"{api}/member/twelve-week", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["enrolled"] is True
        assert d["total_weeks"] == 12
        assert isinstance(d["current_week"], int) and d["current_week"] >= 1
        keys = [s["key"] for s in d["stages"]]
        assert keys == ["consult", "program_design", "testing", "progression", "final_test"]
        for st in d["stages"]:
            assert st["status"] in {"complete", "active", "locked"}
            assert st["title"] and st["detail"]
        assert d["stages_total"] == 5
        assert 0 <= d["stages_done"] <= 5

    def test_new_registration_not_enrolled_then_enroll(self, api, s):
        import uuid as _u
        email = f"twwtest_{_u.uuid4().hex[:8]}@example.com"
        r = s.post(f"{api}/auth/register", json={"email": email, "mobile": "+61400000000",
                                                  "password": "Password#1", "name": "TW Test"}, timeout=30)
        assert r.status_code == 200, r.text
        tok = r.json()["access_token"]
        hdrs = {"Authorization": f"Bearer {tok}"}
        r = s.get(f"{api}/member/twelve-week", headers=hdrs, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["enrolled"] is False
        # enroll
        r = s.post(f"{api}/member/twelve-week/enroll", headers=hdrs, json={}, timeout=30)
        assert r.status_code == 200, r.text
        # verify persisted
        r = s.get(f"{api}/member/twelve-week", headers=hdrs, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["enrolled"] is True
        assert len(d["stages"]) == 5


# ---------------------------- AI Assistant ----------------------------
class TestAssistant:
    def test_history_starts_or_has_messages(self, api, member_auth, s):
        r = s.get(f"{api}/member/assistant", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json().get("messages"), list)

    def test_send_two_messages_and_context_persists(self, api, member_auth, s):
        r = s.get(f"{api}/member/assistant", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200
        before = len(r.json()["messages"])

        # Message 1 (grounded in program week)
        r = s.post(f"{api}/member/assistant", headers=member_auth["headers"],
                   json={"text": "Where am I up to in my 12 week program? Please mention my week."}, timeout=60)
        assert r.status_code == 200, r.text
        reply1 = r.json().get("reply") or {}
        assert reply1.get("role") == "assistant"
        assert isinstance(reply1.get("text"), str) and len(reply1["text"]) > 5

        # Message 2 — followup that should reference context
        r = s.post(f"{api}/member/assistant", headers=member_auth["headers"],
                   json={"text": "What should I do this week to keep progressing?"}, timeout=60)
        assert r.status_code == 200, r.text
        reply2 = r.json()["reply"]
        assert isinstance(reply2["text"], str) and len(reply2["text"]) > 5

        # History reflects at least 4 new entries (u,a,u,a)
        r = s.get(f"{api}/member/assistant", headers=member_auth["headers"], timeout=30)
        after = r.json()["messages"]
        assert len(after) >= before + 4
        roles = [m["role"] for m in after[-4:]]
        assert roles == ["user", "assistant", "user", "assistant"]

    def test_empty_message_rejected(self, api, member_auth, s):
        r = s.post(f"{api}/member/assistant", headers=member_auth["headers"], json={"text": "   "}, timeout=30)
        assert r.status_code == 400


# ---------------------------- Recovery WEEKLY ----------------------------
class TestRecoveryWeekly:
    def test_get_shape_weekly(self, api, member_auth, s):
        r = s.get(f"{api}/member/recovery", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d.get("target_per_week") == 1
        assert "this_week_done" in d
        assert isinstance(d.get("weeks_completed"), int)
        assert isinstance(d.get("streak"), int)
        # ISO week format YYYY-Wxx in .week or recent
        assert isinstance(d.get("week"), str) and "-W" in d["week"]
        for r_entry in d.get("recent", []):
            assert isinstance(r_entry.get("week"), str) and "-W" in r_entry["week"]
            assert isinstance(r_entry.get("total"), int)

    def test_log_updates_this_week_done(self, api, member_auth, s):
        r = s.post(f"{api}/member/recovery/log", headers=member_auth["headers"],
                   json={"entries": {"cold_bath": 9, "sauna": 15}, "notes": "test"}, timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["ok"] is True
        assert body["total"] >= 24
        assert "-W" in body["week"]
        # verify GET now reflects done
        r = s.get(f"{api}/member/recovery", headers=member_auth["headers"], timeout=30)
        d = r.json()
        assert d["this_week_done"] is True
        assert d["this_week_total"] >= 24


# ---------------------------- Parent email ----------------------------
class TestParentEmail:
    def test_send_with_explicit_email(self, api, member_auth, s):
        r = s.post(f"{api}/member/parent-email", headers=member_auth["headers"],
                   json={"email": "delivered@resend.dev"}, timeout=45)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("ok") is True
        assert "***" in d.get("sent_to", "")
        assert "@" in d["sent_to"]

    def test_400_when_no_email_and_no_guardian(self, api, s):
        # Use a fresh registered user with no guardian email
        import uuid as _u
        email = f"pe_{_u.uuid4().hex[:8]}@example.com"
        r = s.post(f"{api}/auth/register", json={"email": email, "mobile": "+61400000001",
                                                  "password": "Password#1", "name": "PE Test"}, timeout=30)
        assert r.status_code == 200, r.text
        hdrs = {"Authorization": f"Bearer {r.json()['access_token']}"}
        r = s.post(f"{api}/member/parent-email", headers=hdrs, json={}, timeout=30)
        assert r.status_code == 400, r.text


# ---------------------------- Coach queue scoping ----------------------------
class TestCoachQueueScoping:
    def test_only_twelve_week_members(self, api, coach_auth, s):
        r = s.get(f"{api}/coach/queue", headers=coach_auth["headers"], timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert "items" in d and isinstance(d["items"], list)
        names = [i["member"]["name"] or "" for i in d["items"]]
        joined = " | ".join(names).lower()
        # Enrolled per seed: Sam, Jordan, Mia (queue only surfaces if there's a flag/tag).
        # Non-enrolled seeded members must NEVER appear regardless of tags.
        for banned in ("liam", "sophie", "noah", "ava"):
            assert banned not in joined, f"non-12wk member {banned} appeared in coach queue: {names}"
