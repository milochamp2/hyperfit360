"""Profile pictures and event photos.

The community feed is gone, so the only photos in the app are a member's own
avatar and the banner a coach puts on an event. One rule carries the risk and
it is enforced server-side, never in the UI: only URLs on our own Cloudinary
account are stored, or a client could hand back a link to anything at all and
have every member's app render it.
"""
import sys
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media  # noqa: E402

TIMEOUT = 30
FAKE = "https://res.cloudinary.com/hyperfit/image/upload/v1/hyperfit/avatars/x.jpg"


class TestUrlValidation:
    def test_our_own_url_is_accepted(self):
        if not media.CLOUD_NAME:
            import pytest
            pytest.skip("no Cloudinary account configured on this machine")
        assert media.valid_url(FAKE.replace("/hyperfit/", f"/{media.CLOUD_NAME}/", 1))

    def test_foreign_host_is_refused(self):
        assert not media.valid_url("https://evil.example.com/x.jpg")

    def test_http_is_refused(self):
        assert not media.valid_url(FAKE.replace("https://", "http://"))

    def test_empty_is_refused(self):
        assert not media.valid_url("")

    def test_absurdly_long_is_refused(self):
        assert not media.valid_url(FAKE + "?x=" + "a" * 5000)

    def test_another_cloudinary_account_is_refused(self):
        """Someone else's Cloudinary is still someone else's server."""
        assert not media.valid_url(FAKE.replace("/hyperfit/", "/someoneelse/", 1))


class TestThumbnails:
    def test_a_resize_is_inserted(self):
        assert "w_400" in media.thumb(FAKE, 400)

    def test_a_non_cloudinary_url_is_left_alone(self):
        assert media.thumb("https://example.com/x.jpg") == "https://example.com/x.jpg"


class TestEndpoints:
    def test_status_requires_auth(self, api):
        assert requests.get(f"{api}/media/status", timeout=TIMEOUT).status_code == 401

    def test_status_reports_configuration(self, api, member_auth):
        r = requests.get(f"{api}/media/status", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d["configured"], bool)
        assert isinstance(d["can_post_photos"], bool)

    def test_sign_rejects_an_unknown_kind(self, api, member_auth):
        r = requests.post(f"{api}/media/sign", json={"kind": "malware"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code in (400, 503)

    def test_only_staff_can_sign_an_event_photo(self, api, member_auth):
        """Event banners go to every member's home screen."""
        r = requests.post(f"{api}/media/sign", json={"kind": "event"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code in (403, 503)

    def test_avatar_rejects_a_foreign_url(self, api, member_auth):
        r = requests.post(f"{api}/member/avatar", json={"photo_url": "https://evil.example.com/x.jpg"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 400

    def test_event_photo_rejects_a_foreign_url(self, api, admin_auth):
        r = requests.post(f"{api}/community/events", timeout=TIMEOUT, headers=admin_auth["headers"],
                          json={"title": f"TEST photo {uuid.uuid4().hex[:6]}",
                                "photo_url": "https://evil.example.com/x.jpg"})
        assert r.status_code == 400
