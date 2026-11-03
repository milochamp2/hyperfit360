"""The strength week belongs to the club, not to each member.

The block on the wall is in week 3, so everyone training off it is in week 3 -
including the member who missed last week, and the one who has never trained
it. The app used to count each member's own logged weeks, so the same session
read "Week 1" to one member and "Week 3" to another while the board said one
thing to both.
"""
import sys
import uuid
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30


def _new_member(api):
    email = f"week_{uuid.uuid4().hex[:10]}@example.com"
    r = requests.post(f"{api}/auth/register",
                      json={"name": "Week Test", "email": email, "password": "FirstPass1!"},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def _strength_rows(api, m):
    classes = requests.get(f"{api}/member/classes", headers=m["headers"], timeout=TIMEOUT).json()["classes"]
    strength = next(c for c in classes if c["key"] == "strength")
    return {s["session_id"]: s for s in strength["sessions"]}


class TestCountingTheWeek:
    def test_week_one_is_the_week_the_block_went_up(self):
        started = date.fromisoformat(content.ACTIVE_STRENGTH_STARTED)
        assert content.active_strength_week(today=started) == 1

    def test_the_rest_of_that_week_is_still_week_one(self):
        """A block that goes up on Monday is not in week 2 by Sunday."""
        started = date.fromisoformat(content.ACTIVE_STRENGTH_STARTED)
        sunday = started + __import__("datetime").timedelta(days=6 - started.weekday())
        assert content.active_strength_week(today=sunday) == 1

    def test_the_following_monday_is_week_two(self):
        started = date.fromisoformat(content.ACTIVE_STRENGTH_STARTED)
        monday = started - __import__("datetime").timedelta(days=started.weekday())
        nxt = monday + __import__("datetime").timedelta(days=7)
        assert content.active_strength_week(today=nxt) == 2

    def test_it_never_runs_past_the_end_of_the_block(self):
        """A block left up too long reads as its last week, not week 14."""
        started = date.fromisoformat(content.ACTIVE_STRENGTH_STARTED)
        much_later = started + __import__("datetime").timedelta(weeks=40)
        assert content.active_strength_week(today=much_later) == content.active_strength_weeks()

    def test_it_never_reads_as_week_zero(self):
        """Before the earliest block on the rotation - before the current one,
        a date sits inside the previous block and counts its weeks instead."""
        first = date.fromisoformat(content.CLUB_ROTATION[0]["from"])
        before = first - __import__("datetime").timedelta(weeks=3)
        assert content.active_strength_week(today=before) == 1


class TestWhatAMemberSees:
    def test_a_member_who_has_never_trained_it_still_sees_the_club_week(self, api):
        m = _new_member(api)
        rows = _strength_rows(api, m)
        week = content.active_strength_week()
        for sid in content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK]:
            assert rows[sid]["next_week"] == week, sid

    def test_two_members_see_the_same_week(self, api):
        """The board says one thing to everybody."""
        a, b = _new_member(api), _new_member(api)
        sid = content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK][0]

        requests.post(f"{api}/member/workout-log",
                      json={"session_id": sid, "session_title": "Upper Body", "week": 1, "day": "thursday",
                            "entries": [{"exercise_id": "ex_p3_ohp", "exercise_name": "Overhead Press",
                                         "completed": True, "pain_flag": False,
                                         "sets": [{"load": 40, "reps": 8, "rpe": None, "machine": None}]}]},
                      headers=a["headers"], timeout=TIMEOUT)

        assert _strength_rows(api, a)[sid]["next_week"] == _strength_rows(api, b)[sid]["next_week"]

    def test_how_many_weeks_a_member_logged_is_still_their_own(self, api):
        """The club's week is what to train; logged_weeks is what they did."""
        m = _new_member(api)
        sid = content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK][0]
        assert _strength_rows(api, m)[sid]["logged_weeks"] == 0

        requests.post(f"{api}/member/workout-log",
                      json={"session_id": sid, "session_title": "Upper Body", "week": 1, "day": "thursday",
                            "entries": [{"exercise_id": "ex_p3_ohp", "exercise_name": "Overhead Press",
                                         "completed": True, "pain_flag": False,
                                         "sets": [{"load": 40, "reps": 8, "rpe": None, "machine": None}]}]},
                      headers=m["headers"], timeout=TIMEOUT)
        assert _strength_rows(api, m)[sid]["logged_weeks"] == 1

    def test_hybrid_runs_on_the_same_week_as_the_wall(self, api):
        """The club runs one calendar: strength and Hybrid move together."""
        m = _new_member(api)
        classes = requests.get(f"{api}/member/classes", headers=m["headers"], timeout=TIMEOUT).json()["classes"]
        hybrid = next(c for c in classes if c["key"] == "hybrid")
        week = content.active_strength_week()
        assert all(s["next_week"] == week for s in hybrid["sessions"]),             "Hybrid should read the same week as the strength block"

    def test_hyrox_is_left_to_the_member(self):
        """A twelve-week simulation starts when a member starts it, not on a
        Monday the club chose."""
        assert not any("hyrox" in sid for sid in content.club_week_sessions())
