"""Strength Lab Program #1, from the club's Upper and Lower boards.

Members choose between this and Program #3, so both have to be offered and both
have to keep their own set count: #1 runs four working sets per station, #3
runs three. A block that quietly borrowed the other's numbers would have people
lifting the wrong session.
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30


class TestTheBoards:
    """The sheets as written on the wall."""

    def test_lower_stations_in_order(self):
        names = [p["exercise_name"] for p in content.LOWER_P1_SESSION["pods"]]
        assert names == ["Back Squat", "Conventional Deadlift", "Leg Press & Leg Curls Machine",
                         "Dumbbell RDLs", "Standing Calf Raises", "Core"]

    def test_upper_stations_in_order(self):
        names = [p["exercise_name"] for p in content.UPPER_P1_SESSION["pods"]]
        assert names == ["Barbell Bench Press", "Incline Dumbbell Press",
                         "Chest-Supported Dumbbell Row", "Standing Dumbbell Shoulder Press",
                         "Bicep Curl + Tricep Extension (Superset)", "Core"]

    @pytest.mark.parametrize("session", [content.LOWER_P1_SESSION, content.UPPER_P1_SESSION])
    def test_five_strength_stations_then_core(self, session):
        working = [p for p in session["pods"] if not p.get("finisher")]
        core = [p for p in session["pods"] if p.get("finisher")]
        assert len(working) == 5 and len(core) == 1
        assert all(p["track"] == "sets" and p["sets"] == 4 for p in working), "four working sets per station"
        assert session["block"]["station_minutes"] == 6

    def test_the_rep_ranges_are_the_boards(self):
        lower = {p["exercise_name"]: p.get("reps") for p in content.LOWER_P1_SESSION["pods"]}
        upper = {p["exercise_name"]: p.get("reps") for p in content.UPPER_P1_SESSION["pods"]}
        assert lower["Back Squat"] == "6-8" and lower["Conventional Deadlift"] == "5-6"
        assert lower["Dumbbell RDLs"] == "8-10" and lower["Standing Calf Raises"] == "8-10"
        assert upper["Barbell Bench Press"] == "6-8"
        assert upper["Bicep Curl + Tricep Extension (Superset)"] == "10-12"

    def test_the_core_stations_carry_their_protocol(self):
        for session, items in ((content.LOWER_P1_SESSION, ["Dead Bug", "Plank Shoulder Taps"]),
                               (content.UPPER_P1_SESSION, ["Weighted Sit-Ups", "Plate Hold"])):
            core = session["pods"][-1]
            assert [i["name"] for i in core["items"]] == items
            assert "30 sec" in core["protocol"] and "3 rounds" in core["protocol"]

    def test_program_1_and_3_keep_their_own_set_counts(self):
        """The blocks differ: four sets here, three in #3."""
        assert content.LOWER_P1_SESSION["block"]["sets"] == 4
        assert content.LOWER_BODY_SESSION["block"]["sets"] == 3

    def test_no_exercise_id_is_shared_between_blocks(self):
        """A shared id would file Program #1's history under Program #3's."""
        p1 = {p["exercise_id"] for s in content.STRENGTH_P1_SESSIONS for p in s["pods"]}
        p3 = {p["exercise_id"] for s in (content.LOWER_BODY_SESSION, content.UPPER_BODY_SESSION)
              for p in s["pods"]}
        assert not (p1 & p3)


class TestTheApp:
    def test_both_blocks_are_offered(self, api, member_auth):
        classes = requests.get(f"{api}/member/classes", headers=member_auth["headers"],
                               timeout=TIMEOUT).json()["classes"]
        strength = next(c for c in classes if c["key"] == "strength")
        focuses = {s["focus"] for s in strength["sessions"]}
        assert {"Program #1 · Upper-Body Strength", "Program #1 · Lower-Body Strength",
                "Program #3 · Upper-Body Strength", "Program #3 · Lower-Body Strength"} <= focuses

    def test_the_stations_count_as_five(self, api, member_auth):
        """The core station is not a pod anyone logs sets against."""
        classes = requests.get(f"{api}/member/classes", headers=member_auth["headers"],
                               timeout=TIMEOUT).json()["classes"]
        strength = next(c for c in classes if c["key"] == "strength")
        for s in strength["sessions"]:
            assert s["pods"] == (5 if "Program #1" in s["focus"] else 6), s

    @pytest.mark.parametrize("sid", ["sess_lower_p1", "sess_upper_p1"])
    def test_the_session_opens_with_four_set_rows(self, api, member_auth, sid):
        d = requests.get(f"{api}/member/session/{sid}?week=1", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()["session"]
        assert d["block"]["label"] == "Program #1"
        working = [p for p in d["pods"] if not p.get("finisher")]
        assert working and all(p["sets"] == 4 for p in working)
        assert all("previous" in p for p in d["pods"])
