"""The member dashboard and the coach's view of that member must agree.

Both screens answer the same questions - how far through the program is this
person, are they on track this week, how did they sleep, are they eating to
plan. They used to answer from separate queries with different limits, so a
member could read 62 sessions while their coach read 50.

These tests compare the two endpoints field by field for the same person. They
are the reason `_member_vitals` exists: if someone reintroduces a second
calculation, this suite fails rather than the numbers quietly drifting.
"""
import requests

TIMEOUT = 30

# Every field the member sees on their own home screen that the coach also
# shows. Left is the member's key path, right is the coach's flat key.
SHARED = [
    ("current_week", "current_week"),
    ("total_weeks", "total_weeks"),
    ("weekly_target", "weekly_target"),
    ("completed_this_week", "completed_this_week"),
    ("streak", "streak"),
    ("program_name", "pathway"),
]

SNAPSHOT = [("sessions_logged", "sessions_logged"), ("total_volume", "total_volume")]
GLANCE = [("readiness", "readiness"), ("readiness_band", "readiness_band"),
          ("nutrition_pct", "nutrition_pct"), ("nutrition_has_plan", "nutrition_has_plan"),
          ("recovery_this_week", "recovery_this_week")]


def _member_home(api, member_auth):
    r = requests.get(f"{api}/member/home", headers=member_auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


def _coach_view(api, coach_auth, member_id):
    r = requests.get(f"{api}/coach/member/{member_id}",
                     headers=coach_auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["member"]


class TestParity:
    def test_top_level_numbers_match(self, api, member_auth, coach_auth):
        home = _member_home(api, member_auth)
        coach = _coach_view(api, coach_auth, member_auth["user"]["id"])
        for mine, theirs in SHARED:
            assert home[mine] == coach[theirs], \
                f"{mine}: member sees {home[mine]!r}, coach sees {coach[theirs]!r}"

    def test_snapshot_numbers_match(self, api, member_auth, coach_auth):
        """sessions_logged is the one that actually broke - the coach capped at 50."""
        home = _member_home(api, member_auth)["snapshot"]
        coach = _coach_view(api, coach_auth, member_auth["user"]["id"])
        for mine, theirs in SNAPSHOT:
            assert home[mine] == coach[theirs], \
                f"{mine}: member sees {home[mine]!r}, coach sees {coach[theirs]!r}"

    def test_wellbeing_numbers_match(self, api, member_auth, coach_auth):
        home = _member_home(api, member_auth)["glance"]
        coach = _coach_view(api, coach_auth, member_auth["user"]["id"])
        for mine, theirs in GLANCE:
            assert home[mine] == coach[theirs], \
                f"{mine}: member sees {home[mine]!r}, coach sees {coach[theirs]!r}"

    def test_the_members_list_agrees_with_the_detail_view(self, api, coach_auth, member_auth):
        """Two coach screens showing different numbers is the same bug, internally."""
        rows = requests.get(f"{api}/coach/members", headers=coach_auth["headers"],
                            timeout=TIMEOUT).json()
        row = next((r for r in rows if r["id"] == member_auth["user"]["id"]), None)
        if row is None:
            return          # this coach does not own that athlete on this backend
        detail = _coach_view(api, coach_auth, member_auth["user"]["id"])
        for key in ("sessions_logged", "weeks_logged", "current_week",
                    "completed_this_week", "streak", "readiness"):
            assert row[key] == detail[key], f"{key} differs between list and detail"


class TestShape:
    def test_the_coach_view_carries_every_shared_field(self, api, coach_auth, member_auth):
        """A missing key renders as an empty dash, which reads as a real zero."""
        coach = _coach_view(api, coach_auth, member_auth["user"]["id"])
        for _, theirs in SHARED + SNAPSHOT + GLANCE:
            assert theirs in coach, f"coach view is missing {theirs}"

    def test_adherence_is_never_more_than_the_target(self, api, member_auth):
        home = _member_home(api, member_auth)
        assert home["completed_this_week"] <= home["weekly_target"], \
            "more sessions than the week asks for means days are being double counted"

    def test_current_week_stays_inside_the_program(self, api, member_auth):
        home = _member_home(api, member_auth)
        assert 1 <= home["current_week"] <= home["total_weeks"]

    def test_readiness_is_a_percentage_or_absent(self, api, member_auth):
        r = _member_home(api, member_auth)["glance"]["readiness"]
        assert r is None or 0 <= r <= 100

    def test_missing_readiness_is_never_banded_as_a_score(self, api, coach_auth, member_auth):
        """No reading must not be presented as if it were a low one.

        readiness_band returns display text, so the check is that an absent
        score never lands on one of the real bands - a member who simply has
        not logged today should not show up to a coach as struggling.
        """
        coach = _coach_view(api, coach_auth, member_auth["user"]["id"])
        if coach["readiness"] is None:
            assert coach["readiness_band"] not in ("Great", "Good", "Fair", "Low"), \
                "no reading must not be banded as if it were one"

    def test_myzone_state_is_visible_to_the_coach(self, api, coach_auth, member_auth):
        coach = _coach_view(api, coach_auth, member_auth["user"]["id"])
        assert isinstance(coach["myzone_connected"], bool)
