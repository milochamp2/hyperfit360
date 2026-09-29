"""Personal bests, read from what a member actually lifted.

They used to be read from four fixed exercise ids - ex_backsquat, ex_bench,
ex_rdl, ex_ohp - none of which exist any more. Every time the club swapped its
strength block the ids changed underneath, so the list was silently empty and
the charts never drew. These tests hold the list to the logs instead, which is
the only source that survives a program change.
"""
import sys
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30


def _new_member(api):
    email = f"pbtest_{uuid.uuid4().hex[:10]}@example.com"
    r = requests.post(f"{api}/auth/register",
                      json={"name": "PB Test", "email": email, "password": "FirstPass1!"},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {tok}"}}


def _log(api, m, week, exercise_id, exercise_name, loads):
    body = {"session_id": "sess_upper", "session_title": "Upper Body", "week": week,
            "day": "thursday",
            "entries": [{"exercise_id": exercise_id, "exercise_name": exercise_name,
                         "completed": True, "pain_flag": False,
                         "sets": [{"load": w, "reps": 5, "rpe": None, "machine": None} for w in loads]}]}
    r = requests.post(f"{api}/member/workout-log", json=body, headers=m["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text


def _progress(api, m):
    r = requests.get(f"{api}/member/progress", headers=m["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


class TestTheOldIdsAreGone:
    def test_the_hardcoded_exercises_no_longer_exist(self):
        """The reason the list was empty: these ids are not in the content."""
        src = Path(content.__file__).read_text(encoding="utf-8")
        for dead in ("ex_backsquat", "ex_bench", "ex_rdl", "ex_ohp"):
            assert f'"{dead}"' not in src, f"{dead} is back; the old assumption may be valid again"


class TestBestsComeFromTheLogs:
    def test_a_lift_the_member_did_shows_up(self, api):
        m = _new_member(api)
        _log(api, m, 1, "ex_p3_ohp", "Standing Overhead Barbell Press", [40, 45])
        pbs = {p["exercise"]: p for p in _progress(api, m)["pbs"]}
        assert "Standing Overhead Barbell Press" in pbs
        assert pbs["Standing Overhead Barbell Press"]["pb"] == 45

    def test_the_best_set_wins_not_the_last(self, api):
        m = _new_member(api)
        _log(api, m, 1, "ex_p3_ohp", "Standing Overhead Barbell Press", [50, 40])
        pb = _progress(api, m)["pbs"][0]
        assert pb["pb"] == 50

    def test_it_follows_the_member_across_weeks(self, api):
        m = _new_member(api)
        _log(api, m, 1, "ex_p3_ohp", "Standing Overhead Barbell Press", [40])
        _log(api, m, 2, "ex_p3_ohp", "Standing Overhead Barbell Press", [47.5])
        pb = _progress(api, m)["pbs"][0]
        assert pb["pb"] == 47.5
        assert [p["week"] for p in pb["series"]] == [1, 2]
        assert [p["value"] for p in pb["series"]] == [40, 47.5]

    def test_a_lift_with_no_load_is_not_a_personal_best(self, api):
        """Bodyweight and machine pods log reps without a weight."""
        m = _new_member(api)
        _log(api, m, 1, "ex_p3_ohp", "Standing Overhead Barbell Press", [0, 0])
        assert _progress(api, m)["pbs"] == []

    def test_heaviest_first(self, api):
        m = _new_member(api)
        _log(api, m, 1, "ex_p3_ohp", "Overhead Press", [40])
        _log(api, m, 1, "ex_p1_deadlift", "Conventional Deadlift", [100])
        names = [p["exercise"] for p in _progress(api, m)["pbs"]]
        assert names[0] == "Conventional Deadlift"


class TestTheSummary:
    def test_it_matches_the_detail(self, api):
        m = _new_member(api)
        _log(api, m, 1, "ex_p3_ohp", "Overhead Press", [40, 45])
        _log(api, m, 2, "ex_p3_ohp", "Overhead Press", [50])
        d = _progress(api, m)
        s = d["summary"]
        assert s["sessions"] == d["sessions"]
        assert s["total_volume"] == d["total_volume"]
        assert s["weeks_logged"] == 2
        assert s["lifts_tracked"] == 1
        assert s["top_lifts"][0] == {"exercise": "Overhead Press", "pb": 50}

    def test_a_member_who_has_logged_nothing_gets_zeroes_not_an_error(self, api):
        """The profile card keys off this; it must not blow up on a new account."""
        m = _new_member(api)
        s = _progress(api, m)["summary"]
        assert s["sessions"] == 0 and s["total_volume"] == 0
        assert s["top_lifts"] == [] and s["lifts_tracked"] == 0
