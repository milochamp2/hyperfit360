"""Backend tests for the shareable progress report feature."""
import os
import re
import requests
import pytest


BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://member-check-in-9.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


# ---------- Auth helpers (session-scoped fixtures already in conftest.py) ----------

@pytest.fixture(scope="module")
def jordan_auth():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    r = s.post(f"{API}/auth/login", json={"email": "jordan@example.com", "password": "Hyperfit#1"})
    assert r.status_code == 200, r.text
    j = r.json()
    return {"token": j["access_token"], "user": j["user"], "headers": {"Authorization": f"Bearer {j['access_token']}"}}


# ---------- Member's own report ----------
class TestMemberReport:
    def test_member_report_shape_and_data(self, api, s, member_auth):
        r = s.get(f"{api}/member/report", headers=member_auth["headers"])
        assert r.status_code == 200, r.text
        j = r.json()
        # Shape
        for k in ("member", "program", "period", "has_tests", "tests", "lifts", "stats"):
            assert k in j, f"missing key {k}"
        # Member
        assert j["member"]["first_name"] == "Sam", f"expected first_name=Sam, got {j['member']}"
        # Has tests true for Sam (per problem statement seed)
        assert j["has_tests"] is True, "expected has_tests=True for Sam"
        assert isinstance(j["tests"], list) and len(j["tests"]) > 0
        # squat should be 80 -> 100 with +25%
        squat = next((t for t in j["tests"] if "squat" in t.get("name", "").lower() or t.get("key") == "squat"), None)
        assert squat is not None, f"squat test missing; tests={[t.get('name') for t in j['tests']]}"
        assert squat["week1"] == 80, squat
        assert squat["week12"] == 100, squat
        assert squat["change_pct"] == 25 or squat["change_pct"] == 25.0, squat
        assert squat["improved"] is True
        # Lifts
        assert isinstance(j["lifts"], list)
        for l in j["lifts"]:
            for k in ("exercise", "start", "best", "change_pct"):
                assert k in l
            assert l["best"] > l["start"]
        # Stats
        for sk in ("sessions", "total_volume", "weeks"):
            assert sk in j["stats"]
            assert isinstance(j["stats"][sk], (int, float))

    def test_member_report_no_data(self, jordan_auth):
        r = requests.get(f"{API}/member/report", headers=jordan_auth["headers"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        # jordan has no assessments -> has_tests should be False, no crash
        assert j["has_tests"] is False
        # lifts may be empty
        assert isinstance(j["lifts"], list)


# ---------- Share token (idempotent) ----------
class TestShareToken:
    def test_share_creates_token_and_is_idempotent(self, api, s, member_auth):
        r1 = s.post(f"{api}/report/share", headers=member_auth["headers"], json={})
        assert r1.status_code == 200, r1.text
        t1 = r1.json().get("token")
        assert t1 and isinstance(t1, str) and len(t1) >= 8
        # Same member -> same token
        r2 = s.post(f"{api}/report/share", headers=member_auth["headers"], json={})
        assert r2.status_code == 200
        t2 = r2.json().get("token")
        assert t1 == t2, f"expected idempotent token; got {t1} vs {t2}"

    def test_member_report_returns_share_token_after_creation(self, api, s, member_auth):
        s.post(f"{api}/report/share", headers=member_auth["headers"], json={})
        r = s.get(f"{api}/member/report", headers=member_auth["headers"])
        assert r.status_code == 200
        assert r.json().get("share_token"), "share_token should be populated after /report/share"


# ---------- Public share page ----------
class TestPublicShare:
    def _get_token(self, s, api, member_auth):
        r = s.post(f"{api}/report/share", headers=member_auth["headers"], json={})
        assert r.status_code == 200
        return r.json()["token"]

    def test_public_page_ok_no_auth(self, api, s, member_auth):
        token = self._get_token(s, api, member_auth)
        # NO auth header
        r = requests.get(f"{api}/share/report/{token}", timeout=30)
        assert r.status_code == 200
        html = r.text
        # First name only, not full name
        assert "Sam" in html, "expected 'Sam' in public html"
        assert "Sam Carter" not in html, "public page must NOT include the full name (privacy filter)"
        # No wellbeing on public
        assert "Wellbeing" not in html and "wellbeing" not in html, "public page must NOT include wellbeing data"
        # HYPER branding
        assert "HYPER" in html
        # It's HTML
        assert "<html" in html.lower() or "<!doctype" in html.lower()

    def test_public_page_bad_token_404(self):
        r = requests.get(f"{API}/share/report/notarealtoken12345", timeout=30)
        assert r.status_code == 404
        # still returns HTML message
        assert "<" in r.text


# ---------- Coach access ----------
class TestCoachReport:
    def _sam_id(self, api, s, coach_auth):
        members = s.get(f"{api}/coach/members", headers=coach_auth["headers"]).json()
        sam = next((m for m in members if (m.get("name") or "").lower().startswith("sam")), None)
        assert sam is not None, f"Sam not in coach's members: {[m.get('name') for m in members]}"
        return sam["id"]

    def test_coach_can_view_member_report(self, api, s, coach_auth):
        sam_id = self._sam_id(api, s, coach_auth)
        r = s.get(f"{api}/coach/member/{sam_id}/report", headers=coach_auth["headers"])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["member"]["first_name"] == "Sam"

    def test_member_cannot_use_coach_report_endpoint(self, api, s, member_auth):
        # 'u_member' is the seeded id for Sam (per problem statement)
        r = s.get(f"{api}/coach/member/u_member/report", headers=member_auth["headers"])
        assert r.status_code in (401, 403), f"expected 401/403 got {r.status_code}: {r.text}"

    def test_coach_can_share_for_owned_member(self, api, s, coach_auth):
        sam_id = self._sam_id(api, s, coach_auth)
        r = s.post(f"{api}/report/share", headers=coach_auth["headers"], json={"member_id": sam_id})
        assert r.status_code == 200
        assert r.json().get("token")

    def test_member_cannot_share_for_another_member(self, api, s, member_auth):
        # Try to share another member's report (jordan's user id — get it via coach first? use a wrong id)
        # Using a different real id from admin? Simplest: try 'u_admin' or any id != member's own
        r = s.post(f"{api}/report/share", headers=member_auth["headers"], json={"member_id": "u_admin"})
        assert r.status_code in (401, 403, 404), f"expected 403/404 got {r.status_code}"


# ---------- Light regression ----------
class TestRegression:
    def test_member_home_still_loads(self, api, s, member_auth):
        r = s.get(f"{api}/member/home", headers=member_auth["headers"])
        assert r.status_code == 200
        j = r.json()
        assert "current_week" in j and "streak" in j

    def test_coach_queue_still_loads(self, api, s, coach_auth):
        r = s.get(f"{api}/coach/queue", headers=coach_auth["headers"])
        assert r.status_code == 200
        assert "items" in r.json()
