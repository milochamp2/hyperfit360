"""Strength Lab Program #3, the Hybrid classes, and HYROX simulation content.

The content checks read content.py directly, so they pin the app to the club's
session sheets without needing a server. The API checks cover what members
actually do: open the Hybrid card, log rounds per pod, see them next week.

One test guards a real hazard. Every workout log lands in the same collection,
and the Strength program used to count all of them, so a member logging a
Hybrid class would have quietly advanced their Strength week, streak and
weekly adherence.

Round logs are written to the QA account, never to the demo member someone
signs in with.
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30
QA = ("qa_member@hyperfit.com.au", "Qa1234#pass")


# ----------------------------------------------------------------------------
# Content, straight from the session sheets
# ----------------------------------------------------------------------------

class TestStrengthProgram3:
    def test_lower_body_pods_match_the_sheet(self):
        names = [p["exercise_name"] for p in content.LOWER_BODY_SESSION["pods"]]
        assert names == [
            "Barbell Front Squat (or Back Squat)", "Barbell Hip Thrust",
            "B-Stance RDL (Smith Machine)", "Leg Press Calf Raise + Leg Extension (Superset)",
            "Dumbbell Split Squat", "Lying Hamstring Curl", "Core Finisher",
        ]

    def test_upper_body_pods_match_the_sheet(self):
        names = [p["exercise_name"] for p in content.UPPER_BODY_SESSION["pods"]]
        assert names == [
            "Standing Overhead Barbell Press", "Band-Assisted Dips",
            "Kneeling Single-Arm Landmine Press", "Reverse Flyes + Triceps Press (Machine)",
            "Single-Arm Dumbbell Bent-Over Row", "EZ-Bar Biceps Curls — 21s", "Core Finisher",
        ]

    @pytest.mark.parametrize("session", [content.LOWER_BODY_SESSION, content.UPPER_BODY_SESSION])
    def test_six_working_pods_then_a_finisher(self, session):
        working = [p for p in session["pods"] if not p.get("finisher")]
        finisher = [p for p in session["pods"] if p.get("finisher")]
        assert len(working) == 6 and len(finisher) == 1
        assert all(p["track"] == "sets" and p["sets"] == 3 for p in working)
        assert session["block"]["station_minutes"] == 6

    @pytest.mark.parametrize("session", [content.LOWER_BODY_SESSION, content.UPPER_BODY_SESSION])
    def test_no_invented_tempo_or_rpe(self, session):
        """The sheet gives neither, so the app must not show made-up targets."""
        for p in session["pods"]:
            assert "tempo" not in p and "target_rpe" not in p, p["exercise_name"]

    def test_finishers_match_the_sheet(self):
        lower = content.LOWER_BODY_SESSION["pods"][-1]["items"]
        upper = content.UPPER_BODY_SESSION["pods"][-1]["items"]
        assert [(i["name"], i["detail"]) for i in lower] == [("Front Plank", "1 min"), ("Side Plank", "30 sec each side")]
        assert [(i["name"], i["detail"]) for i in upper] == [("Side Taps", "1 min"), ("Crunches", "1 min")]


class TestHybrid:
    @pytest.mark.parametrize("session", [content.HYBRID_CORE_SESSION, content.HYBRID_POWER_SESSION])
    def test_amrap_class_timing_adds_up_to_41_minutes(self, session):
        """3 warm-up + 3 demo + 4 pods of 8 + 3 one-minute changeovers."""
        pods = session["pods"]
        assert len(pods) == 4
        assert 3 + 3 + len(pods) * 8 + (len(pods) - 1) * 1 == session["total_minutes"] == 41

    @pytest.mark.parametrize("session", [content.HYBRID_CORE_SESSION, content.HYBRID_POWER_SESSION])
    def test_every_amrap_pod_has_two_cued_exercises_and_recovery(self, session):
        for p in session["pods"]:
            assert p["track"] == "rounds"
            assert len(p["items"]) == 2, p["exercise_name"]
            assert all(i["name"] and i["detail"] and i["cue"] for i in p["items"])
            assert p["active_recovery"]

    def test_hybrid_core_recovery_order(self):
        assert [p["active_recovery"] for p in content.HYBRID_CORE_SESSION["pods"]] == \
            ["Treadmill", "Ski Erg", "Row Erg", "Assault Bike"]

    def test_hybrid_power_recovery_order(self):
        assert [p["active_recovery"] for p in content.HYBRID_POWER_SESSION["pods"]] == \
            ["Treadmill", "Ski Erg", "Row Erg", "Bike"]

    def test_hybrid_x_stations_in_order(self):
        names = [p["exercise_name"] for p in content.HYBRID_X_SESSION["pods"]]
        assert names == [
            "Treadmill", "Sled Push & Pull", "Ski Erg", "Dumbbell Thrusters", "Bike",
            "Med Ball Over-Shoulder Toss", "Assault Bike", "Farmers Carry", "Row Erg",
            "Dumbbell Chest Press",
        ]
        assert all(len(p["notes"].split("\n")) == 2 for p in content.HYBRID_X_SESSION["pods"])

    def test_hybrid_x_round_timing(self):
        x = content.HYBRID_X_SESSION
        assert [(r["work_sec"], r["changeover_sec"]) for r in x["round_timing"]] == [(60, 30), (30, 20)]
        assert x["rest_between_rounds_sec"] == 90

    def test_the_card_holds_the_two_classes_on_the_wall(self):
        """Hybrid X's circuit changes week to week, so it is not offered as a
        fixed sheet. Its session stays defined for when the club wants it back."""
        from datetime import date
        for day, sessions in ((date(2026, 11, 1), ["sess_hybrid_core", "sess_hybrid_power"]),
                              (date(2026, 11, 2), ["sess_hybrid_conditioning", "sess_hybrid_power_p2"])):
            hybrid = next(c for c in content.class_types(today=day) if c["key"] == "hybrid")
            assert hybrid["sessions"] == sessions, day
            assert "X" not in hybrid["tag"]
        assert content.HYBRID_X_SESSION["id"] == "sess_hybrid_x", "the sheet is kept"


class TestHyroxSimulation:
    def test_sled_weights_match_the_sheet(self):
        sled = next(s for s in content.HYROX_STATIONS if s["name"] == "Sled Push & Pull")
        assert "150kg" in sled["weight"] and "100kg" in sled["weight"]

    def test_every_station_has_a_coaching_cue(self):
        stations = [s for s in content.HYROX_STATIONS if s["type"] != "run"]
        assert len(stations) == 7
        assert all(s.get("cue") for s in stations)

    def test_ends_on_run_8(self):
        assert content.HYROX_STATIONS[-1]["name"] == "Run 8"

    def test_the_front_page_calls_it_the_youth_program(self):
        """The club renamed it; the welcome card was the last place still on the old name."""
        card = next(c for c in content.HOME_WELCOME["programs"] if c["key"] == "twelve")
        assert card["title"] == "Youth Program"

    def test_the_copy_counts_stations_the_way_the_club_does(self):
        """Seven workout stations with a run between each, not fifteen stations.

        Fifteen is the number of legs you log; a member reading "15 stations"
        expects fifteen pieces of equipment.
        """
        runs = [s for s in content.HYROX_STATIONS if s["type"] == "run"]
        assert len(runs) == 8 and len(content.HYROX_STATIONS) == 15

        card = next(c for c in content.CLASS_TYPES if c["key"] == "hyrox")
        home = next(c for c in content.HOME_WELCOME["programs"] if c["key"] == "hyrox")
        for text in (card["blurb"], home["desc"]):
            assert "15-station" not in text and "15 station" not in text, text
            assert "7 stations" in text or "seven stations" in text, text

    def test_run_times_climb_from_3_00_to_4_50(self):
        times = [content.fmt_mmss(content.hyrox_target_seconds(w)) for w in range(1, 13)]
        assert times[0] == "3:00" and times[-1] == "4:50"
        assert times == ["3:00", "3:10", "3:20", "3:30", "3:40", "3:50",
                         "4:00", "4:10", "4:20", "4:30", "4:40", "4:50"]


class TestExerciseIds:
    def test_exercise_ids_are_unique_across_sessions(self):
        """A shared id would file one exercise's history under another."""
        sessions = [content.LOWER_BODY_SESSION, content.UPPER_BODY_SESSION, *content.HYBRID_SESSIONS]
        ids = [p["exercise_id"] for s in sessions for p in s["pods"]]
        assert len(ids) == len(set(ids))


