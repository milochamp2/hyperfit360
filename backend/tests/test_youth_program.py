"""The Youth Program week.

The plan is the coaches' own: two strength days, two runs, one conditioning day
and two rest days. The rest days matter as much as the sessions - a seven-day
week that only lists five looks like the app lost two.

Runs are logged as time rather than sets and reps, which is the one thing here
the rest of the app could not already do.
"""
import sys
import uuid
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


class TestTheWrittenPlan:
    def test_the_week_runs_monday_to_sunday(self):
        assert [d["day"] for d in content.youth_week()] == DAYS

    def test_the_days_match_what_the_coaches_wrote(self):
        by_day = {d["day"]: d for d in content.youth_week()}
        assert by_day["monday"]["title"] == "Strength 1"
        assert by_day["monday"]["duration_label"] == "40–50 min"
        assert by_day["tuesday"]["title"] == "Run 1"
        assert by_day["tuesday"]["duration_label"] == "15–25 min"
        assert by_day["wednesday"]["title"] == "Conditioning"
        assert by_day["wednesday"]["duration_label"] == "30–40 min"
        assert by_day["thursday"]["title"] == "Strength 2"
        assert by_day["thursday"]["duration_label"] == "40–50 min"
        assert by_day["saturday"]["title"] == "Run 2"
        assert by_day["saturday"]["duration_label"] == "20–30 min"

    def test_friday_and_sunday_are_rest(self):
        rest = [d["day"] for d in content.youth_week() if d["rest"]]
        assert rest == ["friday", "sunday"]
        for d in content.youth_week():
            if d["rest"]:
                assert d["session_id"] is None and d["summary"]

    def test_runs_and_conditioning_are_timed_not_repped(self):
        timed = ["sess_youth_run_1", "sess_youth_conditioning", "sess_youth_run_2"]
        for s in content.YOUTH_SESSIONS:
            if s["id"] in timed:
                assert all(p["track"] == "time" for p in s["pods"]), s["id"]
                assert all(p["notes"] for p in s["pods"]), f"{s['id']} has no coaching cues"

    def test_the_strength_days_are_waiting_on_the_coaches(self):
        """Until the exercise lists arrive, the app says so rather than inventing them."""
        by_day = {d["day"]: d for d in content.youth_week()}
        for day in ("monday", "thursday"):
            assert by_day[day]["has_exercises"] is False, \
                "strength exercises are in - update this test and the screen copy"


class TestTheApi:
    def test_requires_auth(self, api):
        assert requests.get(f"{api}/member/youth", timeout=TIMEOUT).status_code == 401

    def test_the_week_comes_back_in_order(self, api, member_auth):
        d = requests.get(f"{api}/member/youth", headers=member_auth["headers"], timeout=TIMEOUT).json()
        assert [x["day"] for x in d["week"]] == DAYS
        assert d["sessions_planned"] == 5
        assert sum(1 for x in d["week"] if x["today"]) == 1, "exactly one day is today"

    def test_every_session_in_the_week_opens(self, api, member_auth):
        d = requests.get(f"{api}/member/youth", headers=member_auth["headers"], timeout=TIMEOUT).json()
        for day in [x for x in d["week"] if not x["rest"]]:
            r = requests.get(f"{api}/member/session/{day['session_id']}?week=1",
                             headers=member_auth["headers"], timeout=TIMEOUT)
            assert r.status_code == 200, f"{day['session_id']}: {r.text}"
            assert r.json()["session"]["title"] == day["title"]


@pytest.fixture(scope="module")
def runner(api):
    """A throwaway account, so run logs never land on a real member."""
    email = f"youth_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                      json={"email": email, "password": "YouthRun123#", "name": "Youth Runner"})
    assert r.status_code == 200, r.text
    who = {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"},
           "password": "YouthRun123#"}
    yield who
    requests.delete(f"{api}/member/account", headers=who["headers"], timeout=TIMEOUT,
                    json={"confirm": "DELETE", "password": who["password"]})


class TestLoggingARun:
    def test_time_and_distance_are_saved_and_shown_next_week(self, api, runner):
        r = requests.post(f"{api}/member/workout-log", headers=runner["headers"], timeout=TIMEOUT, json={
            "session_id": "sess_youth_run_1", "session_title": "Run 1", "week": 3, "day": "tuesday",
            "entries": [{"exercise_id": "ex_youth_run_easy", "exercise_name": "Easy run",
                         "sets": [], "minutes": 22, "distance_km": 3.4, "rpe": 5, "completed": True}]})
        assert r.status_code == 200, r.text

        saved = requests.get(f"{api}/member/session/sess_youth_run_1?week=3",
                             headers=runner["headers"], timeout=TIMEOUT).json()
        entry = saved["existing_log"]["entries"][0]
        assert entry["minutes"] == 22 and entry["distance_km"] == 3.4

        nxt = requests.get(f"{api}/member/session/sess_youth_run_1?week=4",
                           headers=runner["headers"], timeout=TIMEOUT).json()
        prev = nxt["session"]["pods"][0]["previous"]
        assert prev["minutes"] == 22 and prev["distance_km"] == 3.4 and prev["week"] == 3

    @pytest.mark.parametrize("bad", [{"minutes": -5}, {"minutes": 601}, {"distance_km": -1}, {"rpe": 11}])
    def test_impossible_numbers_are_refused(self, api, runner, bad):
        r = requests.post(f"{api}/member/workout-log", headers=runner["headers"], timeout=TIMEOUT, json={
            "session_id": "sess_youth_run_1", "session_title": "Run 1", "week": 3, "day": "tuesday",
            "entries": [{"exercise_id": "ex_youth_run_easy", "exercise_name": "Easy run",
                         "sets": [], "completed": True, **bad}]})
        assert r.status_code == 422
