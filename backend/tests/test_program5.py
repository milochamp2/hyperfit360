"""Strength Lab Program #5, from the six-week Upper and Lower coaching guides,
and the Monday it goes on the wall (28 December 2026, after #4's eighth week).
"""
import sys
from datetime import date
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

SWITCH = date(2026, 12, 28)
DAY_BEFORE = date(2026, 12, 27)
TIMEOUT = 30


def _names(session):
    return [p["exercise_name"] for p in session["pods"]]


class TestTheGuides:
    def test_lower_pods_in_order(self):
        assert _names(content.LOWER_P5_SESSION) == [
            "Trap-Bar Deadlift", "Hip Thrust",
            "Heel-Elevated Goblet Squat + Weighted Ab Leg Extension (Superset)",
            "Single-Leg Dumbbell RDL", "Bulgarian Split Squat", "Single-Leg Calf Raise", "Core Finisher"]

    def test_upper_pods_in_order(self):
        assert _names(content.UPPER_P5_SESSION) == [
            "Barbell Bench Press", "Seated Cable Row + Kneeling Cable Ab Crunch (Superset)", "Arnold Press",
            "Flat Bench Chest Fly + DB Skull Crushers (Superset)",
            "Alternating Isometric Bicep Curl + Cable Tricep Extension (Superset)",
            "Alternating Bent-Over Kettlebell Row", "Core Finisher"]

    def test_lower_on_tuesday_upper_on_thursday(self):
        assert content.LOWER_P5_SESSION["day"] == "tuesday"
        assert content.UPPER_P5_SESSION["day"] == "thursday"

    @pytest.mark.parametrize("session", content.STRENGTH_P5_SESSIONS)
    def test_six_weeks(self, session):
        assert session["block"] == {"label": "Program #5", "weeks": 6, "sets": 3}

    @pytest.mark.parametrize("session", content.STRENGTH_P5_SESSIONS)
    def test_supersets_log_each_move_separately(self, session):
        for p in session["pods"]:
            if "(Superset)" in p["exercise_name"]:
                assert len(p.get("machines") or []) == 2, p["exercise_name"]
                assert p["reps"] == "10 each"

    def test_single_side_moves_say_each_side(self):
        pods = {p["exercise_id"]: p for s in content.STRENGTH_P5_SESSIONS for p in s["pods"]}
        for eid in ("ex_p5_sl_rdl", "ex_p5_bulgarian", "ex_p5_sl_calf"):
            assert pods[eid]["reps"] == "10 each leg"
        assert pods["ex_p5_kb_row"]["reps"] == "10 each arm"

    @pytest.mark.parametrize("session,moves", [
        (content.LOWER_P5_SESSION, ["Dead Bugs", "Reverse Crunches", "Straight-Leg Raises", "Flutter Kicks",
                                    "Heel Taps", "Alternating V-Ups", "Scissor Kicks", "Hollow Hold"]),
        (content.UPPER_P5_SESSION, ["Weighted Sit-Ups", "Russian Twists", "Plank Shoulder Taps",
                                    "Bicycle Crunches", "Dumbbell Toe Touches", "Plank Up-Downs",
                                    "Cross-Body Mountain Climbers", "High Plank"]),
    ])
    def test_each_day_has_its_own_core_finisher(self, session, moves):
        core = session["pods"][-1]
        assert core["finisher"] and core["protocol"] == "8 × 30 sec"
        assert [i["name"] for i in core["items"]] == moves
        assert all(i["detail"] == "30 sec" for i in core["items"])

    def test_every_pod_has_its_setup_and_cues(self):
        for s in content.STRENGTH_P5_SESSIONS:
            for p in s["pods"]:
                if not p.get("finisher"):
                    assert p["notes"].startswith("Equipment: "), p["exercise_name"]

    def test_new_ids_keep_earlier_history_apart(self):
        """The bench press is in #4 too; #5's log must not read as #4's progress."""
        p5 = {p["exercise_id"] for s in content.STRENGTH_P5_SESSIONS for p in s["pods"]}
        earlier = {p["exercise_id"] for s in content._ALL_STRENGTH_SESSIONS
                   if s not in content.STRENGTH_P5_SESSIONS for p in s["pods"]}
        assert not (p5 & earlier)


class TestTheMondayItGoesUp:
    def test_program_4_stays_until_the_sunday_before(self):
        assert content.active_strength_block(DAY_BEFORE) == "p4"
        assert content.active_strength_week(today=DAY_BEFORE) == 8

    def test_program_5_goes_up_on_the_monday(self):
        assert content.active_strength_block(SWITCH) == "p5"
        assert content.active_strength_week(today=SWITCH) == 1
        assert content.active_strength_weeks(today=SWITCH) == 6
        assert content.strength_program_name(SWITCH) == "Strength Lab · Program #5"
        assert content.strength_schedule(SWITCH) == [
            {"day": "tuesday", "session_id": "sess_lower_p5"}, {"day": "thursday", "session_id": "sess_upper_p5"}]

    def test_hybrid_stays_on_program_02(self):
        assert content.active_hybrid_sessions(SWITCH) == content.active_hybrid_sessions(DAY_BEFORE)

    def test_the_block_ends_after_six_weeks(self):
        assert content.active_strength_week(today=date(2027, 2, 1)) == 6, "held at the last week, not week 6+"


class TestMembersSeeIt:
    def test_the_sheets_are_served(self, api, member_auth):
        for sid in ("sess_lower_p5", "sess_upper_p5"):
            r = requests.get(f"{api}/member/session/{sid}?week=1", headers=member_auth["headers"], timeout=TIMEOUT)
            assert r.status_code == 200, r.text
            assert r.json()["session"]["focus"].startswith("Program #5")
