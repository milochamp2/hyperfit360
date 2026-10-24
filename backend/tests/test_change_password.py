"""Changing your own password while signed in.

Until this existed the only route was the emailed reset code, and no email
provider is configured - so nobody could change a password at all, including
the owner sitting on the seeded default that is committed to the repository.

These tests put the password back at the end of every case: the suite runs
against a live server, and a test that quietly changes a shared account's
password locks the rest of the suite out of it.
"""
import uuid

import requests

TIMEOUT = 30


def _new_member(api):
    """A throwaway account, so nothing here touches the shared logins."""
    email = f"pwtest_{uuid.uuid4().hex[:10]}@example.com"
    password = "FirstPass1!"
    r = requests.post(f"{api}/auth/register",
                      json={"name": "Password Test", "email": email, "password": password},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    return {"email": email, "password": password, "token": tok,
            "headers": {"Authorization": f"Bearer {tok}"}}


def _login(api, email, password):
    return requests.post(f"{api}/auth/login", json={"email": email, "password": password},
                         timeout=TIMEOUT)


class TestChangingIt:
    def test_the_new_password_is_the_one_that_works(self, api):
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": m["password"], "new_password": "SecondPass2!"},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text

        assert _login(api, m["email"], "SecondPass2!").status_code == 200
        assert _login(api, m["email"], m["password"]).status_code == 401

    def test_the_wrong_current_password_changes_nothing(self, api):
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": "NotTheOne9!", "new_password": "SecondPass2!"},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 400, r.text
        assert _login(api, m["email"], m["password"]).status_code == 200

    def test_the_current_password_is_required(self, api):
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password", json={"new_password": "SecondPass2!"},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 400, r.text
        assert _login(api, m["email"], m["password"]).status_code == 200

    def test_the_same_password_again_is_refused(self, api):
        """Not a security hole, but it means the member did not do what they meant to."""
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": m["password"], "new_password": m["password"]},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 400, r.text

    def test_a_short_password_is_refused(self, api):
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": m["password"], "new_password": "short7!"},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 422, r.text
        assert _login(api, m["email"], m["password"]).status_code == 200

    def test_signing_out_is_not_required_first(self, api):
        """Nobody is thrown out mid-session: the change hands back a fresh token,
        which the app keeps. Every earlier token - a stolen one included - ends."""
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": m["password"], "new_password": "SecondPass2!"},
                          headers=m["headers"], timeout=TIMEOUT)
        fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert requests.get(f"{api}/member/gym", headers=fresh, timeout=TIMEOUT).status_code == 200
        assert requests.get(f"{api}/member/gym", headers=m["headers"], timeout=TIMEOUT).status_code == 401


class TestWhoMayCallIt:
    def test_a_stranger_cannot(self, api):
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": "x", "new_password": "SecondPass2!"},
                          timeout=TIMEOUT)
        assert r.status_code == 401

    def test_it_is_not_admin_only(self, api, member_auth):
        """The owner has the same problem as everyone else, but so does everyone
        else - a member must be able to change their own."""
        m = _new_member(api)
        r = requests.post(f"{api}/auth/change-password",
                          json={"current_password": m["password"], "new_password": "SecondPass2!"},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text


class TestTheAudit:
    def test_the_change_is_recorded(self, api, admin_auth):
        m = _new_member(api)
        requests.post(f"{api}/auth/change-password",
                      json={"current_password": m["password"], "new_password": "SecondPass2!"},
                      headers=m["headers"], timeout=TIMEOUT)
        r = requests.get(f"{api}/admin/audit", headers=admin_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        events = r.json()
        assert any(e.get("action") == "password_changed" for e in events), \
            "a password change nobody asked for is worth noticing"
