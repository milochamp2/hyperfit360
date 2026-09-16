"""
HYPERFIT360 iteration 8 backend tests

Coverage:
  - Auth login (regression)
  - Classes list + detail (strength, hyrox) with pathways
  - Class detail 404 for bad key
  - Workout log with machine label + avg_bpm/max_bpm; per-session log id;
    previous-performance across weeks
  - 12-week weekly recovery GET/POST; logged flag flips true
  - Assistant POST returns plain text (no markdown/emoji); GET history
  - Partners contains 'Nutrition Warehouse Ringwood' (filter=nutrition, action='Visit website')
    and filters include 'coaching'
  - Strength session GET/log regression
  - HYROX + report regression
"""
import os
import re
import pytest
import requests
from pathlib import Path


def _load_frontend_env():
    env_file = Path("/app/frontend/.env")
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        os.environ.setdefault(k.strip(), v)


_load_frontend_env()
_BACKEND = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
assert _BACKEND, "EXPO_PUBLIC_BACKEND_URL not set (checked /app/frontend/.env)"
BASE_URL = _BACKEND.rstrip("/") + "/api"
QA_EMAIL = "qa_member@hyperfit.com.au"
QA_PASS = "Qa1234#pass"
ADMIN_EMAIL = "admin@hyperfit.com.au"
ADMIN_PASS = "Hyperfit9#"


@pytest.fixture(scope="module")
def member_token():
    r = requests.post(f"{BASE_URL}/auth/login",
                      json={"email": QA_EMAIL, "password": QA_PASS}, timeout=20)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    j = r.json()
    tok = j.get("access_token") or j.get("token")
    assert tok, f"no token in login response: {j}"
    return tok


@pytest.fixture(scope="module")
def hdr(member_token):
    return {"Authorization": f"Bearer {member_token}", "Content-Type": "application/json"}


# --------------------------- Auth regression ---------------------------
class TestAuthRegression:
    def test_admin_login(self):
        r = requests.post(f"{BASE_URL}/auth/login",
                          json={"email": ADMIN_EMAIL, "password": ADMIN_PASS}, timeout=20)
        assert r.status_code == 200
        assert r.json().get("access_token") or r.json().get("token")

    def test_member_login(self, member_token):
        assert isinstance(member_token, str) and len(member_token) > 10


