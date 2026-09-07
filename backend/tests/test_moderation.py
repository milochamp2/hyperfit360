"""Report, block and the moderation queue.

App Store guideline 1.2 is the reason this exists: an app carrying member
photos needs a way to report a post, a way to block a member, and a queue
showing reports get acted on.

Two structural notes, both deliberate:

* Every message these tests create is prefixed TEST_ and deleted again in a
  finally block. The community feed is a real shared room and a test run must
  not leave litter in it.
* Everything that changes what the member account can see lives in ONE class.
  pytest.ini runs `--dist loadscope`, which pins a class to a single worker, so
  one class means these run in sequence. Split across classes they race - a
  block test hides the coach while a report test is asserting a coach post is
  visible. Only the stateless guards belong in the second class.
"""
import uuid

import pytest
import requests

TIMEOUT = 30


def _post(api, auth, text):
    r = requests.post(f"{api}/community/messages", headers=auth["headers"],
                      json={"text": text}, timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["message"]


def _hard_delete(api, auth, mid):
    requests.delete(f"{api}/community/messages/{mid}",
                    headers=auth["headers"], timeout=TIMEOUT)


def _visible_ids(api, auth):
    r = requests.get(f"{api}/community/messages", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return {m["id"] for m in r.json()["messages"]}


def _report(api, auth, mid, reason="spam"):
    return requests.post(f"{api}/community/messages/{mid}/report", headers=auth["headers"],
                         json={"reason": reason}, timeout=TIMEOUT)


@pytest.fixture
def coach_msg(api, coach_auth):
    """A throwaway post by someone other than the member, cleaned up after."""
    m = _post(api, coach_auth, f"TEST_moderation {uuid.uuid4().hex[:6]}")
    try:
        yield m
    finally:
        _hard_delete(api, coach_auth, m["id"])


class TestModeration:
    """Report, block and queue behaviour - sequential, shared member account."""

    # --- reporting ---------------------------------------------------------

    def test_reporting_hides_the_post_from_the_reporter(self, api, member_auth, coach_msg):
        assert coach_msg["id"] in _visible_ids(api, member_auth)
        assert _report(api, member_auth, coach_msg["id"]).status_code == 200
        assert coach_msg["id"] not in _visible_ids(api, member_auth), \
            "a reported post must disappear from the reporter's feed"

    def test_the_post_stays_up_for_everyone_else(self, api, coach_auth, member_auth, coach_msg):
        """One report is a complaint, not a verdict - it must not censor the room."""
        _report(api, member_auth, coach_msg["id"])
        assert coach_msg["id"] in _visible_ids(api, coach_auth)

    def test_reporting_twice_is_idempotent(self, api, member_auth, coach_msg):
        first = _report(api, member_auth, coach_msg["id"]).json()
        second = _report(api, member_auth, coach_msg["id"]).json()
        assert first["reports"] == second["reports"], \
            "one person must not be able to run the auto-withhold counter up alone"

    def test_a_junk_reason_is_accepted_as_other(self, api, member_auth, coach_msg):
        """Never reject a report over its category - the report itself matters."""
        assert _report(api, member_auth, coach_msg["id"], "../../etc/passwd").status_code == 200

    # --- blocking ----------------------------------------------------------

    def test_block_then_unblock_round_trips(self, api, member_auth, coach_auth):
        coach_id = coach_auth["user"]["id"]
        try:
            r = requests.post(f"{api}/member/block", headers=member_auth["headers"],
                              json={"member_id": coach_id}, timeout=TIMEOUT)
            assert r.status_code == 200, r.text
            listed = requests.get(f"{api}/member/blocks", headers=member_auth["headers"],
                                  timeout=TIMEOUT).json()["blocked"]
            assert coach_id in [b["id"] for b in listed]
        finally:
            requests.delete(f"{api}/member/block/{coach_id}",
                            headers=member_auth["headers"], timeout=TIMEOUT)

        listed = requests.get(f"{api}/member/blocks", headers=member_auth["headers"],
                              timeout=TIMEOUT).json()["blocked"]
        assert coach_id not in [b["id"] for b in listed], "unblock must actually undo it"

    def test_blocking_hides_that_author_entirely(self, api, member_auth, coach_auth, coach_msg):
        coach_id = coach_auth["user"]["id"]
        try:
            requests.post(f"{api}/member/block", headers=member_auth["headers"],
                          json={"member_id": coach_id}, timeout=TIMEOUT)
            assert coach_msg["id"] not in _visible_ids(api, member_auth)
        finally:
            requests.delete(f"{api}/member/block/{coach_id}",
                            headers=member_auth["headers"], timeout=TIMEOUT)

        assert coach_msg["id"] in _visible_ids(api, member_auth), \
            "unblocking must bring their posts back"

    # --- the staff queue ---------------------------------------------------

    def test_a_report_reaches_the_queue_and_can_be_dismissed(
            self, api, member_auth, coach_auth, coach_msg):
        _report(api, member_auth, coach_msg["id"])

        queue = requests.get(f"{api}/coach/reports", headers=coach_auth["headers"],
                             timeout=TIMEOUT).json()["reports"]
        mine = [r for r in queue if r["message_id"] == coach_msg["id"]]
        assert mine, "the report must show up in the staff queue"
        assert mine[0]["text_snapshot"] == coach_msg["text"], \
            "the queue must show what was reported, not just an id"

        r = requests.post(f"{api}/coach/reports/{mine[0]['id']}/resolve",
                          headers=coach_auth["headers"],
                          json={"action": "dismiss"}, timeout=TIMEOUT)
        assert r.status_code == 200, r.text

        still_open = requests.get(f"{api}/coach/reports", headers=coach_auth["headers"],
                                  timeout=TIMEOUT).json()["reports"]
        assert coach_msg["id"] not in [x["message_id"] for x in still_open], \
            "resolving must clear it from the open queue"

    def test_a_dismissed_post_stays_hidden_from_the_reporter(
            self, api, member_auth, coach_auth, coach_msg):
        """Dismissal restores the post for the room, not for the complainant."""
        _report(api, member_auth, coach_msg["id"])
        queue = requests.get(f"{api}/coach/reports", headers=coach_auth["headers"],
                             timeout=TIMEOUT).json()["reports"]
        rep = next(r for r in queue if r["message_id"] == coach_msg["id"])
        requests.post(f"{api}/coach/reports/{rep['id']}/resolve", headers=coach_auth["headers"],
                      json={"action": "dismiss"}, timeout=TIMEOUT)

        assert coach_msg["id"] not in _visible_ids(api, member_auth)
        assert coach_msg["id"] in _visible_ids(api, coach_auth)

    def test_removing_takes_the_post_down_for_everyone(
            self, api, member_auth, coach_auth, coach_msg):
        _report(api, member_auth, coach_msg["id"], "nudity")
        queue = requests.get(f"{api}/coach/reports", headers=coach_auth["headers"],
                             timeout=TIMEOUT).json()["reports"]
        rep = next(r for r in queue if r["message_id"] == coach_msg["id"])
        requests.post(f"{api}/coach/reports/{rep['id']}/resolve", headers=coach_auth["headers"],
                      json={"action": "remove"}, timeout=TIMEOUT)

        assert coach_msg["id"] not in _visible_ids(api, coach_auth), \
            "a removed post must be gone for staff too, not just members"


class TestGuards:
    """Stateless checks - these touch no shared visibility, so they can race freely."""

    def test_you_cannot_report_your_own_message(self, api, member_auth):
        mine = _post(api, member_auth, f"TEST_own {uuid.uuid4().hex[:6]}")
        try:
            assert _report(api, member_auth, mine["id"]).status_code == 400
        finally:
            _hard_delete(api, member_auth, mine["id"])

    def test_reporting_an_unknown_message_is_a_404(self, api, member_auth):
        assert _report(api, member_auth, "cm_doesnotexist").status_code == 404

    def test_reporting_requires_auth(self, api):
        r = requests.post(f"{api}/community/messages/cm_x/report",
                          json={"reason": "spam"}, timeout=TIMEOUT)
        assert r.status_code == 401

    def test_you_cannot_block_yourself(self, api, member_auth):
        r = requests.post(f"{api}/member/block", headers=member_auth["headers"],
                          json={"member_id": member_auth["user"]["id"]}, timeout=TIMEOUT)
        assert r.status_code == 400

    def test_blocking_a_stranger_is_a_404(self, api, member_auth):
        r = requests.post(f"{api}/member/block", headers=member_auth["headers"],
                          json={"member_id": "u_nobody"}, timeout=TIMEOUT)
        assert r.status_code == 404

    def test_unblocking_someone_never_blocked_is_fine(self, api, member_auth):
        r = requests.delete(f"{api}/member/block/u_nobody",
                            headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200

    def test_blocks_require_auth(self, api):
        assert requests.get(f"{api}/member/blocks", timeout=TIMEOUT).status_code == 401

    def test_members_cannot_read_the_queue(self, api, member_auth):
        """The queue names reporters - it is staff-only."""
        r = requests.get(f"{api}/coach/reports", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403

    def test_the_queue_requires_auth(self, api):
        assert requests.get(f"{api}/coach/reports", timeout=TIMEOUT).status_code == 401

    def test_resolving_an_unknown_report_is_a_404(self, api, coach_auth):
        r = requests.post(f"{api}/coach/reports/rep_nope/resolve",
                          headers=coach_auth["headers"],
                          json={"action": "dismiss"}, timeout=TIMEOUT)
        assert r.status_code == 404
