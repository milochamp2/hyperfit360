"""Strength Lab Program #4 and Hybrid Program 02, from the coach guides, and the
Monday they go on the wall.

The club changes Strength and Hybrid together. CLUB_ROTATION puts the next
block up on its date without anyone deploying that morning, so the switch is
tested by date rather than by reading a constant.
"""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

SWITCH = date(2026, 11, 2)
DAY_BEFORE = date(2026, 11, 1)


class TestTheStrengthGuides:
    def test_lower_pods_in_order(self):
        names = [p["exercise_name"] for p in content.LOWER_P4_SESSION["pods"]]
        assert names == ["Barbell Hip Thrust", "Leg Press + Leg Extension (Superset)",
                         "Cable Glute Kickbacks (Ankle Straps)",
                         "DB Sumo Squat + Seated DB Calf Raise (Superset)", "Barbell Deadlift",
                         "Side-Lying Outer-Leg + Inner-Leg Raises (Superset)", "Core Finisher"]

    def test_upper_pods_in_order(self):
        names = [p["exercise_name"] for p in content.UPPER_P4_SESSION["pods"]]
        assert names == ["Barbell Bench Press", "Seated Row + Cable Straight-Arm Pulldown (Superset)",
                         "Standing Olympic Bar Shoulder Press", "Dumbbell Reverse Fly",
                         "Hammer Curl + Overhead DB Triceps Extension (Superset)",
                         "DB Lateral Raise + DB Front Raise (Superset)", "Core Finisher"]

    @pytest.mark.parametrize("session", content.STRENGTH_P4_SESSIONS)
    def test_six_pods_of_three_by_ten_then_core(self, session):
        working = [p for p in session["pods"] if not p.get("finisher")]
        assert len(working) == 6
        assert all(p["track"] == "sets" and p["sets"] == 3 and p["reps"].startswith("10") for p in working)
        assert session["block"] == {"label": "Program #4", "weeks": 8, "station_minutes": 6, "sets": 3}

    @pytest.mark.parametrize("session", content.STRENGTH_P4_SESSIONS)
    def test_supersets_count_ten_of_each(self, session):
        for p in session["pods"]:
            if "Superset" in p["exercise_name"]:
                assert len(p["machines"]) == 2, p["exercise_name"]
                assert "each" in p["reps"], p["exercise_name"]

    def test_unilateral_moves_count_each_side(self):
        pods = {p["exercise_id"]: p for p in content.LOWER_P4_SESSION["pods"]}
        assert pods["ex_p4_cable_kickback"]["reps"] == "10 each leg"
        assert pods["ex_p4_leg_raises"]["reps"] == "10 each side, each move"

    @pytest.mark.parametrize("session", content.STRENGTH_P4_SESSIONS)
    def test_the_core_finish_is_eight_thirty_second_intervals(self, session):
        core = session["pods"][-1]
        assert core["finisher"] and len(core["items"]) == 8
        assert all(i["detail"] == "30 sec" for i in core["items"])
        assert [i["name"] for i in core["items"]][:2] == ["Bicycle Abs", "V-Ups"]

    @pytest.mark.parametrize("session", content.STRENGTH_P4_SESSIONS)
    def test_every_working_pod_has_cues_and_a_scale_option(self, session):
        for p in session["pods"]:
            if p.get("finisher"):
                continue
            lines = p["notes"].split("\n")
            assert len(lines) == 4 and lines[-1].startswith("Scale:"), p["exercise_name"]

    def test_no_exercise_id_is_shared_with_the_other_blocks(self):
        """A shared id would file Program #4's history under another block's."""
        p4 = {p["exercise_id"] for s in content.STRENGTH_P4_SESSIONS for p in s["pods"]}
        others = {p["exercise_id"] for s in content.STRENGTH_P1_SESSIONS + content.STRENGTH_P2_SESSIONS +
                  (content.LOWER_BODY_SESSION, content.UPPER_BODY_SESSION) for p in s["pods"]}
        assert not (p4 & others)


