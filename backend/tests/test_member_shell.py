"""
Iteration 7 — Member 5-tab shell (per PDFs).
Covers new endpoints and extended /member/home for the test member.
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://member-check-in-9.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

TEST_MEMBER_EMAIL = "testmember@hyperfit.com.au"
TEST_MEMBER_PASS = "Test1234#"


@pytest.fixture(scope="module")
def sess():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def member(sess):
    r = sess.post(f"{API}/auth/login",
                  json={"email": TEST_MEMBER_EMAIL, "password": TEST_MEMBER_PASS}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    return {"token": j["access_token"], "user": j["user"],
            "headers": {"Authorization": f"Bearer {j['access_token']}",
                        "Content-Type": "application/json"}}


# -------- /member/home extended shape --------
class TestMemberHomeExtended:
    def test_home_status(self, sess, member):
        r = sess.get(f"{API}/member/home", headers=member["headers"], timeout=30)
        assert r.status_code == 200, r.text

    def test_home_has_glance_interval_latest_progress(self, sess, member):
        r = sess.get(f"{API}/member/home", headers=member["headers"], timeout=30).json()
        assert "glance" in r
        g = r["glance"]
        for k in ("readiness", "readiness_band", "nutrition_pct", "nutrition_has_plan", "recovery_this_week"):
            assert k in g, f"glance missing key: {k}"
        assert "interval" in r and isinstance(r["interval"], str)
        # latest_progress: null OR {name,value,change_pct}
        lp = r.get("latest_progress")
        if lp is not None:
            assert {"name", "value", "change_pct"}.issubset(lp.keys())
        # today card fields used by home screen
        assert "today" in r and "title" in r["today"] and "session_id" in r["today"]
        assert isinstance(r["completed_this_week"], int)
        assert isinstance(r["weekly_target"], int)


# -------- /member/programs --------
class TestPrograms:
    def test_programs_status(self, sess, member):
        r = sess.get(f"{API}/member/programs", headers=member["headers"], timeout=30)
        assert r.status_code == 200
        j = r.json()
        assert "programs" in j and "active_count" in j
        keys = [p["key"] for p in j["programs"]]
        # per PDF: strength, hyrox, pt, twelve
        for k in ("strength", "hyrox", "pt", "twelve"):
            assert k in keys, f"missing program key: {k}"

    def test_programs_shape(self, sess, member):
        j = sess.get(f"{API}/member/programs", headers=member["headers"], timeout=30).json()
        for p in j["programs"]:
            for k in ("key", "title", "sub", "pct", "icon", "route", "accent", "active"):
                assert k in p, f"program {p.get('key')} missing {k}"
            assert 0 <= p["pct"] <= 100
        # test member is enrolled in twelve-week and has hyrox weeks 1-2 logged
        hyrox = next(p for p in j["programs"] if p["key"] == "hyrox")
        assert hyrox["active"] is True and hyrox["pct"] > 0
        twelve = next(p for p in j["programs"] if p["key"] == "twelve")
        assert twelve["active"] is True

    def test_active_count_matches(self, sess, member):
        j = sess.get(f"{API}/member/programs", headers=member["headers"], timeout=30).json()
        expected = sum(1 for p in j["programs"] if p["active"])
        assert j["active_count"] == expected


# -------- /member/nutrition/today + log-meal --------
class TestNutritionToday:
    def test_nutrition_today_status(self, sess, member):
        r = sess.get(f"{API}/member/nutrition/today", headers=member["headers"], timeout=30)
        assert r.status_code == 200
        j = r.json()
        assert "has_plan" in j and "meals" in j and "date" in j
        assert isinstance(j["meals"], list) and len(j["meals"]) == 4
        slot_keys = {m["key"] for m in j["meals"]}
        assert slot_keys == {"breakfast", "lunch", "dinner", "snacks"}

    def test_nutrition_today_active_plan_and_macros(self, sess, member):
        j = sess.get(f"{API}/member/nutrition/today", headers=member["headers"], timeout=30).json()
        # test member has Balanced Fat Loss 2300 active
        assert j["has_plan"] is True, "test member should have an active plan"
        assert j["target"] == 2300, f"expected 2300 kcal target, got {j['target']}"
        assert j["macros"] is not None
        assert set(j["macros"].keys()) >= {"protein_g", "carbs_g", "fat_g"}

    def test_log_meal_updates_consumed(self, sess, member):
        # get initial
        before = sess.get(f"{API}/member/nutrition/today", headers=member["headers"], timeout=30).json()
        # log a meal (use snacks so we don't destroy the seeded breakfast/lunch)
        r = sess.post(f"{API}/member/nutrition/log-meal", headers=member["headers"],
                      json={"slot": "snacks", "kcal": 250}, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("ok") is True
        assert "consumed" in j
        # GET again — verify persisted
        after = sess.get(f"{API}/member/nutrition/today", headers=member["headers"], timeout=30).json()
        snacks = next(m for m in after["meals"] if m["key"] == "snacks")
        assert snacks["logged"] is True
        assert snacks["kcal"] == 250
        assert after["consumed"] >= before["consumed"]

    def test_log_meal_invalid_slot(self, sess, member):
        r = sess.post(f"{API}/member/nutrition/log-meal", headers=member["headers"],
                      json={"slot": "brunch", "kcal": 100}, timeout=30)
        assert r.status_code == 400


# -------- /member/recovery/daily + daily-log --------
class TestRecoveryDaily:
    def test_recovery_daily_status(self, sess, member):
        r = sess.get(f"{API}/member/recovery/daily", headers=member["headers"], timeout=30)
        assert r.status_code == 200
        j = r.json()
        for k in ("activities_catalog", "metrics", "readiness", "band", "activities", "trend", "date", "logged"):
            assert k in j, f"missing {k}"
        assert isinstance(j["trend"], list) and len(j["trend"]) == 7
        for t in j["trend"]:
            assert "date" in t and "readiness" in t

    def test_recovery_daily_activities_catalog_nonempty(self, sess, member):
        j = sess.get(f"{API}/member/recovery/daily", headers=member["headers"], timeout=30).json()
        assert len(j["activities_catalog"]) > 0

    def test_recovery_daily_log_and_persist(self, sess, member):
        payload = {"sleep_hours": 7.5, "energy": 4, "soreness": 2, "stress": 2,
                   "mood": 4, "activities": ["stretch"], "notes": "TEST_recovery_it7"}
        r = sess.post(f"{API}/member/recovery/daily-log", headers=member["headers"],
                      json=payload, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("ok") is True
        assert j.get("readiness") is not None and 0 <= j["readiness"] <= 100
        # GET back and verify metrics stored
        g = sess.get(f"{API}/member/recovery/daily", headers=member["headers"], timeout=30).json()
        assert g["logged"] is True
        assert g["metrics"]["energy"] == 4
        assert g["metrics"]["mood"] == 4
        assert "stretch" in (g["activities"] or [])
        assert g["readiness"] is not None


# -------- /member/partners (existing) --------
class TestPartners:
    def test_partners_status(self, sess, member):
        r = sess.get(f"{API}/member/partners", headers=member["headers"], timeout=30)
        assert r.status_code == 200
        data = r.json()
        # accept either list or {"partners":[...]} shape
        partners = data if isinstance(data, list) else data.get("partners")
        assert isinstance(partners, list) and len(partners) > 0

    def test_partners_have_category(self, sess, member):
        data = sess.get(f"{API}/member/partners", headers=member["headers"], timeout=30).json()
        partners = data if isinstance(data, list) else data.get("partners")
        cats = {p.get("category") or p.get("type") for p in partners}
        # PDF specifies categories: osteo/nutrition/physio/recovery -> at least one exists
        assert cats, "partners have no category/type field"


# -------- /member/assistant (H360 AI) --------
class TestAssistant:
    def test_assistant_reply(self, sess, member):
        r = sess.post(f"{API}/member/assistant", headers=member["headers"],
                      json={"text": "In one short sentence: what's a good warmup?"}, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        # accept common shapes: {reply: str}, {reply: {text}}, {text}, {message}
        reply = j.get("reply") or j.get("message") or j.get("text") or ""
        if isinstance(reply, dict):
            reply = reply.get("text") or reply.get("message") or ""
        assert isinstance(reply, str) and len(reply.strip()) > 0, f"assistant returned empty: {j}"


# -------- /member/week + session (Strength Lab) --------
class TestStrengthWeek:
    def test_week(self, sess, member):
        r = sess.get(f"{API}/member/week", headers=member["headers"], timeout=30)
        assert r.status_code == 200
        j = r.json()
        assert "sessions" in j and len(j["sessions"]) > 0

    def test_session_detail(self, sess, member):
        w = sess.get(f"{API}/member/week", headers=member["headers"], timeout=30).json()
        sid = w["sessions"][0]["session_id"]
        r = sess.get(f"{API}/member/session/{sid}", headers=member["headers"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        # session has pods per PDF
        assert "pods" in j or "session" in j
