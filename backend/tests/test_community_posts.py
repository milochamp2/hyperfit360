"""Community updates: staff post, members comment and react.

The club asked for a feed only coaches and admins can post to. Members can
respond - a comment or one reaction per update - but never start a post.

Every update made here starts with TEST_ and is removed in a finally block,
because these show on every member's Community tab.
"""
import uuid

import pytest
import requests

TIMEOUT = 30


def _post(api, auth, **kw):
    body = {"body": f"TEST_update {uuid.uuid4().hex[:6]}", **kw}
    return requests.post(f"{api}/community/posts", headers=auth["headers"], json=body, timeout=TIMEOUT)


def _feed(api, auth):
    r = requests.get(f"{api}/community/posts", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


def _find(api, auth, pid):
    return next((p for p in _feed(api, auth)["posts"] if p["id"] == pid), None)


@pytest.fixture
def update(api, admin_auth):
    r = _post(api, admin_auth)
    assert r.status_code == 200, r.text
    post = r.json()["post"]
    try:
        yield post
    finally:
        requests.delete(f"{api}/community/posts/{post['id']}", headers=admin_auth["headers"], timeout=TIMEOUT)


class TestWhoMayPost:
    def test_an_admin_posts_and_members_see_it(self, api, member_auth, update):
        seen = _find(api, member_auth, update["id"])
        assert seen and seen["body"] == update["body"]
        assert seen["comment_count"] == 0 and seen["my_reaction"] is None

    def test_a_coach_can_post_too(self, api, coach_auth):
        r = _post(api, coach_auth)
        assert r.status_code == 200, r.text
        requests.delete(f"{api}/community/posts/{r.json()['post']['id']}",
                        headers=coach_auth["headers"], timeout=TIMEOUT)

    def test_a_member_cannot_post(self, api, member_auth):
        assert _post(api, member_auth).status_code == 403

    def test_a_member_cannot_edit_or_remove_an_update(self, api, member_auth, update):
        h = member_auth["headers"]
        assert requests.patch(f"{api}/community/posts/{update['id']}", headers=h,
                              json={"body": "hijacked"}, timeout=TIMEOUT).status_code == 403
        assert requests.delete(f"{api}/community/posts/{update['id']}", headers=h,
                               timeout=TIMEOUT).status_code == 403
        assert _find(api, member_auth, update["id"])["body"] == update["body"]

    def test_the_feed_says_who_is_staff(self, api, member_auth, admin_auth):
        assert _feed(api, member_auth)["is_staff"] is False
        assert _feed(api, admin_auth)["is_staff"] is True

    def test_strangers_see_nothing(self, api):
        assert requests.get(f"{api}/community/posts", timeout=TIMEOUT).status_code == 401

    def test_an_empty_update_is_refused(self, api, admin_auth):
        assert _post(api, admin_auth, body="   ").status_code == 400

    def test_a_photo_from_anywhere_else_is_refused(self, api, admin_auth):
        assert _post(api, admin_auth, photo_url="https://evil.example/x.jpg").status_code == 400

    def test_an_admin_can_edit_an_update(self, api, admin_auth, member_auth, update):
        r = requests.patch(f"{api}/community/posts/{update['id']}", headers=admin_auth["headers"],
                           json={"body": "TEST_ edited"}, timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert _find(api, member_auth, update["id"])["body"] == "TEST_ edited"

    def test_a_removed_update_disappears(self, api, admin_auth, member_auth):
        pid = _post(api, admin_auth).json()["post"]["id"]
        requests.delete(f"{api}/community/posts/{pid}", headers=admin_auth["headers"], timeout=TIMEOUT)
        assert _find(api, member_auth, pid) is None
        r = requests.post(f"{api}/community/posts/{pid}/comments", headers=member_auth["headers"],
                          json={"body": "late"}, timeout=TIMEOUT)
        assert r.status_code == 404


class TestReactions:
    def _react(self, api, auth, pid, emoji):
        return requests.post(f"{api}/community/posts/{pid}/react", headers=auth["headers"],
                             json={"emoji": emoji}, timeout=TIMEOUT)

    def test_react_swap_and_take_back(self, api, member_auth, update):
        pid = update["id"]
        d = self._react(api, member_auth, pid, "🔥").json()
        assert d["my_reaction"] == "🔥" and d["reactions"]["🔥"] == 1

        d = self._react(api, member_auth, pid, "💪").json()
        assert d["my_reaction"] == "💪", "one reaction per person - a new one replaces the old"
        assert d["reactions"]["🔥"] == 0 and d["reactions"]["💪"] == 1

        d = self._react(api, member_auth, pid, "💪").json()
        assert d["my_reaction"] is None and d["reactions"]["💪"] == 0, "tapping it again takes it back"

    def test_reactions_from_different_people_add_up(self, api, member_auth, coach_auth, update):
        self._react(api, member_auth, update["id"], "👏")
        self._react(api, coach_auth, update["id"], "👏")
        seen = _find(api, member_auth, update["id"])
        assert seen["reactions"]["👏"] == 2 and seen["my_reaction"] == "👏"

    def test_only_the_offered_reactions(self, api, member_auth, update):
        assert self._react(api, member_auth, update["id"], "💩").status_code == 400


class TestComments:
    def _comment(self, api, auth, pid, body):
        return requests.post(f"{api}/community/posts/{pid}/comments", headers=auth["headers"],
                             json={"body": body}, timeout=TIMEOUT)

    def test_a_member_comments_and_everyone_sees_it(self, api, member_auth, admin_auth, update):
        r = self._comment(api, member_auth, update["id"], "See you there!")
        assert r.status_code == 200, r.text
        seen = _find(api, admin_auth, update["id"])
        assert seen["comment_count"] == 1
        c = seen["comments"][0]
        assert c["body"] == "See you there!" and c["author_is_staff"] is False

    def test_members_are_shown_by_first_name_and_initial(self, api, member_auth, update):
        c = self._comment(api, member_auth, update["id"], "hi").json()["comment"]
        name = (member_auth["user"].get("name") or "").split()
        if len(name) > 1:
            assert c["author_name"] == f"{name[0]} {name[-1][0].upper()}."
        assert "@" not in c["author_name"], "an email address is never shown"

    def test_empty_and_overlong_comments_are_refused(self, api, member_auth, update):
        assert self._comment(api, member_auth, update["id"], "  ").status_code == 400
        assert self._comment(api, member_auth, update["id"], "x" * 501).status_code == 400

    def test_a_member_removes_their_own_comment_but_not_others(self, api, member_auth, coach_auth, update):
        pid = update["id"]
        mine = self._comment(api, member_auth, pid, "mine").json()["comment"]["id"]
        theirs = self._comment(api, coach_auth, pid, "coach's").json()["comment"]["id"]
        h = member_auth["headers"]
        assert requests.delete(f"{api}/community/posts/{pid}/comments/{theirs}", headers=h,
                               timeout=TIMEOUT).status_code == 403
        assert requests.delete(f"{api}/community/posts/{pid}/comments/{mine}", headers=h,
                               timeout=TIMEOUT).status_code == 200
        ids = [c["id"] for c in _find(api, member_auth, pid)["comments"]]
        assert mine not in ids and theirs in ids

    def test_staff_can_remove_any_comment(self, api, member_auth, admin_auth, update):
        pid = update["id"]
        cid = self._comment(api, member_auth, pid, "remove me").json()["comment"]["id"]
        assert requests.delete(f"{api}/community/posts/{pid}/comments/{cid}",
                               headers=admin_auth["headers"], timeout=TIMEOUT).status_code == 200
        assert _find(api, member_auth, pid)["comment_count"] == 0

    def test_who_may_delete_is_marked_per_viewer(self, api, member_auth, coach_auth, admin_auth, update):
        pid = update["id"]
        self._comment(api, coach_auth, pid, "from the coach")
        as_member = _find(api, member_auth, pid)["comments"][0]
        as_admin = _find(api, admin_auth, pid)["comments"][0]
        assert as_member["can_delete"] is False and as_admin["can_delete"] is True
        assert as_member["author_is_staff"] is True
