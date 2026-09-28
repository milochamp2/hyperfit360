"""Height and weight on the profile: setting them, and taking them back off.

These are the numbers BMI and the coach's briefing are built from, so a member
has to be able to correct a typo by emptying the box - not only by typing a
different number over it.
"""
import uuid

import requests

TIMEOUT = 30


def _new_member(api):
    email = f"bodytest_{uuid.uuid4().hex[:10]}@example.com"
    r = requests.post(f"{api}/auth/register",
                      json={"name": "Body Test", "email": email, "password": "FirstPass1!"},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {tok}"}}


def _save(api, m, body):
    r = requests.post(f"{api}/member/profile", json=body, headers=m["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["profile"]


class TestSettingThem:
    def test_both_are_saved(self, api):
        m = _new_member(api)
        p = _save(api, m, {"height_cm": 181, "weight_kg": 78.4})
        assert p["height_cm"] == 181.0 and p["weight_kg"] == 78.4

    def test_one_at_a_time_leaves_the_other_alone(self, api):
        m = _new_member(api)
        _save(api, m, {"height_cm": 181, "weight_kg": 78})
        p = _save(api, m, {"weight_kg": 80})
        assert p["height_cm"] == 181.0, "a request that says nothing about height must not erase it"
        assert p["weight_kg"] == 80.0

    def test_absurd_numbers_are_clamped_not_stored(self, api):
        m = _new_member(api)
        p = _save(api, m, {"height_cm": 5000, "weight_kg": -20})
        assert p["height_cm"] == 300.0 and p["weight_kg"] == 0.0


class TestClearingThem:
    def test_an_emptied_box_clears_the_value(self, api):
        """The app sends null for a box the member emptied."""
        m = _new_member(api)
        _save(api, m, {"height_cm": 181, "weight_kg": 78})
        p = _save(api, m, {"height_cm": None, "weight_kg": None})
        assert p["height_cm"] is None and p["weight_kg"] is None

    def test_clearing_one_keeps_the_other(self, api):
        m = _new_member(api)
        _save(api, m, {"height_cm": 181, "weight_kg": 78})
        p = _save(api, m, {"weight_kg": None})
        assert p["height_cm"] == 181.0
        assert p["weight_kg"] is None
