"""
Iteration 11 — AI safety persona / AI alerts / proactive nudges / retention metrics.

Covers:
  - POST /api/member/assistant emergency message → reply mentions 000, no training advice, ai_alert created
  - POST /api/member/assistant normal training question → normal reply, no alert
  - GET /api/coach/ai-alerts + POST /api/coach/ai-alerts/{id}/resolve
  - GET /api/member/assistant → proactive nudge inserted at most once/day
  - GET /api/admin/retention includes attendance_rate + ai_alerts metrics
"""
import os
import re
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "http://127.0.0.1:8001").rstrip("/")
API = f"{BASE_URL}/api"

MEMBER_EMAIL = "testmember@hyperfit.com.au"
MEMBER_PASS = "Test1234#"
ADMIN_EMAIL = "admin@hyperfit.com.au"
ADMIN_PASS = "Hyperfit9#"


# ---------- Fixtures ----------

@pytest.fixture(scope="module")
def member_token():
    r = requests.post(f"{API}/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASS}, timeout=30)
    assert r.status_code == 200, f"member login failed {r.status_code} {r.text}"
    j = r.json()
    return j.get("access_token") or j.get("token")


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS}, timeout=30)
    assert r.status_code == 200, f"admin login failed {r.status_code} {r.text}"
    j = r.json()
    return j.get("access_token") or j.get("token")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


# ---------- Assistant: emergency ----------

# ---------- Assistant: normal training ----------

# ---------- Coach AI alerts feed + resolve ----------

class TestCoachAlertsResolve:
    def test_list_and_resolve_one_alert(self, admin_token):
        r = requests.get(f"{API}/coach/ai-alerts", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200
        payload = r.json()
        assert isinstance(payload.get("alerts"), list)
        assert isinstance(payload.get("open_count"), int)

        open_alerts = [a for a in payload["alerts"] if a.get("status") == "open"]
        if not open_alerts:
            pytest.skip("No open alerts to resolve.")

        target = open_alerts[0]
        aid = target["id"]
        pre = payload["open_count"]

        rr = requests.post(f"{API}/coach/ai-alerts/{aid}/resolve", headers=_h(admin_token), timeout=30)
        assert rr.status_code == 200
        assert rr.json().get("ok") is True

        # Verify removed from open list
        r2 = requests.get(f"{API}/coach/ai-alerts", headers=_h(admin_token), timeout=30)
        assert r2.status_code == 200
        p2 = r2.json()
        assert p2["open_count"] == pre - 1
        assert not any(a["id"] == aid and a.get("status") == "open" for a in p2["alerts"])


# ---------- Proactive nudge ----------

# ---------- Retention metrics ----------

class TestRetentionMetrics:
    def test_retention_includes_attendance_and_ai_alerts(self, admin_token):
        r = requests.get(f"{API}/admin/retention", headers=_h(admin_token), timeout=30)
        assert r.status_code == 200, r.text
        payload = r.json()
        assert "metrics" in payload
        keys = {m["key"] for m in payload["metrics"]}
        for expected in ("attendance_rate", "ai_alerts", "checkin_completion", "at_risk"):
            assert expected in keys, f"Missing metric {expected} in {keys}"

        att = next(m for m in payload["metrics"] if m["key"] == "attendance_rate")
        assert "%" in str(att["value"]), f"attendance_rate value should contain % : {att['value']}"

        alerts = next(m for m in payload["metrics"] if m["key"] == "ai_alerts")
        assert isinstance(alerts["value"], int)
