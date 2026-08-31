"""Strava connected-app: OAuth handshake, status, activities, disconnect.

These run whether or not STRAVA_CLIENT_ID/SECRET are set on the server — the
"not configured" branch is a supported state (the app shows a card explaining it),
so each test accepts both outcomes where the difference is purely config.
"""
import requests

TIMEOUT = 30


def _status(api, auth):
    r = requests.get(f"{api}/member/strava/status", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


class TestStravaStatus:
    def test_status_shape(self, api, member_auth):
        d = _status(api, member_auth)
        assert isinstance(d.get("configured"), bool)
        assert isinstance(d.get("connected"), bool)
        if d["connected"]:
            # The Programs row prints this straight into "Synced as {name}".
            assert d.get("athlete_name")
            assert "can_read_activities" in d

    def test_status_requires_auth(self, api):
        r = requests.get(f"{api}/member/strava/status", timeout=TIMEOUT)
        assert r.status_code == 401


class TestStravaAuthorize:
    def test_authorize_url_or_clean_503(self, api, member_auth):
        r = requests.get(f"{api}/member/strava/authorize", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code in (200, 503), r.text
        if r.status_code == 503:
            assert "not configured" in r.json()["detail"]
            return
        url = r.json()["url"]
        assert url.startswith("https://www.strava.com/oauth/authorize?")
        # state carries the member across the credential-less callback; scope stays read-only.
        assert "state=" in url and "client_id=" in url and "redirect_uri=" in url
        assert "activity%3Aread" in url or "activity:read" in url
        assert "write" not in url

    def test_authorize_requires_auth(self, api):
        r = requests.get(f"{api}/member/strava/authorize", timeout=TIMEOUT)
        assert r.status_code == 401


class TestStravaCallback:
    """The callback is public — Strava redirects a browser to it with no app token —
    so its only defence is the signed state, and that has to hold."""

    def test_missing_params_is_a_page_not_a_crash(self, api):
        r = requests.get(f"{api}/member/strava/callback", timeout=TIMEOUT)
        assert r.status_code == 400
        assert "Not connected" in r.text

    def test_garbage_state_rejected(self, api):
        r = requests.get(f"{api}/member/strava/callback",
                         params={"code": "x", "state": "not-a-token"}, timeout=TIMEOUT)
        assert r.status_code == 400
        assert "Link expired" in r.text

    def test_access_token_is_not_valid_state(self, api, member_auth):
        # A stolen access token must not double as OAuth state — the token type is
        # part of what's verified, so this has to be refused.
        r = requests.get(f"{api}/member/strava/callback",
                         params={"code": "x", "state": member_auth["token"]}, timeout=TIMEOUT)
        assert r.status_code == 400
        assert "Link expired" in r.text

    def test_strava_error_is_reported_not_swallowed(self, api):
        r = requests.get(f"{api}/member/strava/callback",
                         params={"error": "access_denied"}, timeout=TIMEOUT)
        assert r.status_code == 400
        assert "Not connected" in r.text


class TestStravaActivities:
    def test_activities_requires_a_connection(self, api, member_auth):
        if _status(api, member_auth)["connected"]:
            r = requests.get(f"{api}/member/strava/activities",
                             headers=member_auth["headers"], timeout=TIMEOUT)
            assert r.status_code in (200, 502), r.text
            if r.status_code == 200:
                assert isinstance(r.json().get("activities"), list)
            return
        r = requests.get(f"{api}/member/strava/activities",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404
        assert "isn't connected" in r.json()["detail"]

    def test_activities_requires_auth(self, api):
        r = requests.get(f"{api}/member/strava/activities", timeout=TIMEOUT)
        assert r.status_code == 401


class TestStravaDisconnect:
    def test_disconnect_requires_auth(self, api):
        r = requests.delete(f"{api}/member/strava", timeout=TIMEOUT)
        assert r.status_code == 401
