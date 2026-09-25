"""Iteration 9 backend tests — feature batch:
  1) session metrics (meps/effort/duration_min/kcal/session_notes) on workout-log
  2) Boxing: single class, heart-rate only (avg/max BPM) + history
  3) Recovery revamp: only recovery_boots/hot_plunge/cold_plunge/sauna with `target`;
     activity_log{key:{rounds,minutes}} persistence
  4) 12-Week program: week_sessions = 6 (2 strength / 2 running / 2 endurance) + enroll
  5) Boxing is no longer a class, but its logging still works
  6) Community events GET/POST(staff-only)/DELETE
  7) Coach send-report with recipient=member|parent (endpoint exists & role-guarded)
"""
import os
import pytest
import requests

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL",
                     "http://127.0.0.1:8001").rstrip("/")
API = f"{BASE}/api"

MEMBER = ("testmember@hyperfit.com.au", "Test1234#")
ADMIN = ("admin@hyperfit.com.au", "Hyperfit9#")


def _login(email, password):
    r = requests.post(f"{API}/auth/login",
                      json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login {email}: {r.status_code} {r.text}"
    j = r.json()
    return j["access_token"], j["user"]


@pytest.fixture(scope="session")
def member():
    tok, u = _login(*MEMBER)
    return {"tok": tok, "u": u, "h": {"Authorization": f"Bearer {tok}",
                                       "Content-Type": "application/json"}}


@pytest.fixture(scope="session")
def admin():
    tok, u = _login(*ADMIN)
    return {"tok": tok, "u": u, "h": {"Authorization": f"Bearer {tok}",
                                       "Content-Type": "application/json"}}


# ---------- 1) session metrics on workout-log ----------
class TestSessionMetrics:
    SID = "sess_12_run_1"  # running session, no pods → metrics-only
    WEEK = 9

    def test_post_workout_log_with_metrics(self, member):
        payload = {"session_id": self.SID, "session_title": "Running · Tempo",
                   "week": self.WEEK, "day": "tuesday", "entries": [],
                   "meps": 34, "effort": 7.5, "duration_min": 42, "kcal": 410,
                   "session_notes": "TEST_iter9 metrics run"}
        r = requests.post(f"{API}/member/workout-log", headers=member["h"],
                          json=payload, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("ok") is True

    def test_get_session_reloads_metrics(self, member):
        r = requests.get(f"{API}/member/session/{self.SID}?week={self.WEEK}",
                         headers=member["h"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("existing_log"), "existing_log must be present after log"
        el = j["existing_log"]
        assert el["meps"] == 34
        assert el["effort"] == 7.5
        assert el["duration_min"] == 42
        assert el["kcal"] == 410
        assert el["session_notes"] == "TEST_iter9 metrics run"


# ---------- 2) Boxing HR only ----------
class TestBoxing:
    WEEK = 3

    def test_boxing_get_initial(self, member):
        r = requests.get(f"{API}/member/boxing", headers=member["h"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        for k in ("week", "current_week", "existing", "sessions_logged", "history"):
            assert k in j, f"missing {k}"
        assert isinstance(j["history"], list)

    def test_boxing_post_and_history(self, member):
        # Boxing moved from typed heart rate to the MyZone figures members
        # read off the belt display.
        payload = {"week": self.WEEK, "meps": 24, "effort": 78, "duration_min": 45, "kcal": 410,
                   "notes": "TEST_iter9 boxing session"}
        r = requests.post(f"{API}/member/boxing/log", headers=member["h"],
                          json=payload, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True

        r2 = requests.get(f"{API}/member/boxing?week={self.WEEK}",
                          headers=member["h"], timeout=30)
        assert r2.status_code == 200
        j = r2.json()
        assert j["existing"] is not None
        assert j["existing"]["meps"] == 24
        assert j["existing"]["effort"] == 78
        assert j["existing"]["duration_min"] == 45
        # history contains our week
        weeks = [h["week"] for h in j["history"]]
        assert self.WEEK in weeks


# ---------- 3) Recovery revamp ----------
class TestRecovery:
    EXPECTED_KEYS = {"recovery_boots", "hot_plunge", "cold_plunge", "sauna"}
    EXPECTED_TARGETS = {"recovery_boots": 1, "hot_plunge": 3, "cold_plunge": 3, "sauna": 1}

    def test_daily_catalog(self, member):
        r = requests.get(f"{API}/member/recovery/daily", headers=member["h"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        cat = j["activities_catalog"]
        keys = {a["key"] for a in cat}
        assert keys == self.EXPECTED_KEYS, f"unexpected activities: {keys}"
        assert "mobility" not in keys and "rest_day" not in keys
        for a in cat:
            assert a["target"] == self.EXPECTED_TARGETS[a["key"]], a
            for f in ("key", "name", "icon", "accent", "target"):
                assert f in a

    def test_daily_log_activity_log(self, member):
        payload = {"activity_log": {
            "recovery_boots": {"rounds": 1, "minutes": 15},
            "cold_plunge": {"rounds": 2, "minutes": 6},
            "sauna": {"rounds": 1, "minutes": 12},
        }, "notes": "TEST_iter9 recovery"}
        r = requests.post(f"{API}/member/recovery/daily-log",
                          headers=member["h"], json=payload, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True

        r2 = requests.get(f"{API}/member/recovery/daily",
                          headers=member["h"], timeout=30)
        j = r2.json()
        assert j["logged"] is True
        al = j["activity_log"]
        assert al["recovery_boots"] == {"rounds": 1, "minutes": 15}
        assert al["cold_plunge"] == {"rounds": 2, "minutes": 6}
        assert al["sauna"] == {"rounds": 1, "minutes": 12}


# ---------- 4) 12-Week program ----------
class TestTwelveWeek:
    def test_enroll_sets_prog_12wk(self, member):
        r = requests.post(f"{API}/member/twelve-week/enroll",
                          headers=member["h"], timeout=30)
        assert r.status_code == 200, r.text
        # confirm via /twelve-week returns enrolled
        r2 = requests.get(f"{API}/member/twelve-week",
                          headers=member["h"], timeout=30)
        j = r2.json()
        assert j["enrolled"] is True
        assert j["total_weeks"] == 12

    def test_week_sessions_shape(self, member):
        r = requests.get(f"{API}/member/twelve-week",
                         headers=member["h"], timeout=30)
        j = r.json()
        ws = j.get("week_sessions") or []
        assert len(ws) == 6, f"expected 6 week_sessions, got {len(ws)}: {ws}"
        cats = [s["category"] for s in ws]
        assert cats.count("strength") == 2, cats
        assert cats.count("running") == 2, cats
        assert cats.count("endurance") == 2, cats
        for s in ws:
            for f in ("session_id", "title", "day", "category", "logged"):
                assert f in s, s
            assert isinstance(s["logged"], bool)


# ---------- 5) Boxing is a facility, not a tracked program ----------
class TestBoxingNotAProgram:
    def test_boxing_is_back_with_a_way_in(self, member):
        """The Boxing screen existed but nothing linked to it, so nobody could
        reach it. It is on the Programs tab again, pointing at its own screen
        rather than at a session with no pods to fill in."""
        r = requests.get(f"{API}/member/classes", headers=member["h"], timeout=30)
        assert r.status_code == 200
        card = next((c for c in r.json()["classes"] if c["key"] == "boxing"), None)
        assert card and card["route"] == "/(member)/boxing"
        assert card["sessions"] == []

    def test_boxing_logging_still_works(self, member):
        """The Hyper Chamber screen and members' logged rounds are untouched."""
        r = requests.get(f"{API}/member/boxing", headers=member["h"], timeout=30)
        assert r.status_code == 200, r.text


# ---------- 6) Community events ----------
class TestCommunityEvents:
    _created_id = None

    def test_get_events_member(self, member):
        r = requests.get(f"{API}/community/events",
                         headers=member["h"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert "events" in j and isinstance(j["events"], list)
        assert j.get("is_staff") is False

    def test_member_cannot_post(self, member):
        r = requests.post(f"{API}/community/events", headers=member["h"],
                          json={"title": "TEST_iter9 nope"}, timeout=30)
        assert r.status_code == 403, f"expected 403 got {r.status_code} {r.text}"

    def test_admin_can_post(self, admin):
        # Relative, not a fixed day: members are only shown upcoming events, so a
        # hard-coded date silently turns this into a test of the past-event filter.
        from datetime import date, timedelta
        when = (date.today() + timedelta(days=30)).isoformat()
        r = requests.post(f"{API}/community/events", headers=admin["h"],
                          json={"title": "TEST_iter9 Community Meetup",
                                "date": when,
                                "body": "TEST_iter9 details"}, timeout=30)
        assert r.status_code == 200, r.text
        ev = r.json()["event"]
        assert ev["title"] == "TEST_iter9 Community Meetup"
        assert ev["date"] == when
        TestCommunityEvents._created_id = ev["id"]

    def test_event_visible_to_member(self, member):
        assert TestCommunityEvents._created_id is not None
        r = requests.get(f"{API}/community/events",
                         headers=member["h"], timeout=30)
        assert r.status_code == 200
        ids = [e["id"] for e in r.json()["events"]]
        assert TestCommunityEvents._created_id in ids

    def test_admin_delete_event(self, admin, member):
        eid = TestCommunityEvents._created_id
        assert eid
        r = requests.delete(f"{API}/community/events/{eid}",
                            headers=admin["h"], timeout=30)
        assert r.status_code == 200
        assert r.json()["ok"] is True
        # ensure it disappears
        r2 = requests.get(f"{API}/community/events",
                          headers=member["h"], timeout=30)
        ids = [e["id"] for e in r2.json()["events"]]
        assert eid not in ids


# ---------- 7) Coach send-report ----------
class TestCoachSendReport:
    def test_member_cannot_send(self, member):
        # any member_id — must be blocked by role guard before body validation
        r = requests.post(f"{API}/coach/member/{member['u']['id']}/send-report",
                          headers=member["h"],
                          json={"recipient": "member"}, timeout=30)
        assert r.status_code in (401, 403), f"expected 401/403 got {r.status_code}"

    def test_admin_send_recipient_member(self, admin, member):
        mid = member["u"]["id"]
        r = requests.post(f"{API}/coach/member/{mid}/send-report",
                          headers=admin["h"],
                          json={"recipient": "member"}, timeout=30)
        # Preview email provider may 400/502 but must not 500 or 404, and endpoint must accept the role
        assert r.status_code != 500, f"unexpected 500: {r.text}"
        assert r.status_code != 404, f"endpoint missing: {r.text}"
        assert r.status_code in (200, 202, 400, 422, 502), \
            f"status {r.status_code} body {r.text}"

    def test_admin_send_recipient_parent(self, admin, member):
        mid = member["u"]["id"]
        r = requests.post(f"{API}/coach/member/{mid}/send-report",
                          headers=admin["h"],
                          json={"recipient": "parent",
                                "email": "test_parent@example.com"},
                          timeout=30)
        assert r.status_code != 500, f"unexpected 500: {r.text}"
        assert r.status_code != 404, f"endpoint missing: {r.text}"
        assert r.status_code in (200, 202, 400, 422, 502), \
            f"status {r.status_code} body {r.text}"
