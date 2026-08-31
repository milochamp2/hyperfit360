"""Account deletion - App Store guideline 5.1.1(v).

Deletion is irreversible, so most of what matters here is what does NOT happen:
the wrong confirmation, a missing password, or no auth at all must all be
refused. The happy path runs against a throwaway account created in the test,
never against a seeded one.
"""
import uuid

import requests

TIMEOUT = 30


def _register(api, sess=None):
    """A disposable member, so the destructive test never touches a real account."""
    email = f"deltest_{uuid.uuid4().hex[:8]}@example.com"
    password = "Delete1234#"
    r = requests.post(f"{api}/auth/register", timeout=TIMEOUT, json={
        "email": email, "mobile": "0400000123", "password": password, "name": "Del Tester"})
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    return {"email": email, "password": password, "token": tok,
            "headers": {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}}


class TestGuards:
    def test_requires_auth(self, api):
        r = requests.delete(f"{api}/member/account", json={"confirm": "DELETE"}, timeout=TIMEOUT)
        assert r.status_code == 401

    def test_wrong_confirmation_word_is_refused(self, api):
        m = _register(api)
        r = requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                            json={"confirm": "delete", "password": m["password"]})
        assert r.status_code == 400, "the confirmation is case-sensitive on purpose"
        # and the account still works
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 200

    def test_missing_confirmation_is_refused(self, api):
        m = _register(api)
        r = requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                            json={"password": m["password"]})
        assert r.status_code == 422, "confirm is required by the model"

    def test_wrong_password_is_refused(self, api):
        m = _register(api)
        r = requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                            json={"confirm": "DELETE", "password": "NotMyPassword1#"})
        assert r.status_code == 403
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 200

    def test_password_account_cannot_delete_without_one(self, api):
        """A stolen token alone must not be enough to destroy an account."""
        m = _register(api)
        r = requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                            json={"confirm": "DELETE"})
        assert r.status_code == 403


class TestDeletion:
    def test_deletes_the_account_and_blocks_sign_in(self, api):
        m = _register(api)

        # leave some data behind so there is something to remove
        requests.post(f"{api}/member/whatsapp/opt-in", headers=m["headers"], timeout=TIMEOUT,
                      json={"number": "0421 327 425"})

        r = requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                            json={"confirm": "DELETE", "password": m["password"]})
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True

        # the token is now attached to a user that no longer exists
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 401

        # and the credentials no longer work
        again = requests.post(f"{api}/auth/login", timeout=TIMEOUT,
                              json={"email": m["email"], "password": m["password"]})
        assert again.status_code == 401, "a deleted account must not be able to sign back in"

    def test_reports_what_it_removed(self, api):
        m = _register(api)
        r = requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                            json={"confirm": "DELETE", "password": m["password"]})
        assert r.status_code == 200
        assert isinstance(r.json()["deleted"], dict), "the response says what was cleared"

    def test_email_is_free_to_register_again(self, api):
        """Deletion means gone, not merely disabled."""
        m = _register(api)
        requests.delete(f"{api}/member/account", headers=m["headers"], timeout=TIMEOUT,
                        json={"confirm": "DELETE", "password": m["password"]})
        r = requests.post(f"{api}/auth/register", timeout=TIMEOUT, json={
            "email": m["email"], "mobile": "0400000123",
            "password": "Fresh1234#", "name": "Del Tester"})
        assert r.status_code == 200, "the address should be reusable once the account is gone"
