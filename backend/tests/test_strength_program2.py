"""Strength Lab Program #2, from the club's six-week boards.

Three blocks now sit on the Strength card and they do not agree with each
other: #2 runs seven pods of eight reps at five minutes, #1 runs five stations
at six, #3 runs three sets. Anything the app assumes instead of reading off the
session would put a member on the wrong sheet.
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

    def test_lower_pods_in_order(self):
        names = [p["exercise_name"] for p in content.LOWER_P2_SESSION["pods"]]
        assert names == ["Trap Bar Deadlifts", "Barbell Hip Thrust", "Bulgarian Split Squats",
                         "Heel-Elevated Goblet Squats", "Leg Press & Hamstring Curl",
                         "Standing Calf Raises", "Core"]

    def test_upper_pods_in_order(self):
        names = [p["exercise_name"] for p in content.UPPER_P2_SESSION["pods"]]
        assert names == ["Bent Over Barbell Row", "Incline Barbell Bench Press",
                         "Chest Pec Fly + Lat Pulldown (Superset)", "Arnold Press",
                         "Lateral Raise + Front Raise (Superset)", "Barbell Bicep Curl",
                         "Core Finisher"]

    @pytest.mark.parametrize("session", [content.LOWER_P2_SESSION, content.UPPER_P2_SESSION])
    def test_six_strength_pods_then_core(self, session):
        working = [p for p in session["pods"] if not p.get("finisher")]
        core = [p for p in session["pods"] if p.get("finisher")]
        assert len(working) == 6 and len(core) == 1
        assert all(p["track"] == "sets" and p["sets"] == 4 for p in working), "four working sets per pod"

    @pytest.mark.parametrize("session", [content.LOWER_P2_SESSION, content.UPPER_P2_SESSION])
    def test_the_block_is_six_weeks_at_five_minutes(self, session):
        b = session["block"]
        assert b["label"] == "Program #2" and b["weeks"] == 6
        assert b["station_minutes"] == 5 and b["sets"] == 4

    @pytest.mark.parametrize("session", [content.LOWER_P2_SESSION, content.UPPER_P2_SESSION])
    def test_every_pod_is_eight_reps(self, session):
        """The board gives one rep count for the whole block, not a range."""
        for p in session["pods"]:
            if p.get("finisher"):
                continue
            assert p["reps"].startswith("8"), p["exercise_name"]

    def test_the_supersets_name_both_movements(self):
        pods = {p["exercise_id"]: p for s in content.STRENGTH_P2_SESSIONS for p in s["pods"]}
        assert pods["ex_p2_fly_pulldown"]["machines"] == ["Chest Pec Fly", "Lat Pulldown"]
        assert pods["ex_p2_raises_superset"]["machines"] == ["Lateral Raise", "Front Raise"]
        assert pods["ex_p2_legpress_curl"]["machines"] == ["Leg Press", "Leg Extension"]

    def test_bulgarians_are_counted_per_leg(self):
        pod = next(p for p in content.LOWER_P2_SESSION["pods"] if "Bulgarian" in p["exercise_name"])
        assert pod["reps"] == "8 each leg"

    def test_the_core_pods_carry_their_protocol(self):
        for session, items in ((content.LOWER_P2_SESSION, ["Bicycle Abs", "Russian Twists"]),
                               (content.UPPER_P2_SESSION, ["Plate Pass Crunches", "Plate Twists"])):
            core = session["pods"][-1]
            assert [i["name"] for i in core["items"]] == items
            assert "30 sec" in core["protocol"] and "3 rounds" in core["protocol"]

    def test_no_exercise_id_is_shared_with_the_other_blocks(self):
        """A shared id would file Program #2's history under another block's."""
        p2 = {p["exercise_id"] for s in content.STRENGTH_P2_SESSIONS for p in s["pods"]}
        others = {p["exercise_id"] for s in content.STRENGTH_P1_SESSIONS +
                  (content.LOWER_BODY_SESSION, content.UPPER_BODY_SESSION) for p in s["pods"]}
        assert not (p2 & others)


class TestTheApp:
    def test_the_block_can_be_put_on_the_wall_in_one_line(self, api, member_auth):
        """Only the active block is listed, so the swap has to be this small."""
        assert content.STRENGTH_BLOCKS["p2"] == ["sess_upper_p2", "sess_lower_p2"]
        classes = requests.get(f"{api}/member/classes", headers=member_auth["headers"],
                               timeout=TIMEOUT).json()["classes"]
        strength = next(c for c in classes if c["key"] == "strength")
        listed = [s["session_id"] for s in strength["sessions"]]
        assert listed == content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK]

    @pytest.mark.parametrize("sid", ["sess_lower_p2", "sess_upper_p2"])
    def test_the_session_opens_with_four_set_rows(self, api, member_auth, sid):
        d = requests.get(f"{api}/member/session/{sid}?week=1", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()["session"]
        assert d["block"]["label"] == "Program #2"
        working = [p for p in d["pods"] if not p.get("finisher")]
        assert len(working) == 6 and all(p["sets"] == 4 for p in working)
        assert all("previous" in p for p in d["pods"])

    @pytest.mark.parametrize("sid", ["sess_lower_p2", "sess_upper_p2"])
    def test_every_pod_reaches_the_screen_with_its_cues(self, api, member_auth, sid):
        """The coaching notes are the board; a pod without them is half a pod."""
        pods = requests.get(f"{api}/member/session/{sid}?week=1", headers=member_auth["headers"],
                            timeout=TIMEOUT).json()["session"]["pods"]
        assert len(pods) == 7
        for p in pods:
            # The core pod's board gives a protocol where a lift gives cues.
            assert p.get("notes") or p.get("protocol"), p["exercise_name"]
