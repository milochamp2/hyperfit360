"""Home page content: the gym's own details and the read-only services list.

Home explains what HYPERFIT360 provides; it is deliberately NOT a launcher.
Members choose what to actually train from the Programs tab, so no service
card carries a route. These tests hold that rule in place.
"""
import requests

TIMEOUT = 30


def _gym(api, auth):
    r = requests.get(f"{api}/member/gym", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


class TestGymInfo:
    def test_requires_auth(self, api):
        r = requests.get(f"{api}/member/gym", timeout=TIMEOUT)
        assert r.status_code == 401

    def test_gym_details_present(self, api, member_auth):
        g = _gym(api, member_auth)["gym"]
        for k in ("name", "tagline", "sub_tagline", "positioning", "address",
                  "maps_query", "phone", "phone_display", "email"):
            assert g.get(k), f"missing {k}"
        assert g["name"] == "HYPERFIT360"

    def test_three_sets_of_hours(self, api, member_auth):
        hours = _gym(api, member_auth)["gym"]["hours"]
        assert len(hours) == 3
        for h in hours:
            assert h.get("label") and h.get("value")
        # The ground-floor gym is the 24/7 one; Home tints it differently.
        always = [h for h in hours if h.get("always")]
        assert len(always) == 1 and "24/7" in always[0]["value"]

    def test_consult_removed(self, api, member_auth):
        """The free-consult card was taken off Home, so its data went with it."""
        assert "consult" not in _gym(api, member_auth)["gym"]


class TestOpeningHours:
    """A member checks these before driving over, so they have to be right."""

    def test_boxing_and_recovery_run_to_ten(self, api, member_auth):
        hours = {h["label"]: h["value"] for h in _gym(api, member_auth)["gym"]["hours"]}
        assert hours["Boxing \u00b7 The Hyper Chamber"] == "5:00am \u2013 10:00pm"
        assert hours["Recovery Hub"] == "5:00am \u2013 10:00pm"

    def test_the_gym_floor_is_still_always_open(self, api, member_auth):
        floor = next(h for h in _gym(api, member_auth)["gym"]["hours"] if h.get("always"))
        assert floor["value"] == "Open 24/7"


class TestHomeWelcome:
    """Home opens with prose: who the gym is, then the programs it runs."""

    def test_welcome_prose_present(self, api, member_auth):
        w = _gym(api, member_auth)["welcome"]
        assert w["heading"].startswith("Welcome")
        assert len(w["intro"]) >= 200, "the intro should be a real paragraph"
        assert w["programs_lead"] and w["facilities_lead"]
        assert len(w["facilities"]) >= 100

    def test_the_strength_blurb_counts_the_block_on_the_wall(self, api, member_auth):
        """It said "five-week" while Program #3 ran eight. The words have to come
        from the sheet, or they go stale every time the club swaps the wall."""
        import sys
        from pathlib import Path as _P
        sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
        import content

        weeks = content.active_strength_weeks()
        strength = next(p for p in _gym(api, member_auth)["welcome"]["programs"]
                        if p["key"] == "strength")
        assert f"{weeks}-week progression" in strength["desc"], strength["desc"]
        assert "{strength_block}" not in strength["desc"], "the placeholder reached a member"

    def test_the_copy_keeps_its_paragraphs(self, api, member_auth):
        """The club wrote it in paragraphs; one run-on block is not that copy."""
        w = _gym(api, member_auth)["welcome"]
        assert w["tagline"] and w["sign_off"]
        assert len(w["intro"].split("\n\n")) >= 3
        youth = next(p for p in w["programs"] if p["key"] == "twelve")
        assert youth["tagline"] == "Build strength. Grow confidence. See your progress."
        assert len(youth["desc"].split("\n\n")) >= 4
        assert "mentoring" in youth["desc"]

    def test_four_programs(self, api, member_auth):
        w = _gym(api, member_auth)["welcome"]
        assert [p["key"] for p in w["programs"]] == ["strength", "hyrox", "twelve", "pt"]

    def test_each_program_is_explained(self, api, member_auth):
        for p in _gym(api, member_auth)["welcome"]["programs"]:
            assert p.get("title") and p.get("icon")
            assert p["accent"].startswith("#")
            assert len(p["desc"]) >= 180, f"{p['key']} description is too thin"
            assert p["desc"].rstrip().endswith("."), f"{p['key']} is not a full sentence"

    def test_hybrid_and_boxing_are_not_programs(self, api, member_auth):
        """They're classes you book — described under facilities, not listed."""
        w = _gym(api, member_auth)["welcome"]
        keys = {p["key"] for p in w["programs"]}
        assert "hybrid" not in keys and "boxing" not in keys
        assert "Hyper Chamber" in w["facilities"], "boxing should still be mentioned"

    def test_old_services_list_is_gone(self, api, member_auth):
        assert "services" not in _gym(api, member_auth)

    def test_nothing_on_home_navigates(self, api, member_auth):
        """Home explains; programs are chosen from the Programs tab or the picker."""
        for p in _gym(api, member_auth)["welcome"]["programs"]:
            assert "route" not in p, f"{p['key']} still carries a route"