class TestTheHybridGuides:
    def test_conditioning_pods_and_recovery_machines(self):
        s = content.HYBRID_CONDITIONING_SESSION
        assert [p["exercise_name"] for p in s["pods"]] == [
            "Flutter Kicks + Leg Raises", "Assisted Pistol Squats + Assisted Chin Pull-Ups",
            "KB Front Squat + Around the Worlds, Pass-Throughs", "Single-Leg Drinking Birds + Side Bends"]
        assert [p["active_recovery"] for p in s["pods"]] == ["Treadmill", "Ski Erg", "Row Erg", "Assault Bike"]

    def test_power_pods_and_recovery_machines(self):
        s = content.HYBRID_POWER_P2_SESSION
        assert [p["active_recovery"] for p in s["pods"]] == ["Treadmill", "Ski Erg", "Row Erg", "Bike"]
        assert [i["detail"] for i in s["pods"][0]["items"]] == ["× 5", "× 5"], "box jumps and thrusters are fives"
        assert len(s["pods"][3]["items"]) == 3, "good mornings, pull-aparts and rotations"

    @pytest.mark.parametrize("session", content.HYBRID_P2_SESSIONS)
    def test_same_41_minute_amrap_worked_in_pairs(self, session):
        assert session["format"] == "amrap" and session["total_minutes"] == 41
        assert all(p["track"] == "rounds" for p in session["pods"]) and len(session["pods"]) == 4
        assert "3 pairs" in session["setup"]
        assert any("pairs" in line for line in session["instructions"])

    @pytest.mark.parametrize("session", content.HYBRID_P2_SESSIONS)
    def test_every_movement_has_a_cue(self, session):
        assert all(i.get("cue") for p in session["pods"] for i in p["items"])

    def test_new_ids_keep_program_01_history_apart(self):
        old = {p["exercise_id"] for s in (content.HYBRID_CORE_SESSION, content.HYBRID_POWER_SESSION)
               for p in s["pods"]}
        new = {p["exercise_id"] for s in content.HYBRID_P2_SESSIONS for p in s["pods"]}
        assert not (old & new)
        assert content.HYBRID_POWER_P2_SESSION["id"] != content.HYBRID_POWER_SESSION["id"]


class TestTheMondayTheyGoUp:
    def test_program_3_and_hybrid_01_stay_up_until_the_sunday_before(self):
        day = DAY_BEFORE
        assert content.active_strength_block(day) == "p3"
        assert content.active_hybrid_sessions(day) == ["sess_hybrid_core", "sess_hybrid_power"]

    def test_program_4_and_hybrid_02_go_up_on_the_monday(self):
        assert content.active_strength_block(SWITCH) == "p4"
        assert content.active_hybrid_sessions(SWITCH) == ["sess_hybrid_conditioning", "sess_hybrid_power_p2"]

    def test_the_week_counter_restarts_at_one(self):
        assert content.active_strength_week(today=DAY_BEFORE) == 7, "Program #3 ended in its seventh week"
        assert content.active_strength_week(today=SWITCH) == 1
        assert content.active_strength_week(today=date(2026, 11, 9)) == 2

    def test_the_card_says_which_classes_are_on(self):
        before = next(c for c in content.class_types(today=DAY_BEFORE) if c["key"] == "hybrid")
        after = next(c for c in content.class_types(today=SWITCH) if c["key"] == "hybrid")
        assert before["tag"] == "Core · Power" and "Hybrid Core" in before["about"]
        assert after["tag"] == "Conditioning · Power" and "Hybrid Conditioning" in after["about"]

    def test_the_club_calendar_follows_the_switch(self):
        """Strength and Hybrid share one week number, so both move together."""
        after = content.club_week_sessions(today=SWITCH)
        assert {"sess_upper_p4", "sess_lower_p4", "sess_hybrid_conditioning", "sess_hybrid_power_p2"} <= after
        assert "sess_upper" not in after and "sess_hybrid_core" not in after

    def test_the_rotation_is_in_date_order(self):
        """Out of order, an older block would win on the day a newer one started."""
        starts = [date.fromisoformat(r["from"]) for r in content.CLUB_ROTATION]
        assert starts == sorted(starts)
        assert all(d.weekday() == 0 for d in starts), "blocks go up on a Monday"

    def test_every_rotation_names_real_sheets(self):
        sheets = {s["id"] for s in content._ALL_STRENGTH_SESSIONS + content.HYBRID_SESSIONS}
        for r in content.CLUB_ROTATION:
            assert set(content.STRENGTH_BLOCKS[r["strength"]]) <= sheets
            assert set(content.HYBRID_BLOCKS[r["hybrid"]]) <= sheets


