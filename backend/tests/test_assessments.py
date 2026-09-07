"""The Week 1 / Week 12 test recorder.

This is what makes the 12-Week Program's before-and-after story: a coach
records a baseline, retests at week 12, and the difference becomes the
member's shareable progress report.

Because those numbers are shown to members, being wrong is worse than being
absent. Each test here pins a failure that was real:

* re-recording a week did nothing, so a mistyped baseline was permanent
* a retest on a different battery compared a sprint time to a squat weight
  and reported it as a percentage change
* an unknown battery id was accepted and stored

Two structural notes:

* Everything that writes assessments lives in ONE class. pytest.ini runs
  `--dist loadscope`, which pins a class to a single worker; split across
  classes these race, because they all write to the same athlete.
* They write to a QA account, never to the demo member someone signs in as -
  fake 1RMs on that account show up as real data on the member's own screens.
"""
import pytest
import requests

TIMEOUT = 30

GENERAL = "bat_general"
FOOTBALLER = "bat_footballer"


def _result(key="squat_1rm", name="Back Squat 1RM", unit="kg", value=100.0):
    return {"key": key, "name": name, "unit": unit, "value": value}


def _record(api, auth, member_id, week, battery=GENERAL, results=None):
    return requests.post(f"{api}/coach/test", headers=auth["headers"], json={
        "member_id": member_id, "battery_id": battery, "week": week,
        "complete": True, "results": results or [_result()]}, timeout=TIMEOUT)


def _compare(api, auth, member_id):
    r = requests.get(f"{api}/coach/member/{member_id}", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["assessments"]


@pytest.fixture(scope="module")
def athlete(api, coach_auth):
    """A QA account to write assessments to.

    Assessments have no delete endpoint, so these rows persist. Writing them to
    a throwaway account keeps invented 1RMs off any screen a person looks at.
    """
    rows = requests.get(f"{api}/coach/members", headers=coach_auth["headers"],
                        timeout=TIMEOUT).json()
    qa = next((r for r in rows if "qa" in (r.get("name") or "").lower()), None)
    if qa is None:
        pytest.skip("no QA account on this backend to write test assessments to")
    return qa["id"]


class TestRecorder:
    """Everything that writes - one class, so these run in sequence."""

    def test_re_recording_a_week_takes_effect(self, api, coach_auth, athlete):
        """A coach fixing a typo must actually fix it.

        Unsorted, the comparison took whichever row was written first, so a
        mistyped baseline stayed in the member's report permanently.
        """
        assert _record(api, coach_auth, athlete, 1, results=[_result(value=100)]).status_code == 200
        assert _record(api, coach_auth, athlete, 1, results=[_result(value=140)]).status_code == 200

        row = next(r for r in _compare(api, coach_auth, athlete)["comparison"]
                   if r["key"] == "squat_1rm")
        assert row["week1"] == 140, \
            f"the correction must win, not the original typo (got {row['week1']})"

    def test_a_matching_retest_is_compared(self, api, coach_auth, athlete):
        assert _record(api, coach_auth, athlete, 1, results=[_result(value=100)]).status_code == 200
        assert _record(api, coach_auth, athlete, 12, results=[_result(value=120)]).status_code == 200

        comp = _compare(api, coach_auth, athlete)
        row = next(r for r in comp["comparison"] if r["key"] == "squat_1rm")
        assert row["week1"] == 100 and row["week12"] == 120
        assert row["change_pct"] == 20.0
        assert row["improved"] is True
        assert comp["has_retest"] is True

    def test_direction_is_respected_for_time_based_measures(self, api, coach_auth, athlete):
        """A faster row is an improvement even though the number went down."""
        row_test = {"key": "row_2k", "name": "2km Row", "unit": "sec"}
        assert _record(api, coach_auth, athlete, 1,
                       results=[{**row_test, "value": 480.0}]).status_code == 200
        assert _record(api, coach_auth, athlete, 12,
                       results=[{**row_test, "value": 440.0}]).status_code == 200

        row = next(r for r in _compare(api, coach_auth, athlete)["comparison"]
                   if r["key"] == "row_2k")
        assert row["change_pct"] < 0
        assert row["improved"] is True, "faster is better for a row time"

    def test_a_retest_on_a_different_battery_is_refused(self, api, coach_auth, athlete):
        """The bug that produced a real -91.5% in a member's report."""
        assert _record(api, coach_auth, athlete, 1, GENERAL).status_code == 200
        r = _record(api, coach_auth, athlete, 12, FOOTBALLER,
                    results=[_result(key="sprint_20m", name="20m Sprint", unit="sec", value=8.5)])
        assert r.status_code == 400
        assert "Week 1" in r.json()["detail"], "the message must say why, not just refuse"

    def test_the_battery_is_remembered_on_the_member(self, api, coach_auth, athlete):
        """So a retest defaults to it months later instead of relying on memory."""
        assert _record(api, coach_auth, athlete, 1, GENERAL).status_code == 200
        rows = requests.get(f"{api}/coach/members", headers=coach_auth["headers"],
                            timeout=TIMEOUT).json()
        row = next((r for r in rows if r["id"] == athlete), None)
        assert row is not None and row["test_battery_id"] == GENERAL


class TestValidation:
    """Rejections - these write nothing, so they cannot race."""

    def test_an_unknown_battery_is_refused(self, api, coach_auth, athlete):
        """It used to be fetched, ignored, and the assessment stored anyway."""
        assert _record(api, coach_auth, athlete, 1,
                       battery="bat_does_not_exist").status_code == 400

    def test_a_measure_outside_the_battery_is_refused(self, api, coach_auth, athlete):
        """Otherwise the comparison divides unrelated quantities."""
        r = _record(api, coach_auth, athlete, 1,
                    results=[_result(key="yoyo", name="Yo-Yo Test", unit="level", value=14)])
        assert r.status_code == 400
        assert "Tailored General" in r.json()["detail"]

    def test_recording_requires_staff(self, api, member_auth):
        r = _record(api, member_auth, member_auth["user"]["id"], 1)
        assert r.status_code == 403

    def test_recording_requires_auth(self, api):
        r = requests.post(f"{api}/coach/test", json={
            "member_id": "x", "battery_id": GENERAL, "week": 1,
            "results": [_result()]}, timeout=TIMEOUT)
        assert r.status_code == 401

    def test_an_unknown_member_is_a_404(self, api, coach_auth):
        assert _record(api, coach_auth, "u_nobody", 1).status_code == 404


class TestMemberList:
    def test_the_list_says_who_is_on_the_twelve_week_program(self, api, coach_auth):
        """Week 1/12 is meaningless for anyone else, and the picker should say so."""
        rows = requests.get(f"{api}/coach/members", headers=coach_auth["headers"],
                            timeout=TIMEOUT).json()
        assert rows, "no members visible to this coach"
        assert all(isinstance(r["twelve_week_enrolled"], bool) for r in rows)
