"""Strava: connecting, reading a member's runs, and disconnecting.

A member connects their own account so the runs they already record there fill
in the timed pods here. Read-only, their own data only.

Strava is not configured on a developer machine, so the tests that need live
credentials skip rather than fail. What can be tested without them - the token
expiry maths, what counts as a run, who may call these endpoints - is tested
here, because those are where the mistakes would be.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import strava  # noqa: E402

TIMEOUT = 30


class TestWhatCountsAsARun:
    @pytest.mark.parametrize("kind", ["Run", "TrailRun", "VirtualRun"])
    def test_runs_count(self, kind):
        """A treadmill session comes back as VirtualRun, and that is exactly
        what members do for the runs in these programs."""
        assert strava.is_run({"type": kind})

    @pytest.mark.parametrize("kind", ["Ride", "Swim", "WeightTraining", "Walk", ""])
    def test_everything_else_does_not(self, kind):
        assert not strava.is_run({"type": kind})


class TestTokenExpiry:
    def test_a_token_in_the_past_is_expired(self):
        past = int(datetime.now(timezone.utc).timestamp()) - 60
        assert strava.expired({"expires_at": past})

    def test_a_token_expiring_imminently_counts_as_expired(self):
        """Refreshing a token that has 30 seconds left is cheaper than a call
        that fails halfway through a member's session."""
        soon = int(datetime.now(timezone.utc).timestamp()) + 30
        assert strava.expired({"expires_at": soon})

    def test_a_fresh_token_is_not(self):
        later = int(datetime.now(timezone.utc).timestamp()) + 3600
        assert not strava.expired({"expires_at": later})

    def test_a_missing_expiry_is_treated_as_expired(self):
        """Better a wasted refresh than a 401 in front of a member."""
        assert strava.expired({})


class TestConfiguration:
    def test_the_scope_does_not_ask_for_private_activities(self):
        """activity:read_all would hand us runs a member marked private. We
        have no business with those."""
        assert "activity:read_all" not in strava.SCOPE
        assert "activity:read" in strava.SCOPE

    def test_we_never_ask_for_write_access(self):
        assert "write" not in strava.SCOPE

    def test_the_callback_is_on_the_club_s_own_domain(self):
        assert strava.REDIRECT_URI.endswith("/api/member/strava/callback")

    def test_the_brand_wording_is_theirs(self):
        """Strava's API agreement dictates the button and the attribution."""
        assert strava.BRAND["connect_label"] == "Connect with Strava"
        assert strava.BRAND["powered_by"] == "Powered by Strava"
        assert strava.BRAND["colour"].upper() == "#FC4C02"


class TestWhoMayCall:
    def test_a_stranger_cannot_read_status(self, api):
        assert requests.get(f"{api}/member/strava/status", timeout=TIMEOUT).status_code == 401

    def test_a_stranger_cannot_start_a_connection(self, api):
        assert requests.get(f"{api}/member/strava/authorize", timeout=TIMEOUT).status_code == 401

    def test_a_stranger_cannot_read_runs(self, api):
        assert requests.get(f"{api}/member/strava/runs", timeout=TIMEOUT).status_code == 401

    def test_the_callback_is_public_but_refuses_nonsense(self, api):
        """Strava redirects a browser here with no credentials, so it cannot
        require auth - but it must not accept an unsigned state either."""
        r = requests.get(f"{api}/member/strava/callback?code=x&state=not-a-real-token",
                         timeout=TIMEOUT)
        # 400 with a page a person can read, rather than a stack trace or a
        # connection made on a forged state.
        # Since Strava was retired every callback is refused the same way.
        assert r.status_code in (200, 400)
        assert "text/html" in r.headers.get("content-type", "")
        text = r.text.lower()
        assert "expired" in text or "not connected" in text or "no longer available" in text
        assert "Traceback" not in r.text


