"""Community photos and profile avatars.

Two rules carry the risk here and both are enforced server-side, never in the UI:

  1. Photos are adults-only. A youth account cannot post one and never receives
     the URL of one, so hiding the button is not what protects them.
  2. Only URLs on our own Cloudinary account are stored, or a client could hand
     back a link to anything at all and have every member's app render it.
"""
import sys
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media  # noqa: E402

TIMEOUT = 30
FAKE = "https://res.cloudinary.com/hyperfit/image/upload/v1/hyperfit/community/x.jpg"


class TestUrlValidation:
    """Checked directly - it holds whether or not Cloudinary is configured."""

    def test_foreign_host_is_refused(self):
        assert media.valid_url("https://evil.example.com/pic.jpg") is False

    def test_http_is_refused(self):
        assert media.valid_url("http://res.cloudinary.com/x/image/upload/a.jpg") is False

    def test_empty_is_refused(self):
        assert media.valid_url("") is False
        assert media.valid_url(None) is False

    def test_absurdly_long_is_refused(self):
        assert media.valid_url("https://res.cloudinary.com/x/image/upload/" + "a" * 600) is False

    def test_another_cloudinary_account_is_refused(self):
        """Cloudinary is shared infrastructure; another tenant is still a stranger."""
        if not media.CLOUD_NAME:
            return
        other = f"https://res.cloudinary.com/somebodyelse/image/upload/v1/x.jpg"
        assert media.valid_url(other) is False


class TestThumbnails:
    def test_a_resize_is_inserted(self):
        out = media.thumb(FAKE, 400)
        assert "c_limit,w_400" in out and out.endswith("x.jpg")

    def test_a_non_cloudinary_url_is_left_alone(self):
        assert media.thumb("https://example.com/a.jpg") == "https://example.com/a.jpg"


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

    def test_avatar_rejects_a_foreign_url(self, api, member_auth):
        r = requests.post(f"{api}/member/avatar", json={"photo_url": "https://evil.example.com/x.jpg"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 400

    def test_post_rejects_a_foreign_photo_url(self, api, member_auth):
        r = requests.post(f"{api}/community/messages",
                          json={"text": "look at this", "photo_url": "https://evil.example.com/x.jpg"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 400

    def test_a_plain_text_post_still_works(self, api, member_auth, admin_auth):
        r = requests.post(f"{api}/community/messages",
                          json={"text": f"TEST_post {uuid.uuid4().hex[:6]}"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        # Tidy up: this runs against the working database, and a test must not
        # leave chatter in a feed real members are reading.
        mid = r.json().get("id") or (r.json().get("message") or {}).get("id")
        if mid:
            requests.delete(f"{api}/community/messages/{mid}",
                            headers=admin_auth["headers"], timeout=TIMEOUT)


class TestYouthGate:
    """The rule that actually matters."""

    def _youth(self, api):
        email = f"youth_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{api}/auth/register", timeout=TIMEOUT, json={
            "email": email, "mobile": "0400000125", "password": "Youth1234#", "name": "Young Athlete"})
        assert r.status_code == 200, r.text
        h = {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}
        # 15 years old
        from datetime import datetime, timedelta
        dob = (datetime.now() - timedelta(days=365 * 15)).date().isoformat()
        r2 = requests.post(f"{api}/onboarding", headers=h, timeout=TIMEOUT, json={
            "dob": dob,
            "emergency_contact": {"name": "A Parent", "phone": "0400000126",
                                  "email": "parent@example.com", "relationship": "Parent"},
            "goals": ["strength"], "waiver_accepted": True, "privacy_accepted": True,
            "guardian": {"name": "A Parent", "phone": "0400000126", "email": "parent@example.com"},
            "guardian_consent": True})
        assert r2.status_code == 200, f"onboarding failed, so the account is not youth: {r2.text}"
        me = requests.get(f"{api}/auth/me", headers=h, timeout=TIMEOUT).json()
        assert me.get("role") == "youth_athlete", f"expected a youth account, got {me.get('role')}"
        return h

    def test_a_youth_cannot_post_a_photo(self, api):
        h = self._youth(api)
        r = requests.post(f"{api}/community/messages",
                          json={"text": "my session", "photo_url": FAKE}, headers=h, timeout=TIMEOUT)
        assert r.status_code == 403, "a youth account must not be able to attach a photo"

    def test_a_youth_cannot_get_a_signed_upload(self, api):
        h = self._youth(api)
        r = requests.post(f"{api}/media/sign", json={"kind": "community"}, headers=h, timeout=TIMEOUT)
        assert r.status_code == 403

    def test_a_youth_can_still_use_an_avatar(self, api):
        """The restriction is the shared feed, not having a profile picture."""
        h = self._youth(api)
        r = requests.post(f"{api}/media/sign", json={"kind": "avatar"}, headers=h, timeout=TIMEOUT)
        assert r.status_code in (200, 503), "avatars stay available at any age"

    def test_a_youth_never_receives_a_photo_url(self, api):
        h = self._youth(api)
        r = requests.get(f"{api}/community/messages", headers=h, timeout=TIMEOUT)
        assert r.status_code == 200
        d = r.json()
        assert d["can_post_photos"] is False
        assert all(not m.get("photo_url") for m in d["messages"]), \
            "photos must be stripped server-side, not merely hidden in the UI"

    def test_a_youth_can_still_post_text(self, api, admin_auth):
        h = self._youth(api)
        r = requests.post(f"{api}/community/messages",
                          json={"text": f"TEST_youth {uuid.uuid4().hex[:6]}"},
                          headers=h, timeout=TIMEOUT)
        assert r.status_code == 200, "youth members are not excluded from the community itself"
        mid = r.json().get("id") or (r.json().get("message") or {}).get("id")
        if mid:
            requests.delete(f"{api}/community/messages/{mid}",
                            headers=admin_auth["headers"], timeout=TIMEOUT)
