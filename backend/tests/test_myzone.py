"""MyZone connect and belt-data sync.

Like the Strava suite, these run whether or not MyZone credentials are set -
"not configured" is a supported state the app explains to members, so tests
accept both outcomes where the difference is purely config.

MyZone has no sandbox, so nothing here calls their API. What is tested is
everything we control: the PKCE maths, the token-expiry arithmetic, the field
mapping, and the guards on our own endpoints.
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


class TestPKCE:
    """PKCE is mandatory on MyZone, so these are correctness, not hygiene."""

    def test_verifier_is_long_enough_to_be_unguessable(self):
        v = myzone.new_verifier()
        # RFC 7636 allows 43-128 characters; 32 random bytes lands at 43.
        assert 43 <= len(v) <= 128

    def test_two_verifiers_are_never_the_same(self):
        assert myzone.new_verifier() != myzone.new_verifier()

    def test_challenge_is_s256_of_the_verifier(self):
        import base64
        import hashlib
        v = myzone.new_verifier()
        expected = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).decode().rstrip("=")
        assert myzone.challenge_for(v) == expected

    def test_challenge_carries_no_base64_padding(self):
        """Padding is not base64url per the spec and providers reject it."""
        assert "=" not in myzone.challenge_for(myzone.new_verifier())

    def test_authorize_url_carries_the_challenge_not_the_verifier(self):
        if not myzone.configured():
            return
        url, verifier = myzone.authorize_url("state123")
        assert "code_challenge_method=S256" in url
        assert verifier not in url, "the verifier must never reach the browser"
        assert myzone.challenge_for(verifier) in url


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

    def test_expires_in_becomes_an_absolute_timestamp(self):
        """Storing the raw lifetime would make the token look valid forever."""
        import time
        out = myzone.with_expiry({"access_token": "x", "expires_in": 3600})
        assert abs(out["expires_at"] - (time.time() + 3600)) < 5

    def test_a_token_without_expires_in_is_left_alone(self):
        assert "expires_at" not in myzone.with_expiry({"access_token": "x"})


class TestMoveMapping:
    """Field names come from docs.myzone.org; older spellings stay supported."""

    def test_a_real_move_maps_across(self):
        out = myzone.public_session({
            "moveId": "abc", "start": "2026-09-01T06:00:00+00:00", "end": "2026-09-01T07:00:00+00:00",
            "meps": 42, "avgEffort": 78, "duration": 55, "calories": 430,
            "avgHr": 132, "peakHr": 171, "title": "Morning HYROX"})
        assert out["id"] == "abc"
        assert out["meps"] == 42 and out["effort"] == 78
        assert out["duration_min"] == 55 and out["calories"] == 430
        assert out["avg_hr"] == 132 and out["peak_hr"] == 171
        assert out["title"] == "Morning HYROX"
        assert out["date"].startswith("2026-09-01")

    def test_older_spellings_still_map(self):
        out = myzone.public_session({
            "session_id": "xyz", "start_time": "2026-09-01", "meps": 10,
            "effort": 60, "duration_min": 30, "calories": 200})
        assert out["id"] == "xyz" and out["meps"] == 10 and out["effort"] == 60

    def test_missing_numbers_default_to_zero(self):
        """A partial move should render, not blow up the list."""
        out = myzone.public_session({"moveId": 7})
        assert out["id"] == "7"
        assert out["meps"] == 0 and out["calories"] == 0

    def test_an_empty_move_is_survivable(self):
        out = myzone.public_session({})
        assert out["id"] == "" and out["date"] is None

    def test_heart_rate_is_absent_rather_than_zero_when_unknown(self):
        """0 bpm would render as a real reading; None renders as a dash."""
        out = myzone.public_session({"moveId": "a"})
        assert out["avg_hr"] is None and out["peak_hr"] is None


class TestConfig:
    def test_redirect_uri_is_under_our_own_api(self):
        assert "/api/member/myzone/callback" in myzone.REDIRECT_URI

    def test_scope_is_read_only(self):
        """Nothing should ever be written back to a member's MyZone account."""
        assert "write" not in myzone.SCOPE.lower()

    def test_the_scopes_the_app_actually_needs_are_requested(self):
        for needed in ("read:accounts", "read:moves"):
            assert needed in myzone.SCOPE

    def test_endpoints_are_myzones_published_hosts(self):
        assert myzone.AUTH_URL.startswith("https://auth.myzone.org/")
        assert myzone.TOKEN_URL.startswith("https://auth.myzone.org/")
        assert myzone.API_BASE == "https://ext-api.myzone.org/v1"

    def test_everything_is_https(self):
        for url in (myzone.AUTH_URL, myzone.TOKEN_URL, myzone.REVOKE_URL, myzone.API_BASE):
            assert url.startswith("https://"), url

    def test_the_cache_window_stays_inside_the_rate_limit(self):
        """Starter tier is 50k requests a month - an uncached screen would burn it."""
        assert myzone.CACHE_MINUTES >= 1