# ----------------------------------------------------------------------------
# API: what members see and log
# ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qa(api):
    r = requests.post(f"{api}/auth/login", json={"email": QA[0], "password": QA[1]}, timeout=TIMEOUT)
    if r.status_code != 200:
        pytest.skip("no QA account on this backend to write round logs to")
    tok = r.json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {tok}"}}


def _log_rounds(api, qa, week, rounds):
    return requests.post(f"{api}/member/workout-log", headers=qa["headers"], timeout=TIMEOUT, json={
        "session_id": "sess_hybrid_core", "session_title": "Hybrid Core", "week": week, "day": "flex",
        "entries": [{"exercise_id": "ex_hcore_p1", "exercise_name": "Bicycle Abs + Russian Twists",
                     "sets": [], "rounds": rounds, "completed": True}]})


class TestProgramsTab:
    def test_hybrid_card_lists_the_classes_on_the_wall(self, api, member_auth):
        classes = requests.get(f"{api}/member/classes", headers=member_auth["headers"], timeout=TIMEOUT).json()["classes"]
        hybrid = next((c for c in classes if c["key"] == "hybrid"), None)
        assert hybrid, "the Hybrid card must be on the Programs tab"
        rows = {s["session_id"]: s for s in hybrid["sessions"]}
        assert set(rows) == set(content.active_hybrid_sessions())
        assert all(r["pods"] == 4 for r in rows.values())

    def test_only_the_block_on_the_wall_is_offered(self, api, member_auth):
        """One sheet at a time. Listing every block the app knows about is not
        what anyone is training, and the rows are indistinguishable besides."""
        classes = requests.get(f"{api}/member/classes", headers=member_auth["headers"], timeout=TIMEOUT).json()["classes"]
        strength = next(c for c in classes if c["key"] == "strength")
        ids = [s["session_id"] for s in strength["sessions"]]
        assert ids == content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK]
        assert len(ids) == 2, ids

    def test_the_row_still_names_its_program(self, api, member_auth):
        """A member should know which sheet they are opening."""
        classes = requests.get(f"{api}/member/classes", headers=member_auth["headers"], timeout=TIMEOUT).json()["classes"]
        strength = next(c for c in classes if c["key"] == "strength")
        labels = [(s["block_label"], s["title"], s["pods"]) for s in strength["sessions"]]
        label = next(x["block"]["label"] for x in content._ALL_STRENGTH_SESSIONS
                     if x["id"] in content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK])
        assert labels == [(label, "Upper Body", 6), (label, "Lower Body", 6)]

    def test_the_progress_bar_follows_the_block_on_the_wall(self):
        """Each block is its own length - #1 five weeks, #2 six, #3 eight - so
        "Week 3 of 5" must come from the sheet a member is training, not from a
        number typed into the program document."""
        active = content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK]
        sheet = next(x for x in content._ALL_STRENGTH_SESSIONS if x["id"] in active)
        assert content.active_strength_weeks() == sheet["block"]["weeks"]

    def test_each_block_keeps_its_own_length(self):
        assert content.LOWER_BODY_SESSION["block"]["weeks"] == 8   # Program #3
        assert content.LOWER_P1_SESSION["block"]["weeks"] == 5
        assert content.LOWER_P2_SESSION["block"]["weeks"] == 6
        assert content.LOWER_P4_SESSION["block"]["weeks"] == 8

    def test_the_blocks_off_the_wall_keep_their_sheets(self):
        """Swapping the wall must be one line, with the other sheets intact."""
        assert set(content.STRENGTH_BLOCKS) == {"p1", "p2", "p3", "p4", "p5"}
        assert content.STRENGTH_BLOCKS["p1"] == ["sess_upper_p1", "sess_lower_p1"]
        assert content.STRENGTH_BLOCKS["p2"] == ["sess_upper_p2", "sess_lower_p2"]

    @pytest.mark.parametrize("sid,fmt", [("sess_hybrid_core", "amrap"), ("sess_hybrid_power", "amrap")])
    def test_session_screens_get_their_format(self, api, member_auth, sid, fmt):
        r = requests.get(f"{api}/member/session/{sid}?week=1", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert r.json()["session"]["format"] == fmt


class TestRoundLogging:
    def test_rounds_are_saved_and_shown_as_last_week(self, api, qa):
        assert _log_rounds(api, qa, 7, 5).status_code == 200
        this_week = requests.get(f"{api}/member/session/sess_hybrid_core?week=7",
                                 headers=qa["headers"], timeout=TIMEOUT).json()
        saved = next(e for e in this_week["existing_log"]["entries"] if e["exercise_id"] == "ex_hcore_p1")
        assert saved["rounds"] == 5

        next_week = requests.get(f"{api}/member/session/sess_hybrid_core?week=8",
                                 headers=qa["headers"], timeout=TIMEOUT).json()
        pod = next(p for p in next_week["session"]["pods"] if p["exercise_id"] == "ex_hcore_p1")
        assert pod["previous"]["rounds"] == 5 and pod["previous"]["week"] == 7

    @pytest.mark.parametrize("bad", [-1, 1000])
    def test_impossible_round_counts_are_refused(self, api, qa, bad):
        assert _log_rounds(api, qa, 7, bad).status_code == 422

    def test_a_hybrid_class_does_not_advance_the_strength_program(self, api):
        """The hazard: every log used to count toward the Strength week.

        Run against a member of its own. The shared account carries a week-40
        Hybrid log from previous runs, so a before/after comparison there would
        already include it and pass with the bug back in.
        """
        import uuid
        email = f"hybridweek_{uuid.uuid4().hex[:10]}@example.com"
        r = requests.post(f"{api}/auth/register",
                          json={"name": "Hybrid Week", "email": email, "password": "FirstPass1!"},
                          timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        fresh = {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}

        before = requests.get(f"{api}/member/home", headers=fresh["headers"], timeout=TIMEOUT).json()
        assert before["current_week"] == 1, "a member who has logged nothing is on week 1"

        assert _log_rounds(api, fresh, 40, 3).status_code == 200

        after = requests.get(f"{api}/member/home", headers=fresh["headers"], timeout=TIMEOUT).json()
        assert after["current_week"] == 1, (
            f"a Hybrid log at week 40 moved the Strength week to {after['current_week']}: "
            "a class log is being counted toward the program"
        )
