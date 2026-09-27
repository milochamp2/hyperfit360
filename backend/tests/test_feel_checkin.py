"""Hybrid X and Boxing are logged as a check-in, not station by station.

Nobody stands at a 60-second station writing down kilos, and a boxing class has
no sheet at all. What the coach wants back is how it felt, how hard it was out
of ten, and anything the member wants to say - so those three have to survive
the round trip, and the classes that DO count sets must not be turned into
check-ins by the same change.
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30


class TestTheContent:
    def test_hybrid_x_is_a_check_in(self):
        assert content.HYBRID_X_SESSION["log_style"] == "feel"

    def test_the_counted_classes_are_left_alone(self):
        """Power and Core still count rounds; Strength still counts sets."""
        for s in (content.HYBRID_CORE_SESSION, content.HYBRID_POWER_SESSION,
                  content.LOWER_BODY_SESSION, content.UPPER_P2_SESSION):
            assert "log_style" not in s, s["id"]

    def test_boxing_has_a_way_in(self):
        """The screen existed but nothing linked to it, so nobody could log a class."""
        card = next((c for c in content.CLASS_TYPES if c["key"] == "boxing"), None)
        assert card, "Boxing must be on the Programs tab"
        assert card["route"] == "/(member)/boxing"
        assert not card.get("info_only")

    def test_the_effort_scale_is_one_to_ten(self):
        assert "1-10" in content.EFFORT_PROMPT
        assert content.FEEL_OPTIONS and len(content.FEEL_OPTIONS) >= 3


class TestTheSessionScreen:
    """Hybrid X is off the card, but its session is still the thing a check-in
    is logged against - and Boxing's screen shares the same wording."""

    def test_hybrid_x_offers_the_check_in_wording(self, api, member_auth):
        d = requests.get(f"{api}/member/session/sess_hybrid_x?week=1",
                         headers=member_auth["headers"], timeout=TIMEOUT).json()
        assert d["session"]["log_style"] == "feel"
        assert d["feel_options"] == content.FEEL_OPTIONS
        assert d["feel_prompt"] and d["effort_prompt"]

    def test_a_check_in_saves_without_a_single_set(self, api, member_auth):
        body = {"session_id": "sess_hybrid_x", "session_title": "Hybrid X", "week": 4,
                "day": "flex", "entries": [], "feel": "Good", "effort": 8,
                "session_notes": "Legs went on round three."}
        r = requests.post(f"{api}/member/workout-log", json=body,
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text

        back = requests.get(f"{api}/member/session/sess_hybrid_x?week=4",
                            headers=member_auth["headers"], timeout=TIMEOUT).json()["existing_log"]
        assert back["feel"] == "Good" and back["effort"] == 8
        assert back["session_notes"] == "Legs went on round three."

    @pytest.mark.parametrize("effort", [-1, 11])
    def test_an_effort_off_the_scale_is_refused(self, api, member_auth, effort):
        body = {"session_id": "sess_hybrid_x", "session_title": "Hybrid X", "week": 5,
                "day": "flex", "entries": [], "effort": effort}
        r = requests.post(f"{api}/member/workout-log", json=body,
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 422, r.text


class TestBoxing:
    def test_the_screen_gets_the_same_wording(self, api, member_auth):
        d = requests.get(f"{api}/member/boxing", headers=member_auth["headers"], timeout=TIMEOUT).json()
        assert d["feel_options"] == content.FEEL_OPTIONS
        assert "1-10" in d["effort_prompt"]

    def test_feel_effort_and_notes_round_trip(self, api, member_auth):
        week = requests.get(f"{api}/member/boxing", headers=member_auth["headers"],
                            timeout=TIMEOUT).json()["week"]
        r = requests.post(f"{api}/member/boxing/log",
                          json={"week": week, "feel": "Flat", "effort_scale": 6,
                                "notes": "Shoulder tight on the pads."},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text

        d = requests.get(f"{api}/member/boxing?week={week}", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()
        assert d["existing"]["feel"] == "Flat"
        assert d["existing"]["effort_scale"] == 6
        assert d["existing"]["notes"] == "Shoulder tight on the pads."
        assert d["history"][0]["effort_scale"] == 6

    @pytest.mark.parametrize("bad", [0, 11])
    def test_an_effort_off_the_scale_is_refused(self, api, member_auth, bad):
        r = requests.post(f"{api}/member/boxing/log", json={"week": 1, "effort_scale": bad},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 422, r.text
