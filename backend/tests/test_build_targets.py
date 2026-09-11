"""The backend URL baked into each app build must actually be our API.

EXPO_PUBLIC_BACKEND_URL is compiled into the binary. Once a build is in the
App Store, a wrong URL cannot be fixed without shipping a new version and
waiting for review - every member is stuck with a dead app until then.

This caught a real one: production pointed at api.hyperfit.com.au, which
resolves to a Vercel wildcard serving DEPLOYMENT_NOT_FOUND. The app would
have installed fine and failed on every screen.

These hit the network on purpose. A URL that looks right and serves someone
else's 404 is exactly the failure a static check misses.
"""
import json
from pathlib import Path

import pytest
import requests

EAS = Path(__file__).resolve().parents[2] / "frontend" / "eas.json"

# Profiles that ship to people other than the developer.
SHIPPED = ["preview", "production"]


def _backend_url(profile: str) -> str:
    cfg = json.loads(EAS.read_text(encoding="utf-8"))
    return cfg["build"][profile]["env"]["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")


class TestShippedBuildsPointSomewhereReal:
    @pytest.mark.parametrize("profile", SHIPPED)
    def test_it_is_https(self, profile):
        """App Transport Security blocks plain http on iOS by default."""
        assert _backend_url(profile).startswith("https://")

    @pytest.mark.parametrize("profile", SHIPPED)
    def test_it_is_not_a_developer_machine(self, profile):
        url = _backend_url(profile)
        for local in ("localhost", "127.0.0.1", "192.168.", "10.0."):
            assert local not in url, f"{profile} ships pointing at {url}"

    @pytest.mark.parametrize("profile", SHIPPED)
    def test_it_answers_as_our_api(self, profile):
        """Not merely reachable - reachable and ours.

        A domain that resolves to some other service returns 200 or 404
        happily. Only the API's own root response proves the build will work.
        """
        url = _backend_url(profile)
        try:
            r = requests.get(f"{url}/api/", timeout=60)   # a cold start can take a while
        except requests.RequestException as e:
            pytest.fail(f"{profile} build points at {url}, which is unreachable: {e}")

        assert r.status_code == 200, (
            f"{profile} build points at {url}, which returned {r.status_code}. "
            f"Server: {r.headers.get('server', '?')}"
        )
        body = r.json() if "json" in r.headers.get("content-type", "") else {}
        assert body.get("app") == "HyperFit Mitcham", (
            f"{url} answered, but it is not the HYPERFIT360 API: {r.text[:120]}"
        )
