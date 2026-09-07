"""Coach-posted events, and what members see on their dashboard.

Coaches post from their Events tab; members read the same list on their home
screen. The behaviour that matters is ordering and expiry - an event nobody
can act on any more should not be the first thing a member sees.

Every event created here is prefixed TEST_ and deleted in a finally block:
these land on every member's dashboard, so litter is visible to real people.
"""
import uuid
from datetime import date, timedelta

import pytest
import requests

TIMEOUT = 30


def _iso(days_from_today: int) -> str:
    return (date.today() + timedelta(days=days_from_today)).isoformat()


def _create(api, auth, **kw):
    body = {"title": f"TEST_event {uuid.uuid4().hex[:6]}", **kw}
    r = requests.post(f"{api}/community/events", headers=auth["headers"],
                      json=body, timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["event"]


def _remove(api, auth, eid):
    requests.delete(f"{api}/community/events/{eid}", headers=auth["headers"], timeout=TIMEOUT)


def _events(api, auth, include_past=False):
    url = f"{api}/community/events" + ("?include_past=true" if include_past else "")
    r = requests.get(url, headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def event(api, coach_auth):
    ev = _create(api, coach_auth, date=_iso(7), time_label="9am - 11am",
                 location="Hyperfit Mitcham", body="Bring a towel.")
    try:
        yield ev
    finally:
        _remove(api, coach_auth, ev["id"])


class TestPosting:
    def test_a_coach_can_post_an_event(self, api, coach_auth, event):
        assert event["id"].startswith("ev_")
        assert event["time_label"] == "9am - 11am"
        assert event["location"] == "Hyperfit Mitcham"

    def test_members_see_what_the_coach_posted(self, api, coach_auth, member_auth, event):
        """The whole point: a coach posts, every member's dashboard shows it."""
        mine = [e for e in _events(api, member_auth)["events"] if e["id"] == event["id"]]
        assert mine, "a posted event must reach the member dashboard"
        assert mine[0]["title"] == event["title"]
        assert mine[0]["location"] == "Hyperfit Mitcham"

    def test_members_cannot_post_events(self, api, member_auth):
        r = requests.post(f"{api}/community/events", headers=member_auth["headers"],
                          json={"title": "TEST_not allowed"}, timeout=TIMEOUT)
        assert r.status_code == 403

    def test_members_cannot_delete_events(self, api, member_auth, event):
        r = requests.delete(f"{api}/community/events/{event['id']}",
                            headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403

    def test_an_empty_title_is_refused(self, api, coach_auth):
        r = requests.post(f"{api}/community/events", headers=coach_auth["headers"],
                          json={"title": "   "}, timeout=TIMEOUT)
        assert r.status_code == 400

    def test_posting_requires_auth(self, api):
        r = requests.post(f"{api}/community/events", json={"title": "x"}, timeout=TIMEOUT)
        assert r.status_code == 401


class TestUpcoming:
    def test_past_events_are_hidden_from_members(self, api, coach_auth, member_auth):
        past = _create(api, coach_auth, date=_iso(-3))
        try:
            ids = [e["id"] for e in _events(api, member_auth)["events"]]
            assert past["id"] not in ids, \
                "a member should not be shown an event that already happened"
        finally:
            _remove(api, coach_auth, past["id"])

    def test_a_coach_can_still_see_past_events_to_tidy_them(self, api, coach_auth):
        past = _create(api, coach_auth, date=_iso(-3))
        try:
            ids = [e["id"] for e in _events(api, coach_auth, include_past=True)["past"]]
            assert past["id"] in ids
        finally:
            _remove(api, coach_auth, past["id"])

    def test_todays_event_still_counts_as_upcoming(self, api, coach_auth, member_auth):
        """It has not happened yet at 9am - hiding it at midnight would be wrong."""
        today = _create(api, coach_auth, date=_iso(0))
        try:
            ids = [e["id"] for e in _events(api, member_auth)["events"]]
            assert today["id"] in ids
        finally:
            _remove(api, coach_auth, today["id"])

    def test_soonest_comes_first(self, api, coach_auth, member_auth):
        far = _create(api, coach_auth, date=_iso(30))
        near = _create(api, coach_auth, date=_iso(2))
        try:
            ids = [e["id"] for e in _events(api, member_auth)["events"]]
            assert ids.index(near["id"]) < ids.index(far["id"]), \
                "the next event must be the first one a member reads"
        finally:
            _remove(api, coach_auth, far["id"])
            _remove(api, coach_auth, near["id"])

    def test_undated_events_sort_after_dated_ones(self, api, coach_auth, member_auth):
        dated = _create(api, coach_auth, date=_iso(20))
        undated = _create(api, coach_auth)
        try:
            ids = [e["id"] for e in _events(api, member_auth)["events"]]
            assert ids.index(dated["id"]) < ids.index(undated["id"]), \
                "something with a real date is more actionable than a maybe"
        finally:
            _remove(api, coach_auth, dated["id"])
            _remove(api, coach_auth, undated["id"])

    def test_free_text_dates_are_never_hidden(self, api, coach_auth, member_auth):
        """Older events predate ISO dates; dropping them would lose them silently."""
        legacy = _create(api, coach_auth, date="Sat 12 Jul")
        try:
            ids = [e["id"] for e in _events(api, member_auth)["events"]]
            assert legacy["id"] in ids
        finally:
            _remove(api, coach_auth, legacy["id"])


class TestEditing:
    def test_a_coach_can_change_the_date(self, api, coach_auth, event):
        """Times move constantly; re-posting would lose the event's place."""
        r = requests.patch(f"{api}/community/events/{event['id']}",
                           headers=coach_auth["headers"],
                           json={"date": _iso(14), "time_label": "6pm"}, timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert r.json()["event"]["date"] == _iso(14)
        assert r.json()["event"]["time_label"] == "6pm"

    def test_editing_leaves_untouched_fields_alone(self, api, coach_auth, event):
        requests.patch(f"{api}/community/events/{event['id']}", headers=coach_auth["headers"],
                       json={"time_label": "7am"}, timeout=TIMEOUT)
        r = requests.patch(f"{api}/community/events/{event['id']}",
                           headers=coach_auth["headers"], json={}, timeout=TIMEOUT)
        assert r.json()["event"]["title"] == event["title"]
        assert r.json()["event"]["time_label"] == "7am"

    def test_members_cannot_edit_events(self, api, member_auth, event):
        r = requests.patch(f"{api}/community/events/{event['id']}",
                           headers=member_auth["headers"],
                           json={"title": "TEST_hijacked"}, timeout=TIMEOUT)
        assert r.status_code == 403

    def test_editing_an_unknown_event_is_a_404(self, api, coach_auth):
        r = requests.patch(f"{api}/community/events/ev_nope", headers=coach_auth["headers"],
                           json={"title": "x"}, timeout=TIMEOUT)
        assert r.status_code == 404

    def test_a_removed_event_leaves_the_member_dashboard(self, api, coach_auth, member_auth):
        ev = _create(api, coach_auth, date=_iso(5))
        _remove(api, coach_auth, ev["id"])
        ids = [e["id"] for e in _events(api, member_auth)["events"]]
        assert ev["id"] not in ids


class TestPhotos:
    """Event photos. Cloudinary may be unconfigured locally, so the signing
    tests accept 503 - what must hold either way is who is allowed to ask."""

    def test_only_staff_can_sign_an_event_upload(self, api, member_auth):
        """Events reach every member, so this is gated on role, not on age."""
        r = requests.post(f"{api}/media/sign", headers=member_auth["headers"],
                          json={"kind": "event"}, timeout=TIMEOUT)
        assert r.status_code == 403

    def test_a_coach_can_sign_an_event_upload(self, api, coach_auth):
        r = requests.post(f"{api}/media/sign", headers=coach_auth["headers"],
                          json={"kind": "event"}, timeout=TIMEOUT)
        assert r.status_code in (200, 503), r.text     # 503 = Cloudinary not set up here
        if r.status_code == 200:
            assert "events" in r.json()["folder"]

    def test_an_unknown_upload_kind_is_refused(self, api, coach_auth):
        r = requests.post(f"{api}/media/sign", headers=coach_auth["headers"],
                          json={"kind": "../../etc"}, timeout=TIMEOUT)
        assert r.status_code == 400

    def test_a_foreign_image_url_is_refused(self, api, coach_auth):
        """Only our own Cloudinary account - otherwise this is an open redirect
        onto every member's dashboard."""
        r = requests.post(f"{api}/community/events", headers=coach_auth["headers"],
                          json={"title": f"TEST_evil {uuid.uuid4().hex[:6]}",
                                "photo_url": "https://evil.example.com/tracker.png"},
                          timeout=TIMEOUT)
        assert r.status_code == 400

    def test_a_foreign_image_url_is_refused_on_edit_too(self, api, coach_auth, event):
        r = requests.patch(f"{api}/community/events/{event['id']}",
                           headers=coach_auth["headers"],
                           json={"photo_url": "https://evil.example.com/x.png"}, timeout=TIMEOUT)
        assert r.status_code == 400

    def test_an_event_without_a_photo_is_still_fine(self, api, coach_auth, event):
        """The photo is optional and its absence must be null, not a broken image."""
        assert event.get("photo_url") is None
        assert event.get("photo_thumb") is None

    def test_clearing_a_photo_is_possible(self, api, coach_auth, event):
        """Empty string clears; absent leaves alone. Conflating them would make
        removing a picture impossible."""
        r = requests.patch(f"{api}/community/events/{event['id']}",
                           headers=coach_auth["headers"],
                           json={"photo_url": ""}, timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert r.json()["event"]["photo_url"] is None

    def test_omitting_the_photo_field_leaves_it_untouched(self, api, coach_auth, event):
        r = requests.patch(f"{api}/community/events/{event['id']}",
                           headers=coach_auth["headers"],
                           json={"time_label": "8am"}, timeout=TIMEOUT)
        assert r.status_code == 200
        assert "photo_url" in r.json()["event"]


class TestChatIsGone:
    """Chat was removed - members must not be able to post into a dead thread."""

    def test_member_chat_endpoint_is_gone(self, api, member_auth):
        r = requests.get(f"{api}/member/chat", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404

    def test_member_cannot_send_a_chat_message(self, api, member_auth):
        r = requests.post(f"{api}/member/chat", headers=member_auth["headers"],
                          json={"text": "anyone there?"}, timeout=TIMEOUT)
        assert r.status_code == 404, "a message nobody will ever read must not be accepted"

    def test_coach_chat_threads_endpoint_is_gone(self, api, coach_auth):
        r = requests.get(f"{api}/coach/chat/threads", headers=coach_auth["headers"],
                         timeout=TIMEOUT)
        assert r.status_code == 404