# --------------------------- Classes list & detail ---------------------------
class TestClasses:
    def test_classes_list_shape(self, hdr):
        r = requests.get(f"{BASE_URL}/member/classes", headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        assert "classes" in j and "pathways" in j
        keys = [c["key"] for c in j["classes"]]
        for k in ("strength", "hyrox"):
            assert k in keys, f"missing class {k} in {keys}"
        for c in j["classes"]:
            for f in ("tag", "logo", "accent", "session_count"):
                assert f in c, f"missing {f} on class {c['key']}"
        pkeys = [p["key"] for p in j["pathways"]]
        assert "twelve" in pkeys
        assert "pt" in pkeys

    def test_class_detail_strength(self, hdr):
        r = requests.get(f"{BASE_URL}/member/classes/strength", headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        assert j["key"] == "strength"
        assert isinstance(j["sessions"], list) and len(j["sessions"]) >= 1
        for f in ("session_id", "title", "pods", "machine_pods", "logged_weeks", "next_week"):
            assert f in j["sessions"][0], f"missing {f} in strength session[0]"

    def test_retired_classes_are_gone(self, hdr):
        """Engine and Boxing are no longer tracked. Hybrid came back as a tracked
        class (Core, Power and X), so it must be present now."""
        r = requests.get(f"{BASE_URL}/member/classes", headers=hdr, timeout=20)
        keys = [c["key"] for c in r.json()["classes"]]
        for k in ("engine", "boxing"):
            assert k not in keys, f"{k} should no longer be a class"
        assert "hybrid" in keys

    @pytest.mark.parametrize("key", ["strength", "hyrox"])
    def test_class_detail_others(self, hdr, key):
        r = requests.get(f"{BASE_URL}/member/classes/{key}", headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        assert j["key"] == key

    def test_class_detail_404(self, hdr):
        r = requests.get(f"{BASE_URL}/member/classes/does_not_exist", headers=hdr, timeout=20)
        assert r.status_code == 404


# --------------------------- Workout log w/ machine + HR ---------------------------
def _log_payload(session_id: str, session_title: str, week: int,
                 exercise_id: str, machine_a: str, machine_b: str,
                 avg_bpm: int, max_bpm: int, top_load: float = 40):
    return {
        "session_id": session_id,
        "session_title": session_title,
        "week": week,
        "day": "tuesday",
        "avg_bpm": avg_bpm,
        "max_bpm": max_bpm,
        "entries": [{
            "exercise_id": exercise_id,
            "exercise_name": "Test Exercise",
            "sets": [
                {"load": top_load, "reps": 10, "rpe": 7, "machine": machine_a},
                {"load": top_load - 5, "reps": 10, "rpe": 7, "machine": machine_a},
                {"load": top_load - 5, "reps": 10, "rpe": 7, "machine": machine_b},
            ],
        }],
    }


class TestWorkoutLogMachineHR:
    """Two engine sessions in the same week must yield different log IDs
    (log_{uid}_{session_id}_{week})."""

    _s1 = "sess_engine_a"
    _s2 = "sess_engine_b"
    _week = 5

    def test_log_session1_week5_persists(self, hdr):
        p = _log_payload(self._s1, "Engine · Intervals", self._week,
                         "ex_eng_row", "Machine 1", "Machine 2", 148, 178, 60)
        r = requests.post(f"{BASE_URL}/member/workout-log", headers=hdr, json=p, timeout=20)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] is True
        # 60*10 + 55*10 + 55*10 = 1700
        assert j["volume"] == 1700

    def test_reload_shows_hr_and_machine_labels(self, hdr):
        r = requests.get(f"{BASE_URL}/member/session/{self._s1}?week={self._week}",
                         headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        el = j.get("existing_log")
        assert el is not None, "existing_log missing after POST"
        assert el.get("avg_bpm") == 148
        assert el.get("max_bpm") == 178
        machines = {s.get("machine") for e in el["entries"] for s in e["sets"]}
        assert "Machine 1" in machines and "Machine 2" in machines

    def test_second_session_same_week_does_not_collide(self, hdr):
        # session B in the same week: must produce a distinct log id
        p = _log_payload(self._s2, "Engine · Threshold", self._week,
                         "ex_eng_run", "Machine 1", "Machine 2", 140, 170, 30)
        r = requests.post(f"{BASE_URL}/member/workout-log", headers=hdr, json=p, timeout=20)
        assert r.status_code == 200

        # session 1 must still show its original values (not clobbered)
        r1 = requests.get(f"{BASE_URL}/member/session/{self._s1}?week={self._week}",
                          headers=hdr, timeout=20)
        assert r1.status_code == 200
        el1 = r1.json()["existing_log"]
        assert el1["session_id"] == self._s1
        assert el1["avg_bpm"] == 148

        r2 = requests.get(f"{BASE_URL}/member/session/{self._s2}?week={self._week}",
                          headers=hdr, timeout=20)
        assert r2.status_code == 200
        el2 = r2.json()["existing_log"]
        assert el2["session_id"] == self._s2
        assert el2["avg_bpm"] == 140

    def test_previous_performance_across_weeks(self, hdr):
        # Post week 6, then check that week 7 shows previous top set from week 6
        p6 = _log_payload(self._s1, "Engine · Intervals", 6,
                          "ex_eng_row", "M1", "M2", 150, 180, 70)
        r = requests.post(f"{BASE_URL}/member/workout-log", headers=hdr, json=p6, timeout=20)
        assert r.status_code == 200

        r7 = requests.get(f"{BASE_URL}/member/session/{self._s1}?week=7",
                          headers=hdr, timeout=20)
        assert r7.status_code == 200
        pods = r7.json()["session"]["pods"]
        target = next((p for p in pods if p["exercise_id"] == "ex_eng_row"), None)
        assert target is not None, "ex_eng_row pod missing"
        prev = target.get("previous")
        assert prev is not None, "no previous performance carried across weeks"
        assert prev["week"] == 6
        assert prev["top_set"]["load"] == 70


# --------------------------- 12-week weekly recovery ---------------------------
class TestTwelveWeekRecovery:
    def test_get_shape(self, hdr):
        r = requests.get(f"{BASE_URL}/member/twelve-week/recovery", headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        for f in ("week", "activities_catalog", "logged", "metrics", "trend"):
            assert f in j
        assert isinstance(j["activities_catalog"], list) and len(j["activities_catalog"]) == 6

    def test_post_and_reget_shows_logged_true(self, hdr):
        payload = {"sleep_hours": 7.5, "energy": 4, "soreness": 2, "stress": 2,
                   "mood": 4, "activities": ["stretch", "walk"], "notes": "TEST_it8_weekly"}
        r = requests.post(f"{BASE_URL}/member/twelve-week/recovery",
                          headers=hdr, json=payload, timeout=20)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] is True
        assert isinstance(j["readiness"], int)
        assert 0 <= j["readiness"] <= 100

        r2 = requests.get(f"{BASE_URL}/member/twelve-week/recovery", headers=hdr, timeout=20)
        assert r2.status_code == 200
        j2 = r2.json()
        assert j2["logged"] is True
        assert j2["metrics"]["energy"] == 4
        assert j2["notes"] == "TEST_it8_weekly"


# --------------------------- AI assistant (coach/PT plain text) ---------------------------
_MD_RE = re.compile(r"\*\*|__|```")
_EMOJI_RE = re.compile(
    r"[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U00002B00-\U00002BFF]"
)


class TestAssistant:
    def test_history_get(self, hdr):
        r = requests.get(f"{BASE_URL}/member/assistant", headers=hdr, timeout=20)
        assert r.status_code == 200
        assert "messages" in r.json()

    def test_post_returns_plain_text_reply(self, hdr):
        payload = {"text": "Give me one sentence coach greeting for the week."}
        r = requests.post(f"{BASE_URL}/member/assistant",
                          headers=hdr, json=payload, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert "reply" in j
        # reply is a message doc { id, member_id, role, text, created_at }
        rep = j["reply"]
        assert isinstance(rep, dict) and rep.get("role") == "assistant"
        txt = rep.get("text") or ""
        assert isinstance(txt, str) and len(txt) > 0
        assert not _MD_RE.search(txt), f"markdown found in reply: {txt!r}"
        assert not _EMOJI_RE.search(txt), f"emoji found in reply: {txt!r}"


# --------------------------- Partners (Nutrition Warehouse Ringwood + coaching) ---------------------------
class TestPartners:
    def test_partners_list(self, hdr):
        r = requests.get(f"{BASE_URL}/member/partners", headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        assert "partners" in j and "filters" in j
        assert "coaching" in j["filters"], f"coaching missing from filters {j['filters']}"

        by_name = {p["name"]: p for p in j["partners"]}
        assert "Nutrition Warehouse Ringwood" in by_name, list(by_name)
        nw = by_name["Nutrition Warehouse Ringwood"]
        assert nw["filter"] == "nutrition"
        assert nw["action"] == "Visit website"
        assert isinstance(nw.get("link"), str) and nw["link"].startswith("http")


# --------------------------- Regression: strength session, HYROX, report ---------------------------
class TestRegression:
    def test_strength_session_get(self, hdr):
        r = requests.get(f"{BASE_URL}/member/session/sess_lower", headers=hdr, timeout=20)
        assert r.status_code == 200
        j = r.json()
        assert "session" in j and "week" in j

    def test_strength_session_log_still_works(self, hdr):
        p = {
            "session_id": "sess_lower", "session_title": "Lower Body",
            "week": 3, "day": "tuesday",
            "entries": [{"exercise_id": "ex_backsquat", "exercise_name": "Back Squat",
                         "sets": [{"load": 80, "reps": 5, "rpe": 7}]}],
        }
        r = requests.post(f"{BASE_URL}/member/workout-log", headers=hdr, json=p, timeout=20)
        assert r.status_code == 200

    def test_hyrox(self, hdr):
        r = requests.get(f"{BASE_URL}/member/hyrox", headers=hdr, timeout=20)
        assert r.status_code == 200

    def test_report(self, hdr):
        r = requests.get(f"{BASE_URL}/member/report", headers=hdr, timeout=20)
        assert r.status_code == 200
