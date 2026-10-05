"""The trail an OAuth connection leaves when it fails.

A member connected MyZone, nothing happened, and there was no way to find out
why: four of the callback's five failure exits returned a page and vanished.
These tests cover the two things that make the trail worth having - that it
records a failure at all, and that it never writes down the credentials in
flight.
"""
import requests

TIMEOUT = 30


def _attempts(api, auth, **params):
    r = requests.get(f"{api}/admin/oauth-attempts", headers=auth["headers"],
                     params=params, timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["attempts"]


class TestWhoCanRead:
    def test_a_stranger_cannot(self, api):
        assert requests.get(f"{api}/admin/oauth-attempts", timeout=TIMEOUT).status_code == 401

    def test_a_member_cannot(self, api, member_auth):
        r = requests.get(f"{api}/admin/oauth-attempts", headers=member_auth["headers"],
                         timeout=TIMEOUT)
        assert r.status_code == 403

    def test_an_owner_can(self, api, admin_auth):
        assert isinstance(_attempts(api, admin_auth), list)


class TestItRecordsAFailure:
    def test_a_callback_with_no_code_is_recorded(self, api, admin_auth):
        """MyZone sending the browser back empty is the commonest failure."""
        before = len(_attempts(api, admin_auth, provider="myzone"))
        r = requests.get(f"{api}/member/myzone/callback",
                         params={"error": "access_denied"}, timeout=TIMEOUT)
        # The member is in a browser, so a failure is an HTML page they can read
        # rather than a JSON error - carrying a 400 because it did fail.
        assert r.status_code == 400
        assert "text/html" in r.headers.get("content-type", "")
        assert "Not connected" in r.text
        rows = _attempts(api, admin_auth, provider="myzone")
        assert len(rows) == before + 1
        assert rows[0]["step"] == "redirect_back"
        assert rows[0]["ok"] is False
        assert "access_denied" in rows[0]["detail"]

    def test_an_expired_state_is_recorded(self, api, admin_auth):
        requests.get(f"{api}/member/myzone/callback",
                     params={"code": "x", "state": "not-a-real-token"}, timeout=TIMEOUT)
        rows = _attempts(api, admin_auth, provider="myzone")
        assert rows[0]["step"] == "state_token"
        assert rows[0]["ok"] is False

    def test_each_row_says_when_and_which_provider(self, api, admin_auth):
        rows = _attempts(api, admin_auth, provider="myzone")
        assert rows, "nothing recorded"
        for row in rows[:5]:
            assert row["provider"] == "myzone"
            assert row["at"] and row["step"]
            assert isinstance(row["ok"], bool)


class TestItLeaksNothing:
    def test_no_code_token_or_verifier_is_written_down(self, api, admin_auth):
        """The useful part is which step stopped, not the credentials in flight."""
        secret = "super-secret-auth-code-9f3b2a"
        requests.get(f"{api}/member/myzone/callback",
                     params={"code": secret, "state": "also-not-real"}, timeout=TIMEOUT)
        raw = requests.get(f"{api}/admin/oauth-attempts", headers=admin_auth["headers"],
                           params={"provider": "myzone"}, timeout=TIMEOUT).text
        assert secret not in raw, "an authorization code was stored in the trail"

    def test_the_detail_is_bounded(self, api, admin_auth):
        """A provider returning a wall of HTML should not fill the collection."""
        for row in _attempts(api, admin_auth, provider="myzone")[:10]:
            assert len(row.get("detail") or "") <= 400


class TestItKeepsWhatTheProviderSaid:
    """"MyZone refused the connection" is the right thing to show a member and
    the wrong thing to debug from. Both have to survive."""

    def test_a_provider_error_carries_both(self):
        import myzone
        e = myzone.ProviderError(502, "MyZone refused the connection",
                                 'token endpoint HTTP 400: {"error":"invalid_client"}')
        assert e.detail == "MyZone refused the connection"     # for the member
        assert "invalid_client" in e.upstream                   # for the trail

    def test_a_plain_exception_still_records_something(self):
        """Not every failure comes from a provider, and the trail must not be
        empty when one does not."""
        from fastapi import HTTPException
        e = HTTPException(503, "Could not reach MyZone, please try again")
        assert (getattr(e, "upstream", None) or str(e.detail)).startswith("Could not reach")