class TestEveryScreenFollowsTheWall:
    """The Programs tab switched to #4 while Strength Lab, Train and Home kept
    showing #3: they read their week from the program document, which still
    listed #3's sheets. They now take the week from the rotation too."""

    def test_the_strength_week_is_the_block_on_the_wall(self):
        assert content.strength_schedule(DAY_BEFORE) == [
            {"day": "tuesday", "session_id": "sess_lower"}, {"day": "thursday", "session_id": "sess_upper"}]
        assert content.strength_schedule(SWITCH) == [
            {"day": "tuesday", "session_id": "sess_lower_p4"}, {"day": "thursday", "session_id": "sess_upper_p4"}]

    def test_the_program_is_named_after_its_block(self):
        assert content.strength_program_name(DAY_BEFORE) == "Strength Lab · Program #3"
        assert content.strength_program_name(SWITCH) == "Strength Lab · Program #4"

    def test_strength_lab_and_home_show_todays_block(self, api, member_auth):
        import requests
        h = member_auth["headers"]
        on_wall = set(content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK])
        week = requests.get(f"{api}/member/week", headers=h, timeout=30).json()
        assert {s["session_id"] for s in week["sessions"]} == on_wall
        assert week["program_name"] == content.strength_program_name()
        home = requests.get(f"{api}/member/home", headers=h, timeout=30).json()
        assert home["today"]["session_id"] in on_wall


class TestSupersetsRememberEachExercise:
    """Members reported the heavier exercise's weight landing on both halves of
    a superset: the app pre-filled every set from one top set across the pod."""

    SETS = [{"load": 30, "reps": 10, "machine": "Seated Row"}, {"load": 32.5, "reps": 10, "machine": "Seated Row"},
            {"load": 12, "reps": 10, "machine": "Straight-Arm Pulldown"},
            {"load": 14, "reps": 8, "machine": "Straight-Arm Pulldown"}]

    def test_each_exercise_keeps_its_own_top_set(self):
        import server
        prev = server.previous_from_sets(self.SETS)
        assert prev["by_machine"]["Seated Row"]["top_set"]["load"] == 32.5
        assert prev["by_machine"]["Straight-Arm Pulldown"]["top_set"]["load"] == 14
        assert [s["load"] for s in prev["by_machine"]["Straight-Arm Pulldown"]["sets"]] == [12, 14]

    def test_a_single_exercise_pod_is_unchanged(self):
        import server
        prev = server.previous_from_sets([{"load": 60, "reps": 10}, {"load": 65, "reps": 8}])
        assert prev["top_set"]["load"] == 65 and prev["by_machine"] == {}

    def test_the_session_screen_gets_each_half_and_no_shared_top_set(self, api):
        """No shared top set, so the App Store build stops copying the heavier
        weight onto both - before an app update reaches anyone."""
        import uuid
        import requests
        email, pw = f"ss_{uuid.uuid4().hex[:8]}@example.com", "Superset123#"
        tok = requests.post(f"{api}/auth/register", json={"email": email, "password": pw, "name": "SS Test"},
                            timeout=30).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        try:
            requests.post(f"{api}/member/workout-log", headers=h, timeout=30, json={
                "session_id": "sess_upper_p4", "session_title": "Upper Body", "week": 1, "day": "thursday",
                "entries": [{"exercise_id": "ex_p4_row_pulldown", "exercise_name": "Seated Row + Pulldown",
                             "sets": self.SETS}]}).raise_for_status()
            pods = requests.get(f"{api}/member/session/sess_upper_p4?week=2", headers=h,
                                timeout=30).json()["session"]["pods"]
            prev = next(p for p in pods if p["exercise_id"] == "ex_p4_row_pulldown")["previous"]
            assert prev["top_set"] is None
            assert prev["by_machine"]["Seated Row"]["top_set"]["load"] == 32.5
            assert prev["by_machine"]["Straight-Arm Pulldown"]["top_set"]["load"] == 14
        finally:
            requests.delete(f"{api}/member/account", headers=h, json={"confirm": "DELETE", "password": pw},
                            timeout=30)