class TestAMemberWhoHasNotConnected:
    def test_status_says_so_rather_than_failing(self, api, member_auth):
        d = requests.get(f"{api}/member/strava/status", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()
        assert d["connected"] is False
        assert "configured" in d

    def test_reading_runs_is_refused_clearly(self, api, member_auth):
        r = requests.get(f"{api}/member/strava/runs", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 400
        assert "not connected" in r.text.lower()

    def test_disconnecting_when_not_connected_is_harmless(self, api, member_auth):
        """A member tapping disconnect twice should not see an error."""
        r = requests.delete(f"{api}/member/strava", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200


class TestTheIntegrationsPage:
    def test_strava_is_listed_for_the_owner(self, api, admin_auth):
        d = requests.get(f"{api}/admin/integrations", headers=admin_auth["headers"],
                         timeout=TIMEOUT).json()
        row = next((i for i in d["integrations"] if i["key"] == "strava"), None)
        assert row, "the owner needs to see whether Strava is switched on"
        if not row["ready"]:
            assert set(row["missing"]) <= {"STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET"}

    def test_it_does_not_leak_the_secret(self, api, admin_auth):
        import os
        raw = requests.get(f"{api}/admin/integrations", headers=admin_auth["headers"],
                           timeout=TIMEOUT).text
        secret = (os.environ.get("STRAVA_CLIENT_SECRET") or "").strip()
        if len(secret) >= 8:
            assert secret not in raw


@pytest.mark.skipif(not strava.configured(), reason="no Strava credentials on this machine")
class TestWithCredentials:
    def test_the_authorize_url_is_strava_s(self, api, member_auth):
        d = requests.get(f"{api}/member/strava/authorize", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()
        assert d["url"].startswith("https://www.strava.com/oauth/authorize")
        assert "client_id=" in d["url"] and "state=" in d["url"]
        assert "activity%3Aread" in d["url"] or "activity:read" in d["url"]


class TestStravaIsRetired:
    """Strava was removed from the app in November 2026: no new connections,
    and every existing one ended at Strava and deleted here."""

    def test_nobody_can_connect(self, api, member_auth):
        d = requests.get(f"{api}/member/strava/status", headers=member_auth["headers"], timeout=TIMEOUT).json()
        assert d["open"] is False and d["connected"] is False
        assert "no longer" in d["closed_note"]
        r = requests.get(f"{api}/member/strava/authorize", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 503

    def test_a_late_callback_creates_nothing(self, api):
        r = requests.get(f"{api}/member/strava/callback", params={"code": "x", "state": "y"}, timeout=TIMEOUT)
        assert "no longer available" in r.text

    def test_every_connection_is_ended_at_strava_then_deleted(self, monkeypatch):
        import asyncio
        import importlib
        import os
        os.environ.setdefault("JWT_SECRET", "x")
        server = importlib.import_module("server")

        class Cursor:
            def __init__(self, docs): self.docs = docs
            async def to_list(self, n): return list(self.docs)

        class Coll:
            def __init__(self, docs): self.docs = docs
            def find(self, q, proj): return Cursor(self.docs)
            async def delete_one(self, q):
                self.docs = [d for d in self.docs if d["member_id"] != q["member_id"]]

        told, refreshed = [], []

        async def deauthorize(token):
            told.append(token)
            return True

        async def refresh(rt):
            refreshed.append(rt)
            if rt == "broken":
                raise RuntimeError("revoked")
            return {"access_token": f"fresh-{rt}"}

        monkeypatch.setattr(server.strava, "deauthorize", deauthorize)
        monkeypatch.setattr(server.strava, "refresh", refresh)
        far, past = 9_999_999_999, 1
        coll = Coll([
            {"member_id": "a", "access_token": "live", "refresh_token": "ra", "expires_at": far},
            {"member_id": "b", "access_token": "stale", "refresh_token": "rb", "expires_at": past},
            {"member_id": "c", "access_token": "dead", "refresh_token": "broken", "expires_at": past},
        ])
        ended = asyncio.run(server.retire_strava_connections(coll))
        assert ended == 3 and coll.docs == [], "every connection is deleted here"
        assert told == ["live", "fresh-rb", "dead"], "an expired token is refreshed before Strava is told"
        assert refreshed == ["rb", "broken"]
        assert asyncio.run(server.retire_strava_connections(coll)) == 0, "running again finds nothing"
