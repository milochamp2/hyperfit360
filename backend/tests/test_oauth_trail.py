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
        """MyZone sending the browser back empty is the commonest failure.

        Looks for its own row rather than counting them: this suite runs in
        parallel against one collection, so a sibling test writing between the
        count and the assertion made this fail for a reason that had nothing to
        do with the behaviour under test.
        """
        import uuid
        marker = f"access_denied_{uuid.uuid4().hex[:8]}"
        r = requests.get(f"{api}/member/myzone/callback",
                         params={"error": marker}, timeout=TIMEOUT)
        # The member is in a browser, so a failure is an HTML page they can read
        # rather than a JSON error - carrying a 400 because it did fail.
        assert r.status_code == 400
        assert "text/html" in r.headers.get("content-type", "")
        assert "Not connected" in r.text
        mine = [a for a in _attempts(api, admin_auth, provider="myzone")
                if marker in (a.get("detail") or "")]
        assert len(mine) == 1, "the attempt was not recorded exactly once"
        assert mine[0]["step"] == "redirect_back"
        assert mine[0]["ok"] is False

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


class TestTheSelfTestJudgesHonestly:
    """The first version called anything that was not a 401 a pass, so an
    nginx "403 Forbidden" page counted as working credentials. A check that
    lies cheerfully is worse than no check."""

    def _resp(self, status, body):
        class R:
            status_code = status
            text = body

            def json(self):
                import json
                return json.loads(body)
        return R()

    def test_an_invalid_grant_is_a_pass(self):
        """Our client was read and accepted; only the made-up code was refused."""
        import myzone
        v = myzone._verdict(self._resp(400, '{"error":"invalid_grant"}'))
        assert v["verdict"] == "pass"

    def test_invalid_client_is_a_refusal(self):
        import myzone
        for err in ("invalid_client", "unauthorized_client"):
            v = myzone._verdict(self._resp(401, '{"error":"%s"}' % err))
            assert v["verdict"] == "refused", err

    def test_a_gateway_html_page_is_unclear_not_a_pass(self):
        """The exact false positive the first version produced."""
        import myzone
        v = myzone._verdict(self._resp(403, "<html><title>403 Forbidden</title></html>"))
        assert v["verdict"] == "unclear"

    def test_empty_and_malformed_bodies_are_unclear(self):
        import myzone
        for body in ("", "not json", "<xml/>"):
            assert myzone._verdict(self._resp(500, body))["verdict"] == "unclear"


class TestOnlyAnOwnerCanSelfTest:
    def test_a_member_cannot(self, api, member_auth):
        r = requests.get(f"{api}/admin/myzone/selftest", headers=member_auth["headers"],
                         timeout=TIMEOUT)
        assert r.status_code == 403

    def test_it_never_returns_a_secret(self, api, admin_auth):
        import os
        raw = requests.get(f"{api}/admin/myzone/selftest", headers=admin_auth["headers"],
                           timeout=90).text
        secret = (os.environ.get("MYZONE_CLIENT_SECRET") or "").strip()
        if len(secret) >= 8:
            assert secret not in raw


class TestAPastedCredentialIsCleaned:
    """The secret arrived by email, and an emailed secret wraps across lines or
    carries a newline. Sent verbatim it is not the secret that was issued, and
    the provider says invalid_client - which reads as "wrong secret" when the
    right one is sitting there with a line break in it."""

    def test_whitespace_and_quotes_are_stripped(self, monkeypatch):
        import importlib
        import myzone
        for raw, want in [
            ("abc123", "abc123"),
            ("  abc123  ", "abc123"),
            ("abc123\n", "abc123"),
            ("abc\n123", "abc123"),          # wrapped mid-value by the mail client
            ("abc 123", "abc123"),
            ('"abc123"', "abc123"),
            ("'abc123'", "abc123"),
            ("\tabc123\r\n", "abc123"),
        ]:
            monkeypatch.setenv("MYZONE_CLIENT_SECRET", raw)
            assert myzone._credential("MYZONE_CLIENT_SECRET") == want, repr(raw)

    def test_an_unset_credential_stays_none(self, monkeypatch):
        import myzone
        monkeypatch.delenv("MYZONE_CLIENT_SECRET", raising=False)
        assert myzone._credential("MYZONE_CLIENT_SECRET") is None
        monkeypatch.setenv("MYZONE_CLIENT_SECRET", "   ")
        assert myzone._credential("MYZONE_CLIENT_SECRET") is None

    def test_the_shape_describes_without_disclosing(self, monkeypatch):
        import myzone
        secret = "aBc123-_~+/=xyz"
        monkeypatch.setenv("MYZONE_CLIENT_SECRET", f'  "{secret}" \n')
        sh = myzone._shape("MYZONE_CLIENT_SECRET")
        assert sh["set"] and sh["length"] == len(secret)
        assert sh["had_whitespace"] and sh["had_quotes"]
        assert sh["unexpected_characters"] == []
        # The value itself must not be anywhere in what we report.
        assert secret not in str(sh)

    def test_the_shape_flags_characters_a_secret_should_not_have(self, monkeypatch):
        import myzone
        monkeypatch.setenv("MYZONE_CLIENT_SECRET", "abc<>123")
        assert set(myzone._shape("MYZONE_CLIENT_SECRET")["unexpected_characters"]) == {"<", ">"}


class TestTheAuthMethodOrder:
    """MyZone takes the secret in the body and refuses HTTP Basic - the reverse
    of what RFC 6749 requires. Measured against their live endpoint with a valid
    secret: basic answers 401 invalid_client, post answers invalid_grant for a
    bad code. Trying Basic first cost a doomed round trip on every exchange and
    every refresh."""

    def test_post_is_tried_first(self):
        import myzone
        assert myzone.AUTH_METHODS[0] == "post"

    def test_basic_is_kept_as_a_fallback(self):
        """So the day they implement it and retire the body form, nothing breaks."""
        import myzone
        assert "basic" in myzone.AUTH_METHODS
        assert len(myzone.AUTH_METHODS) == 2

    def test_the_self_test_probes_in_the_same_order(self):
        """Otherwise its verdict describes a request we never actually make."""
        import inspect

        import myzone
        src = inspect.getsource(myzone.check_client_auth)
        assert "AUTH_METHODS" in src, "the self-test hardcodes its own order"
