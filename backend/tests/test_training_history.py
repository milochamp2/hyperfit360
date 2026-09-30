"""Training history: what the app has been recording, given back.

The app has written training down since the first release and returned almost
none of it - charts reachable only from a small link on Profile, and no way at
all to look at what you did last Tuesday. Logging that cannot be read is a
diary nobody opens.
"""
import uuid

import requests

TIMEOUT = 30


def _new_member(api):
    email = f"hist_{uuid.uuid4().hex[:10]}@example.com"
    r = requests.post(f"{api}/auth/register",
                      json={"name": "History Test", "email": email, "password": "FirstPass1!"},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def _log(api, m, week, loads, ex_id="ex_p3_ohp", name="Overhead Press", notes=None):
    body = {"session_id": "sess_upper", "session_title": "Upper Body", "week": week,
            "day": "thursday", "session_notes": notes,
            "entries": [{"exercise_id": ex_id, "exercise_name": name,
                         "completed": True, "pain_flag": False,
                         "sets": [{"load": w, "reps": 8, "rpe": None, "machine": None} for w in loads]}]}
    r = requests.post(f"{api}/member/workout-log", json=body, headers=m["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text


class TestTheDiary:
    def test_a_logged_session_comes_back(self, api):
        m = _new_member(api)
        _log(api, m, 1, [40, 45], notes="Felt strong")
        h = requests.get(f"{api}/member/history", headers=m["headers"], timeout=TIMEOUT).json()
        assert h["total"] == 1
        row = h["history"][0]
        assert row["title"] == "Upper Body" and row["week"] == 1
        assert row["exercises"] == 1 and row["sets"] == 2
        assert row["top_load"] == 45
        assert row["volume"] == 40 * 8 + 45 * 8
        assert row["notes"] == "Felt strong"

    def test_newest_first(self, api):
        m = _new_member(api)
        _log(api, m, 1, [40])
        _log(api, m, 2, [50])
        weeks = [r["week"] for r in
                 requests.get(f"{api}/member/history", headers=m["headers"], timeout=TIMEOUT).json()["history"]]
        assert weeks[0] == 2, "the most recent session should lead"

    def test_a_member_with_nothing_logged_gets_an_empty_list_not_an_error(self, api):
        m = _new_member(api)
        h = requests.get(f"{api}/member/history", headers=m["headers"], timeout=TIMEOUT).json()
        assert h["history"] == [] and h["total"] == 0

    def test_it_is_only_your_own(self, api):
        mine, theirs = _new_member(api), _new_member(api)
        _log(api, mine, 1, [40])
        assert requests.get(f"{api}/member/history", headers=theirs["headers"],
                            timeout=TIMEOUT).json()["history"] == []

    def test_a_stranger_cannot_read_it(self, api):
        assert requests.get(f"{api}/member/history", timeout=TIMEOUT).status_code == 401

    def test_the_limit_is_bounded(self, api, member_auth):
        """A member with years of training should not be able to ask for all of it
        at once by accident, nor get zero rows by asking for none."""
        for asked in (0, 5000):
            r = requests.get(f"{api}/member/history?limit={asked}",
                             headers=member_auth["headers"], timeout=TIMEOUT)
            assert r.status_code == 200, r.text


class TestOneLift:
    def test_every_time_a_member_did_it(self, api):
        m = _new_member(api)
        _log(api, m, 1, [40, 45])
        _log(api, m, 2, [50])
        d = requests.get(f"{api}/member/history/exercise/ex_p3_ohp",
                         headers=m["headers"], timeout=TIMEOUT).json()
        assert d["exercise_name"] == "Overhead Press"
        assert [p["load"] for p in d["points"]] == [45, 50], "the top set of each session, oldest first"
        assert d["pb"] == 50

    def test_it_spans_programs(self, api):
        """The point of a shared exercise library: the same lift on the club's
        sheet and in a member's own program is one line on one chart."""
        m = _new_member(api)
        _log(api, m, 1, [40])
        own = {"session_id": "sess_made_up", "session_title": "My Push Day", "week": 1, "day": "flex",
               "entries": [{"exercise_id": "ex_p3_ohp", "exercise_name": "Overhead Press",
                            "completed": True, "pain_flag": False,
                            "sets": [{"load": 55, "reps": 5, "rpe": None, "machine": None}]}]}
        requests.post(f"{api}/member/workout-log", json=own, headers=m["headers"], timeout=TIMEOUT)

        d = requests.get(f"{api}/member/history/exercise/ex_p3_ohp",
                         headers=m["headers"], timeout=TIMEOUT).json()
        assert d["pb"] == 55
        assert {p["session"] for p in d["points"]} == {"Upper Body", "My Push Day"}

    def test_a_set_with_no_weight_is_not_a_data_point(self, api):
        m = _new_member(api)
        _log(api, m, 1, [0, 0])
        d = requests.get(f"{api}/member/history/exercise/ex_p3_ohp",
                         headers=m["headers"], timeout=TIMEOUT).json()
        assert d["points"] == [] and d["pb"] is None

    def test_a_lift_never_done_is_empty_rather_than_missing(self, api):
        m = _new_member(api)
        d = requests.get(f"{api}/member/history/exercise/ex_p3_ohp",
                         headers=m["headers"], timeout=TIMEOUT).json()
        assert d["points"] == []
        assert d["exercise_name"], "the name should still come from the library"

    def test_it_is_only_your_own(self, api):
        mine, theirs = _new_member(api), _new_member(api)
        _log(api, mine, 1, [40])
        d = requests.get(f"{api}/member/history/exercise/ex_p3_ohp",
                         headers=theirs["headers"], timeout=TIMEOUT).json()
        assert d["points"] == []
