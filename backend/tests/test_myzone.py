"""MyZone connect and belt-data sync.

Like the Strava suite, these run whether or not MyZone credentials are set -
"not configured" is a supported state the app explains to members, so tests
accept both outcomes where the difference is purely config.

The field mapping is tested directly, because that is the part most likely to
need adjusting once MyZone's real response shape is known.
"""
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import myzone  # noqa: E402

TIMEOUT = 30


class TestStatus:
    def test_status_shape(self, api, member_auth):
        r = requests.get(f"{api}/member/myzone/status",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["configured"], bool)
        assert isinstance(d["connected"], bool)

    def test_status_requires_auth(self, api):
        assert requests.get(f"{api}/member/myzone/status", timeout=TIMEOUT).status_code == 401

    def test_sessions_requires_a_connection(self, api, member_auth):
        r = requests.get(f"{api}/member/myzone/sessions",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code in (404, 503), "no account linked yet"

    def test_authorize_requires_auth(self, api):
        assert requests.get(f"{api}/member/myzone/authorize", timeout=TIMEOUT).status_code == 401

    def test_disconnect_is_idempotent(self, api, member_auth):
        """Disconnecting something already gone should not error."""
        r = requests.delete(f"{api}/member/myzone",
                            headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200


class TestCallbackGuards:
    """The callback is public - MyZone redirects a browser to it with no auth."""

    def test_missing_code_is_handled(self, api):
        r = requests.get(f"{api}/member/myzone/callback", timeout=TIMEOUT)
        # A rendered page, not a stack trace. The status is a 4xx because the
        # request really was bad; what matters is that a human sees an
        # explanation rather than a JSON error.
        assert r.status_code < 500, "must not be an unhandled server error"
        assert "text/html" in r.headers.get("content-type", "")
        assert "didn't finish" in r.text or "not connected" in r.text.lower()

    def test_a_forged_state_is_refused(self, api):
        """State carries the member id, so it must be a token we signed."""
        r = requests.get(f"{api}/member/myzone/callback", timeout=TIMEOUT,
                         params={"code": "abc", "state": "not-a-real-token"})
        assert r.status_code < 500
        assert "expired" in r.text.lower() or "not connected" in r.text.lower()
        assert "access_token" not in r.text, "a forged state must never yield a token"


class TestTokenExpiry:
    def test_no_expiry_is_treated_as_valid(self):
        assert myzone.is_expired(None) is False

    def test_a_past_timestamp_is_expired(self):
        assert myzone.is_expired(1) is True

    def test_refresh_happens_slightly_early(self):
        """Refreshing exactly on the boundary risks lapsing mid-request."""
        import time
        assert myzone.is_expired(int(time.time()) + 30) is True    # inside the 60s margin
        assert myzone.is_expired(int(time.time()) + 600) is False


class TestSessionMapping:
    """Field names vary between providers; the mapper accepts the likely spellings."""

    def test_camel_case_is_read(self):
        out = myzone.public_session({
            "sessionId": "abc", "startDate": "2026-09-01T06:00:00Z",
            "MEPs": 42, "averageEffort": 78, "durationMinutes": 55, "caloriesBurned": 430})
        assert out["id"] == "abc"
        assert out["meps"] == 42 and out["effort"] == 78
        assert out["duration_min"] == 55 and out["calories"] == 430

    def test_snake_case_is_read(self):
        out = myzone.public_session({
            "session_id": "xyz", "start_time": "2026-09-01", "meps": 10,
            "effort": 60, "duration_min": 30, "calories": 200})
        assert out["id"] == "xyz" and out["meps"] == 10

    def test_missing_numbers_default_to_zero(self):
        """A partial session should render, not blow up the list."""
        out = myzone.public_session({"id": 7})
        assert out["id"] == "7"
        assert out["meps"] == 0 and out["calories"] == 0

    def test_an_empty_session_is_survivable(self):
        out = myzone.public_session({})
        assert out["id"] == "" and out["date"] is None


class TestConfig:
    def test_redirect_uri_is_under_our_own_api(self):
        assert "/api/member/myzone/callback" in myzone.REDIRECT_URI

    def test_scope_is_read_only(self):
        """Nothing should ever be written back to a member's MyZone account."""
        assert "write" not in myzone.SCOPE.lower()
