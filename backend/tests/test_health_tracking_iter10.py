"""Iteration 10 backend tests: Health & Tracking (body stats + daily metrics)."""
import os
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "http://127.0.0.1:8001").rstrip("/")
API = f"{BASE_URL}/api"

MEMBER_EMAIL = "testmember@hyperfit.com.au"
MEMBER_PASSWORD = "Test1234#"


@pytest.fixture(scope="module")
def member_headers():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD}, timeout=30)
    assert r.status_code == 200, f"member login failed: {r.status_code} {r.text}"
    tok = r.json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


# ----- GET /api/member/health-tracking -----
class TestHealthTrackingGet:
    def test_get_health_tracking_shape(self, member_headers):
        r = requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        # required top-level keys
        for k in ("date", "logged", "height_cm", "latest_weight", "bmi", "metrics", "trend"):
            assert k in d, f"missing key {k}"
        # metrics has expected sub-keys
        for k in ("weight_kg", "sleep_hours", "water_glasses", "steps", "resting_hr"):
            assert k in d["metrics"], f"metrics missing {k}"
        # trend items shape
        assert isinstance(d["trend"], list)
        for t in d["trend"]:
            assert "date" in t and "weight_kg" in t

    def test_weights_build_a_trend(self, member_headers):
        """Weights logged on different days come back as a trend, newest last.

        This used to rely on three weights seeded into a demo account; the
        database has since been reset, so the test logs its own.
        """
        from datetime import date, timedelta
        # Days counted back from the club's today, which the server reports.
        # This PC's clock can be a day ahead of it, and a "today" written from
        # the wrong day sorts after the real one and breaks the other tests.
        server_today = date.fromisoformat(
            requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30).json()["date"])
        days = [(server_today - timedelta(days=n)).isoformat() for n in (6, 5, 4)]
        for day, kg in zip(days, (77.0, 76.6, 76.2)):
            r = requests.post(f"{API}/member/health-tracking/log", headers=member_headers,
                              json={"weight_kg": kg, "date": day}, timeout=30)
            assert r.status_code == 200, r.text

        d = requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30).json()
        logged = {t["date"]: t.get("weight_kg") for t in d["trend"]}
        for day, kg in zip(days, (77.0, 76.6, 76.2)):
            assert logged.get(day) == kg, f"{day} missing from the trend: {d['trend']}"


# ----- POST /api/member/health-tracking/log -----
class TestHealthTrackingPost:
    def test_full_log_persists_and_reflects_on_get(self, member_headers):
        # send a full payload
        payload = {
            "weight_kg": 75.8,
            "height_cm": 178.0,
            "sleep_hours": 7.5,
            "water_glasses": 6,
            "steps": 8200,
            "resting_hr": 58,
        }
        r = requests.post(f"{API}/member/health-tracking/log", json=payload, headers=member_headers, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("ok") is True

        # verify GET reflects it
        r2 = requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30)
        d = r2.json()
        m = d["metrics"]
        assert m["weight_kg"] == 75.8
        assert m["sleep_hours"] == 7.5
        assert m["water_glasses"] == 6
        assert m["steps"] == 8200
        assert m["resting_hr"] == 58
        assert d["height_cm"] == 178.0
        # bmi should compute
        assert d["bmi"] is not None
        # today's log should be included in trend (last entry)
        assert d["trend"][-1]["weight_kg"] == 75.8

    def test_partial_update_does_not_overwrite_others_to_null(self, member_headers):
        # only update sleep -> previously set steps, weight, hr should remain
        r = requests.post(f"{API}/member/health-tracking/log", json={"sleep_hours": 8.1},
                          headers=member_headers, timeout=30)
        assert r.status_code == 200

        r2 = requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30)
        m = r2.json()["metrics"]
        assert m["sleep_hours"] == 8.1, "sleep should be updated"
        # everything else should still be set (not None) from previous test
        assert m["weight_kg"] is not None, "weight should not be wiped by partial update"
        assert m["steps"] is not None, "steps should not be wiped by partial update"
        assert m["resting_hr"] is not None, "resting_hr should not be wiped by partial update"
        assert m["water_glasses"] is not None, "water_glasses should not be wiped by partial update"

    def test_height_only_update_persists_to_profile(self, member_headers):
        r = requests.post(f"{API}/member/health-tracking/log",
                          json={"height_cm": 179.5},
                          headers=member_headers, timeout=30)
        assert r.status_code == 200
        r2 = requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30)
        assert r2.json()["height_cm"] == 179.5

    def test_water_zero_saves_as_zero_not_null(self, member_headers):
        # water_glasses = 0 should save, not be treated as null
        r = requests.post(f"{API}/member/health-tracking/log", json={"water_glasses": 0},
                          headers=member_headers, timeout=30)
        assert r.status_code == 200
        r2 = requests.get(f"{API}/member/health-tracking", headers=member_headers, timeout=30)
        assert r2.json()["metrics"]["water_glasses"] == 0


# ----- Auth guard -----
class TestHealthTrackingAuth:
    def test_get_requires_auth(self):
        r = requests.get(f"{API}/member/health-tracking", timeout=30)
        assert r.status_code in (401, 403)

    def test_post_requires_auth(self):
        r = requests.post(f"{API}/member/health-tracking/log", json={"weight_kg": 70}, timeout=30)
        assert r.status_code in (401, 403)
